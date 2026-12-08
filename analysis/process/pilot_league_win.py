"""Generations 4 and 5 of a pilot with other opponents than the training field's (analysis/pilot/EGG3.md, step 1).

    py analysis/process/pilot_league_win.py DECK ARM GEN WORKERS     e.g.  ... gloryforest league 4 22

DECK is gloryforest or eggrune; GEN is 4 or 5; ARM is
  league  the hero self-plays against the other lists of analysis/pilot/fields/league4.txt, each piloted by its own
          pilot (analysis/pilot/fields/league4-specs.txt, frozen);
  decks   the same lists, piloted by mcts:100+plan.
Everything else is pilot_next_win.py's generation: 10 x 1000 games with the hero piloted by the previous net (g3 of
the chain for GEN 4, this arm's g4 for GEN 5) at its gate's N, the net trained fresh on g1 to g3 and this arm's
generations with g1's holdout, the time match, the gate of 300 pairs against mcts:100+plan on the hero's own
training field, the equal-CPU rerun over 1.08. After the gate, the control's net of the same generation
(net-pilot-DECK-bot-gGEN, trained against the training field) plays the same deals at the same N, paired with it.
Seeds inside the deck's bank: league g4 self-play +14000, g5 +16000; decks g4 +21000, g5 +23000; the gate +1000 and
the time match +1900 after each. The arm has its own folders in g1's run directory (enc-ARM, tok-ARM, mid-ARM), so
the chain's own files are untouched. Run from the repo root (with PYTHONPATH set to it); resumable.
"""
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

import fastfit                                   # beside this file

HEROES = {"gloryforest": ("glory/FOREST-1", 97520000, "analysis/pilot/fields/bot-frozen7-glory-forest.txt"),
          "eggrune": ("egg/RUNE-1", 97580000, "analysis/pilot/fields/bot-frozen7-egg-rune.txt")}
ARMS = {"league": 14000, "decks": 21000}         # the arm's g4 self-play inside the bank; g5 is 2000 further
LEAGUE = "analysis/pilot/fields/league4.txt"
SPECS = "analysis/pilot/fields/league4-specs.txt"
DECK, ARM, GEN, W = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
DRY = len(sys.argv) > 5
assert DECK in HEROES and ARM in ARMS and GEN in (4, 5), "DECK gloryforest|eggrune, ARM league|decks, GEN 4|5"
if os.name == "nt":
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.SetPriorityClass(k32.GetCurrentProcess(), 0x4000)   # below normal; children inherit
HERO, BANK, FIELD = HEROES[DECK]
RUN = f"runs/pilot-{DECK}-bot-g1"
NAME = f"pilot-{DECK}-bot-{ARM}-g{GEN}"
PREV = f"pilot-{DECK}-bot-g3" if GEN == 4 else f"pilot-{DECK}-bot-{ARM}-g4"
CONTROL = f"pilot-{DECK}-bot-g{GEN}"
SELF = BANK + ARMS[ARM] + 2000 * (GEN - 4)
GATE, TIME = SELF + 1000, SELF + 1900
TRAIN = [BANK, BANK + 3000, BANK + 5000] + [BANK + ARMS[ARM] + 2000 * i for i in range(GEN - 3)]
ENC, TOK, MID = f"{RUN}/enc-{ARM}", f"{RUN}/tok-{ARM}", f"{RUN}/mid-{ARM}"
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONUTF8="1")
os.makedirs(f"{RUN}/logs", exist_ok=True)
os.makedirs(ENC, exist_ok=True)
LOG = open(f"{RUN}/logs/{NAME}.log", "a", encoding="utf-8")  # noqa: SIM115


def say(s):
    LOG.write(f"== {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {s}\n")
    LOG.flush()


def run(args, out=None):
    cmd = fastfit.command(args)                  # PILOT_FAST: the fit through analysis/scaling/fastgrads.py
    say(" ".join(cmd[1:]))
    if DRY:
        return
    f = open(out, "w", encoding="utf-8") if out else LOG  # noqa: SIM115
    r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=ENV, check=False)
    if out:
        f.close()
    if r.returncode:
        say(f"FAILED {r.returncode}")
        sys.exit(1)


def last(pattern, path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            found = re.findall(pattern, f.read())
    except FileNotFoundError:
        found = []
    return found[-1] if found else default


def complete(path, pairs=300):
    try:
        with open(path, encoding="utf-8") as f:
            return sum(1 for line in f if line.strip()) >= pairs
    except FileNotFoundError:
        return False


def paired(a_path, b_path):
    """Mean over shared deals of A's X points minus B's X points, and its 95% half-width (analysis/pilot/paired.py)."""
    def load(p):
        out = {}
        with open(p, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                xs = [g["points"] for g in r["games"] if g["arm"] == "x"]
                out[(r["k"], r["seed"])] = sum(xs) / len(xs)
        return out
    a, b = load(a_path), load(b_path)
    keys = sorted(set(a) & set(b))
    d = [a[k] - b[k] for k in keys]
    m = sum(d) / len(d)
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1))
    return len(keys), 100 * m, 196 * sd / math.sqrt(len(d))


prev_n = int(last(r"N (\d+) in-gate ratio", f"{RUN}/logs/{PREV}.log")) if not DRY else 55
PREV_NET = f"analysis/scaling/models/net-{PREV}.npz"
CONTROL_NET = f"analysis/scaling/models/net-{CONTROL}.npz"
assert DRY or (os.path.exists(PREV_NET) and os.path.exists(CONTROL_NET)), (PREV_NET, CONTROL_NET)
assert DRY or ARM != "league" or os.path.exists(SPECS), SPECS
HSPEC = f"mcts:{prev_n}+plan+setnet={PREV_NET}+netmid+netany"
say(f"start {NAME}: hero {HERO} arm {ARM} self {SELF} hero-spec {HSPEC} train {TRAIN} gate {GATE} time {TIME} "
    f"workers {W}")

out = f"{RUN}/rec-{SELF}"
if len(glob.glob(f"{out}/rec-*.jsonl.gz")) < 10:
    play = ["analysis/process/pilot_league_play.py", "--pool", LEAGUE, "--hero", HERO, "--hero-spec", HSPEC,
            "--spec", "mcts:100+plan", "--base", str(SELF), "--stride", "2", "--shards", "0", "10",
            "--per-shard", "1000", "--workers", str(W), "--every", "500", "--out", out]
    run(play + (["--opp-specs", SPECS] if ARM == "league" else []))
if not DRY and len(glob.glob(f"{out}/rec-*.jsonl.gz")) < 10:
    say("self-play incomplete")
    sys.exit(1)
for f in [x for b in TRAIN for x in glob.glob(f"{RUN}/rec-{b}/rec-*.jsonl.gz")] + glob.glob(f"{RUN}/holdout/rec-*.jsonl.gz"):
    dst = os.path.join(ENC, os.path.basename(f))
    if not os.path.exists(dst):
        shutil.copy(f, dst)
have = len(glob.glob(f"{ENC}/rec-*.jsonl.gz"))
holds = [re.search(r"rec-(\d+)\.jsonl\.gz", f).group(1) for f in glob.glob(f"{RUN}/holdout/rec-*.jsonl.gz")]
if not DRY and have != 10 * len(TRAIN) + len(holds):
    say(f"{ENC} holds {have} shards, not {10 * len(TRAIN)} + {len(holds)} of the holdout")
    sys.exit(1)
NET = f"analysis/scaling/models/net-{NAME}.npz"
if not os.path.exists(NET):
    run(["-m", "svsim.learn.scaledata", "encode", "--records", ENC, "--out", TOK, "--workers", "4"])
    run(["-m", "svsim.learn.midrows", "encode", "--records", ENC, "--out", MID, "--workers", "4"])
    ends = [x for b in TRAIN for x in ("--end", f"{b}:10")]
    mids = [x for b in TRAIN for x in ("--mid", f"{b}:10")]
    run(["analysis/scaling/train_mid.py", "--shared", "--fresh", "--tokens", TOK, *ends,
         "--mid-dir", MID, *mids, "--holdout", *holds, "--name", NAME,
         "--checkpoint", f"{RUN}/ckpt-{NAME}.npz"], out=f"{RUN}/logs/train-{NAME}.log")
X = f"+plan+setnet={NET}+netmid+netany"
gate = ["-m", "svsim.tools.herogate", "--hero", HERO, "--field", FIELD, "--base", "mcts:100+plan",
        "--opp", "mcts:100+plan", "--workers", str(W)]
tlog = f"{RUN}/logs/time-{NAME}.log"
if not DRY and last(r"→ N 100 → (\d+)", tlog) is None:
    run(gate + ["--x", "mcts:100" + X, "--seed", str(TIME), "--time", "24", "--out", f"{RUN}/logs/time-{NAME}.jsonl"],
        out=tlog)
N = int(last(r"→ N 100 → (\d+)", tlog)) if not DRY else 100
glog = f"{RUN}/logs/gate-{NAME}.log"
row, neq = f"{RUN}/logs/gate-{NAME}.jsonl", N
if not (complete(row) and last(r"比 ([0-9.]+)", glog)):
    run(gate + ["--x", f"mcts:{N}{X}", "--seed", str(GATE), "--pairs", "300", "--out", row], out=glog)
R = float(last(r"比 ([0-9.]+)", glog)) if not DRY else 1.2
say(f"N {N} in-gate ratio {R}")
if R > 1.08:
    N2 = max(1, round(N / R))
    row, neq = f"{RUN}/logs/gate-{NAME}-n{N2}.jsonl", N2
    if not (complete(row) and last(r"比 ([0-9.]+)", f"{RUN}/logs/gate-{NAME}-n{N2}.log")):
        run(gate + ["--x", f"mcts:{N2}{X}", "--seed", str(GATE), "--pairs", "300", "--out", row],
            out=f"{RUN}/logs/gate-{NAME}-n{N2}.log")
    say(f"equal-CPU N {N2}")
crow = f"{RUN}/logs/gate-{NAME}-control-g{GEN}-n{neq}.jsonl"
if not complete(crow):
    run(gate + ["--x", f"mcts:{neq}+plan+setnet={CONTROL_NET}+netmid+netany", "--seed", str(GATE), "--pairs", "300",
                "--out", crow], out=f"{RUN}/logs/gate-{NAME}-control-g{GEN}-n{neq}.log")
if not DRY:
    n, d, hw = paired(row, crow)
    say(f"{ARM} g{GEN} - control g{GEN} at N {neq} on {n} deals: {d:+.1f} ± {hw:.1f}")
say("done")
