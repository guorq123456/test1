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
No rerun: the CPU ratio of each gate is reported beside its number. The default pilot's games are the control's
games again (same deals, same agent): if they differ on any deal the conditions changed and the run stops, the
paired difference not being one. Once both arms of a deck are done, the second run also prints league minus decks
only on the three measures, after the same checks on the other arm's files (its .meta.json is what its own run
would write, all the pairs are shared, the default pilot's games are the same game for game): a file with all its
lines is not proof its run ended well, and any of these failing stops this run with no line printed. Files:
runs/pilot-DECK-bot-g1/logs/unseen-ARM-g5-nN.* and runs/league/step1/{A,B}-DECK-ARM-nN.*, each with a .meta.json
of what it was played with: the specs, the seed, the pairs, the opponents' file, and the sha256 of every model
named (a file found with other settings, or with none, stops the run: the gates resume by pair number alone).
Every failure ends with exit code 1: a batch that runs the four must stop on it. The lines of the result go to
runs/pilot-DECK-bot-g1/logs/after-pilot-DECK-bot-ARM-g5.log and to stdout. --check only looks for what the run needs
that already exists (the control's three files, the specs, the fields) and stops there: run it before the long
training. Run from the repo root with PYTHONPATH set to it; resumable (a finished gate is not played again). The
options after --check are for plumbing tests with stand-in agents only: with any of them every output goes under
runs/after-test/ instead, never beside the real files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time

from pilot_field_gate import read_specs                      # beside this file

from svsim.learn.provenance import models_in_spec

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
TEST = (args.x is not None or PAIRS != 300 or BASE != "mcts:100+plan" or args.unseen_seed is not None
        or args.field_seed is not None)
OUT_LOGS, OUT_FIELD = (f"{RUN}/logs", STEP1) if not TEST else ("runs/after-test", "runs/after-test")


def stems(arm):
    """The three gates' file stems of an arm: unseen, field A, field B."""
    return {"unseen": f"{OUT_LOGS}/unseen-{'' if not TEST else DECK + '-'}{arm}-g5-n{N}",
            "A": f"{OUT_FIELD}/A-{DECK}-{arm}-n{N}", "B": f"{OUT_FIELD}/B-{DECK}-{arm}-n{N}"}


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
os.makedirs(OUT_LOGS, exist_ok=True)
os.makedirs(OUT_FIELD, exist_ok=True)
LOG = open(f"{OUT_LOGS}/after-{NAME}.log", "a", encoding="utf-8")  # noqa: SIM115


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


if os.name == "nt":
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.GetPriorityClass.argtypes = [ctypes.c_void_p]
    k32.GetPriorityClass.restype = ctypes.c_uint32
    ok = k32.SetPriorityClass(k32.GetCurrentProcess(), 0x4000)   # below normal; children inherit
    say(f"priority: SetPriorityClass returned {ok}, GetPriorityClass {k32.GetPriorityClass(k32.GetCurrentProcess()):#x}"
        " (0x4000 is below normal)")
else:
    say("priority: not Windows, left as it is")


def sha256(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except FileNotFoundError:
        return None


def meta_of(x, seed, specs=None):
    """What a gate file is played with: the agents, the deals, the opponents' file and every model's sha256."""
    named = [x, BASE, *(read_specs(specs).values() if specs else [])]
    models = {m: sha256(m) for spec in named for m in models_in_spec(spec)}
    return {"x": x, "base": BASE, "seed": seed, "pairs": PAIRS, "specs": text(specs) if specs else None,
            "models": models}


def gate(cmd, stem, last_line, seed, specs=None):
    """One gate into stem.jsonl / stem.log; skipped when the file holds all its pairs and the log its last line.
    The gates resume by pair number alone, so stem.meta.json keeps what the file was played with: a file found with
    other settings, or with none, stops the run."""
    want = meta_of(X, seed, specs)
    if count(stem + ".jsonl") >= 0:
        was = json.loads(text(stem + ".meta.json") or "null")
        if was != want:
            say(f"FAILED {stem}.jsonl was played with {was}, this run is {want}: remove it and its .log to play again")
            sys.exit(1)
    with open(stem + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(want, f, ensure_ascii=False)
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
    """{(k, seed): (X's mean points, the baseline's mean points, the baseline's points game by game)} of a gate
    file."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            xs = [g["points"] for g in r["games"] if g["arm"] == "x"]
            bs = [g["points"] for g in r["games"] if g["arm"] != "x"]
            out[(r["k"], r["seed"])] = (sum(xs) / len(xs), sum(bs) / len(bs), tuple(bs))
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
    differ = sum(1 for k in keys if a[k][2] != c[k][2])
    if differ:
        say(f"FAILED {tag}: the default pilot's games differ from the control's on {differ} of {len(keys)} deals "
            f"({mine}.jsonl, {control_path}): not the same conditions, no paired difference")
        sys.exit(1)
    ratio = re.findall(r"英雄每步[^\n]*比 ([0-9.]+)", text(mine + ".log"))
    say(f"{tag}: {ARM} g5 at N {N} on {len(keys)} deals: {100 * sum(a[k][0] for k in keys) / len(keys):.1f}%, "
        f"baseline {100 * sum(a[k][1] for k in keys) / len(keys):.1f}%, over the baseline "
        f"{pm([a[k][0] - a[k][1] for k in keys])}, CPU ratio {ratio[-1] if ratio else 'not found'}; "
        f"control g5 {100 * sum(c[k][0] for k in keys) / len(keys):.1f}%, {ARM} - control "
        f"{pm([a[k][0] - c[k][0] for k in keys])}; the default pilot's games are the control's on every deal")


say(f"start after {NAME}: x {X} workers {W} pairs {PAIRS} unseen seed {UNSEEN_SEED} field seed {FIELD_SEED}"
    + (" (a plumbing test: outputs under runs/after-test/)" if TEST else ""))
MINE = stems(ARM)
gate(["-m", "svsim.tools.herogate", "--hero", HERO, "--field", UNSEEN, "--base", BASE, "--opp", BASE,
      "--workers", str(W), "--x", X, "--seed", str(UNSEEN_SEED), "--pairs", str(PAIRS)], MINE["unseen"], "英雄每步",
     UNSEEN_SEED)
report("unseen 12", MINE["unseen"], CONTROL["unseen"])
field = ["analysis/process/pilot_field_gate.py", "--hero", HERO, "--field", LEAGUE, "--x", X, "--base", BASE,
         "--opp", BASE, "--seed", str(FIELD_SEED), "--pairs", str(PAIRS), "--workers", str(W)]
gate(field, MINE["A"], "对手每步", FIELD_SEED)
report("pilot field, opponents mcts:100+plan", MINE["A"], CONTROL["A"])
# the opponents' pilots of egg/SWORD-1 and egg/DRAGON-1 were trained on rules before S48 (EGG3.md): pass B alone
gate(field + ["--specs", SPECS, "--allow-stale"], MINE["B"], "对手每步", FIELD_SEED, SPECS)
report("pilot field, opponents' own pilots", MINE["B"], CONTROL["B"])
OTHER_ARM = "decks" if ARM == "league" else "league"
OTHER = stems(OTHER_ARM)
MEASURES = (("unseen", "unseen 12", UNSEEN_SEED, None), ("A", "pilot field, opponents mcts:100+plan", FIELD_SEED, None),
            ("B", "pilot field, opponents' own pilots", FIELD_SEED, SPECS))
if all(count(OTHER[m] + ".jsonl") >= PAIRS for m in OTHER):
    # the other arm's files have all their lines, which a run that failed its checks leaves too: check them here
    other_x = f"mcts:{N}+plan+setnet=analysis/scaling/models/net-pilot-{DECK}-bot-{OTHER_ARM}-g5.npz+netmid+netany"
    lines_out = []
    for m, tag, seed, specs in MEASURES:
        was = json.loads(text(OTHER[m] + ".meta.json") or "null")
        want = meta_of(other_x, seed, specs)
        if TEST and was:                         # a stand-in's spec is not known here: the deals and opponents are
            was, want = ({k: v for k, v in d.items() if k not in ("x", "models")} for d in (was, want))
        if was != want:
            say(f"FAILED league - decks only, {tag}: {OTHER[m]}.jsonl was played with {was}, its own run would "
                f"write {want}")
            sys.exit(1)
        a, d = load(MINE[m] + ".jsonl"), load(OTHER[m] + ".jsonl")
        keys = sorted(set(a) & set(d))
        differ = sum(1 for k in keys if a[k][2] != d[k][2])
        if len(keys) < PAIRS or differ:
            say(f"FAILED league - decks only, {tag}: {len(keys)} deals shared ({PAIRS} wanted), the default pilot's "
                f"games differ on {differ} ({MINE[m]}.jsonl, {OTHER[m]}.jsonl)")
            sys.exit(1)
        sign = 1 if ARM == "league" else -1
        lines_out.append(f"{tag}: league - decks only on {len(keys)} deals: "
                         f"{pm([sign * (a[k][0] - d[k][0]) for k in keys])}")
    for line in lines_out:                       # only once every measure passed its checks
        say(line)
else:
    say("league - decks only: the other arm's three files are not all here yet; its run prints the lines")
say("done")
