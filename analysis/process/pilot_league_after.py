"""Step 1's measures of an arm's g5 outside its own gate (analysis/pilot/EGG3.md): the unseen twelve and the pilot field.

    py analysis/process/pilot_league_after.py DECK ARM WORKERS [--check]      e.g.  ... gloryforest league 22

DECK is gloryforest or eggrune, ARM is league or decks. The arm's g5 (net-pilot-DECK-bot-ARM-g5.npz, value net only)
plays, at the control's N (the N of the control's own gates there: glory/FOREST-1 50, egg/RUNE-1 55; the nets are the
same size), the deals the control's g5 already played, and each file is paired with the control's:
  unseen   tools.herogate on the unseen twelve, the deck's bank + 20000 (EGG2.md), against
           runs/pilot-DECK-bot-g1/logs/unseen-g5-nN.jsonl;
  field A  pilot_field_gate on the hero's league field, the opponents piloted by mcts:100+plan, step 0's seed,
           against runs/league/step0/A-DECK-nN.jsonl;
  field B  the same pairs, the opponents piloted by step 0's pilots (runs/league/step0/specs-DECK.txt, the file the
           control's pass B read), against runs/league/step0/B-DECK-nN.jsonl.
No rerun: the CPU ratio of each gate is reported beside its number. Files: runs/pilot-DECK-bot-g1/logs/
unseen-ARM-g5-nN.* and runs/league/step1/{A,B}-DECK-ARM-nN.*; the lines of the result go to
runs/pilot-DECK-bot-g1/logs/after-pilot-DECK-bot-ARM-g5.log and to stdout. --check only looks for what the run needs
that already exists (the control's three files, the specs, the fields) and stops there: run it before the long
training. Run from the repo root with PYTHONPATH set to it; resumable (a finished gate is not played again). The
options after --check are for plumbing tests with stand-in agents only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time

# key: hero, seed bank, unseen-twelve field, league field, step 0's seed, the control's N
HEROES = {"gloryforest": ("glory/FOREST-1", 97520000, "analysis/pilot/fields/unseen/glory-FOREST-1.txt",
                          "analysis/pilot/fields/league4.txt", 97533300, 50),
          "eggrune": ("egg/RUNE-1", 97580000, "analysis/pilot/fields/unseen/egg-RUNE-1.txt",
                      "analysis/pilot/fields/league3-egg.txt", 97593300, 55)}
ap = argparse.ArgumentParser()
ap.add_argument("deck", choices=sorted(HEROES))
ap.add_argument("arm", choices=["league", "decks"])
ap.add_argument("workers", type=int)
ap.add_argument("--check", action="store_true")
ap.add_argument("--pairs", type=int, default=300)
ap.add_argument("--x", default=None)
ap.add_argument("--base", default="mcts:100+plan")
ap.add_argument("--unseen-seed", type=int, default=None)
ap.add_argument("--field-seed", type=int, default=None)
args = ap.parse_args()
DECK, ARM, W, PAIRS, BASE = args.deck, args.arm, args.workers, args.pairs, args.base
HERO, BANK, UNSEEN, LEAGUE, FIELD_SEED, N = HEROES[DECK]
UNSEEN_SEED = BANK + 20000 if args.unseen_seed is None else args.unseen_seed
FIELD_SEED = FIELD_SEED if args.field_seed is None else args.field_seed
RUN, STEP0, STEP1 = f"runs/pilot-{DECK}-bot-g1", "runs/league/step0", "runs/league/step1"
NAME = f"pilot-{DECK}-bot-{ARM}-g5"
NET = f"analysis/scaling/models/net-{NAME}.npz"
X = args.x or f"mcts:{N}+plan+setnet={NET}+netmid+netany"
CONTROL = {"unseen": f"{RUN}/logs/unseen-g5-n{N}.jsonl", "A": f"{STEP0}/A-{DECK}-n{N}.jsonl",
           "B": f"{STEP0}/B-{DECK}-n{N}.jsonl"}
SPECS = f"{STEP0}/specs-{DECK}.txt"
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONUTF8="1")


def count(path):
    try:
        with open(path, encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())
    except FileNotFoundError:
        return -1


problems = [f"{p}: {count(p)} pairs, {PAIRS} wanted" for p in CONTROL.values() if count(p) < PAIRS]
problems += [f"{p}: missing" for p in (SPECS, UNSEEN, LEAGUE) if not os.path.exists(p)]
if not args.check and not args.x and not os.path.exists(NET):
    problems.append(f"{NET}: missing")
if problems:
    sys.exit("pilot_league_after: " + "; ".join(problems))
if args.check:
    print(f"pilot_league_after {DECK} {ARM}: the control's files, the specs and the fields are here")
    sys.exit(0)
if os.name == "nt":
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.SetPriorityClass(k32.GetCurrentProcess(), 0x4000)   # below normal; children inherit
os.makedirs(f"{RUN}/logs", exist_ok=True)
os.makedirs(STEP1, exist_ok=True)
LOG = open(f"{RUN}/logs/after-{NAME}.log", "a", encoding="utf-8")  # noqa: SIM115


def say(s):
    line = f"== {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {s}"
    LOG.write(line + "\n")
    LOG.flush()
    print(line, flush=True)


def text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def gate(cmd, stem, last_line):
    """One gate into stem.jsonl / stem.log; skipped when the file holds all its pairs and the log its last line."""
    if count(stem + ".jsonl") >= PAIRS and last_line in text(stem + ".log"):
        return
    say(" ".join(cmd))
    with open(stem + ".log", "w", encoding="utf-8") as f:
        r = subprocess.run([sys.executable, *cmd, "--out", stem + ".jsonl"], stdout=f, stderr=subprocess.STDOUT,
                           env=ENV, check=False)
    if r.returncode:
        say(f"FAILED {r.returncode}: {stem}.log")
        sys.exit(1)


def load(path):
    """{(k, seed): (X's mean points, the baseline's mean points)} of a gate file."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            xs = [g["points"] for g in r["games"] if g["arm"] == "x"]
            bs = [g["points"] for g in r["games"] if g["arm"] != "x"]
            out[(r["k"], r["seed"])] = (sum(xs) / len(xs), sum(bs) / len(bs))
    return out


def pm(values):
    n = len(values)
    m = sum(values) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / max(n - 1, 1))
    return f"{100 * m:+.1f} ± {196 * sd / math.sqrt(n):.1f}"


def report(tag, mine, control_path):
    """The arm against the baseline, and against the control on the deals both played."""
    a, c = load(mine + ".jsonl"), load(control_path)
    keys = sorted(set(a) & set(c))
    if len(keys) < PAIRS:
        say(f"FAILED {tag}: {len(keys)} deals shared with {control_path}, {PAIRS} wanted")
        sys.exit(1)
    ratio = re.findall(r"英雄每步[^\n]*比 ([0-9.]+)", text(mine + ".log"))
    say(f"{tag}: {ARM} g5 at N {N} on {len(keys)} deals: {100 * sum(a[k][0] for k in keys) / len(keys):.1f}%, "
        f"baseline {100 * sum(a[k][1] for k in keys) / len(keys):.1f}%, over the baseline "
        f"{pm([a[k][0] - a[k][1] for k in keys])}, CPU ratio {ratio[-1] if ratio else 'not found'}; "
        f"control g5 {100 * sum(c[k][0] for k in keys) / len(keys):.1f}%, {ARM} - control "
        f"{pm([a[k][0] - c[k][0] for k in keys])}; baselines differ on "
        f"{sum(1 for k in keys if abs(a[k][1] - c[k][1]) > 1e-9)} deals")


say(f"start after {NAME}: x {X} workers {W} pairs {PAIRS} unseen seed {UNSEEN_SEED} field seed {FIELD_SEED}")
stem = f"{RUN}/logs/unseen-{ARM}-g5-n{N}"
gate(["-m", "svsim.tools.herogate", "--hero", HERO, "--field", UNSEEN, "--base", BASE, "--opp", BASE,
      "--workers", str(W), "--x", X, "--seed", str(UNSEEN_SEED), "--pairs", str(PAIRS)], stem, "英雄每步")
report("unseen 12", stem, CONTROL["unseen"])
field = ["analysis/process/pilot_field_gate.py", "--hero", HERO, "--field", LEAGUE, "--x", X, "--base", BASE,
         "--opp", BASE, "--seed", str(FIELD_SEED), "--pairs", str(PAIRS), "--workers", str(W), "--allow-stale"]
stem = f"{STEP1}/A-{DECK}-{ARM}-n{N}"
gate(field, stem, "对手每步")
report("pilot field, opponents mcts:100+plan", stem, CONTROL["A"])
stem = f"{STEP1}/B-{DECK}-{ARM}-n{N}"
gate(field + ["--specs", SPECS], stem, "对手每步")
report("pilot field, opponents' own pilots", stem, CONTROL["B"])
say("done")
