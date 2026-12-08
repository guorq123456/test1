"""Step 0 of analysis/pilot/EGG3.md: the trained pilots against each other, measured twice on the same deals.

    py analysis/process/pilot_field_run.py analysis/pilot/league4-step0.json WORKERS [--allow-stale] [--summary-only]

For every hero of the config (its deck, its field, its value net, its N, its seed), with
analysis/process/pilot_field_gate.py:
  pass A  the hero's pilot and the default pilot (mcts:100+plan), each against the other decks of the hero's field
          piloted by mcts:100+plan. If the pilot's CPU per searched decision is over 1.08 of the default pilot's,
          pass A is played once more at N = round(N / ratio) and that N is the hero's from then on (the gates' rule).
  pass B  the same pairs (deals, seats, agent seeds), the other decks piloted by their own pilots at their final N
          (OUT/specs-<key>.txt, written from pass A's result: one line for every opponent, checked).
Then the summary (OUT/summary.md, also printed), over the pairs both passes hold:
  - by hero: each pass's scores and paired difference; the default pilot's fall from A to B (how much harder the
    trained opponents are); the change of the pilot's gain from A to B, and B's gain over A's;
  - once every hero has both passes: the same over all heroes' pairs together, and step 0's two readings (EGG3.md).
A gate file is told by the hero's key and N alone, so the state keeps what each hero's pass A was played with (its
label, spec, field, seed, pairs, baseline) and a resume under another config stops: change the config after a start only
with OUT removed. Run from the repo root with PYTHONPATH set to it; resumable (a finished gate is not played
again). Nothing is trained and nothing in svsim/ changes.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time

from svsim.tools.deckgate import read_field

CONFIG, W = sys.argv[1], int(sys.argv[2])
STALE = "--allow-stale" in sys.argv[3:]
ONLY = "--summary-only" in sys.argv[3:]
with open(CONFIG, encoding="utf-8") as fh:
    CFG = json.load(fh)
OUT, PAIRS = CFG["out"], int(CFG.get("pairs", 300))
BASE = CFG.get("base", "mcts:100+plan")
HEROES = CFG["heroes"]
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONUTF8="1")
os.makedirs(OUT, exist_ok=True)
LOG = open(f"{OUT}/step0.log", "a", encoding="utf-8")  # noqa: SIM115


def say(s):
    LOG.write(f"== {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {s}\n")
    LOG.flush()


def fail(s):
    say(f"FAILED {s}")
    sys.exit(1)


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


def field_of(hero):
    return hero.get("field", CFG.get("field"))


def labels_of(hero):
    return [label for label, _ in read_field(field_of(hero))]


def spec(hero, n):
    tail = hero["tail"] if "tail" in hero else f"+plan+setnet={hero['net']}+netmid+netany"
    return f"mcts:{n}{tail}"


def conf(hero):
    """What a hero's finished gates were played with; a resume under another config is refused."""
    return {"label": hero["label"], "spec": spec(hero, int(hero["n"])), "field": field_of(hero),
            "seed": int(hero["seed"]), "pairs": PAIRS, "base": BASE}


def lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [line for line in f if line.strip()]
    except FileNotFoundError:
        return []


def gate(hero, n, tag, specs=None):
    """One gate of `hero` at N `n`; returns (jsonl path, log path). Skipped when the file holds all its pairs and
    the log its last line (pilot_field_gate's 对手每步, which herogate's own report does not have)."""
    stem = f"{OUT}/{tag}-{hero['key']}-n{n}"
    if len(lines(stem + ".jsonl")) >= PAIRS and "对手每步" in "".join(lines(stem + ".log")):
        return stem + ".jsonl", stem + ".log"
    cmd = [sys.executable, "analysis/process/pilot_field_gate.py", "--hero", hero["label"], "--field", field_of(hero),
           "--x", spec(hero, n), "--base", BASE, "--opp", BASE, "--seed", str(hero["seed"]), "--pairs", str(PAIRS),
           "--workers", str(W), "--out", stem + ".jsonl"]
    if specs:
        cmd += ["--specs", specs]
    if STALE:
        cmd += ["--allow-stale"]
    say(" ".join(cmd[1:]))
    with open(stem + ".log", "w", encoding="utf-8") as f:
        r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=ENV, check=False)
    if r.returncode:
        fail(f"{r.returncode}: {stem}.log")
    return stem + ".jsonl", stem + ".log"


def ratio_of(log):
    """The hero's CPU ratio of a finished gate's report; a report without one stops the run."""
    found = re.findall(r"比 ([0-9.]+)", "".join(lines(log)))
    if not found:
        fail(f"no CPU ratio in {log}")
    return float(found[-1])


def load(path):
    """{k: (X's mean, the baseline's mean, the opponent's index)} of a gate file."""
    out = {}
    for line in lines(path):
        d = json.loads(line)
        x = [g["points"] for g in d["games"] if g["arm"] == "x"]
        b = [g["points"] for g in d["games"] if g["arm"] == "base"]
        out[d["k"]] = (sum(x) / len(x), sum(b) / len(b), d["opp"])
    return out


def ms(values):
    """Mean and 95% half-width, both in points (x 100)."""
    n = len(values)
    m = sum(values) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / max(n - 1, 1))
    return 100 * m, 196 * sd / math.sqrt(n)


def pm(values):
    m, h = ms(values)
    return f"{m:+.1f} ± {h:.1f}"


def pct(values):
    m, h = ms(values)
    return f"{m:.1f}% ± {h:.1f}"


def save(state):
    with open(f"{OUT}/state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)


def write_specs(state):
    """OUT/specs.txt: every pilot at its final N (the record). OUT/specs-<key>.txt: the pilots of that hero's
    opponents, one line for every other deck of its field; a deck of the field without a pilot stops the run."""
    by_label = {h["label"]: h for h in HEROES}
    with open(f"{OUT}/specs.txt", "w", encoding="utf-8") as f:
        f.write("# each deck's pilot at its final N of pass A (pilot_field_run.py)\n")
        for h in HEROES:
            f.write(f"{h['label']}|{spec(h, state[h['key']]['n'])}\n")
    paths = {}
    for h in HEROES:
        others = [label for label in labels_of(h) if label != h["label"]]
        missing = [label for label in others if label not in by_label]
        if missing or not others:
            fail(f"{h['label']}: its field's opponents without a pilot in the config: {missing or 'no opponent'}")
        paths[h["key"]] = f"{OUT}/specs-{h['key']}.txt"
        with open(paths[h["key"]], "w", encoding="utf-8") as f:
            f.write(f"# the opponents of {h['label']} in pass B, each at its final N of pass A\n")
            for label in others:
                f.write(f"{label}|{spec(by_label[label], state[by_label[label]['key']]['n'])}\n")
    return paths


state_path = f"{OUT}/state.json"
state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {}  # noqa: SIM115
if not ONLY:
    say(f"start {CONFIG} workers {W} pairs {PAIRS} allow-stale {STALE}")
    for h in HEROES:                                  # pass A, and each hero's final N
        if h["key"] in state:
            was = state[h["key"]].get("config")
            if was is None:
                say(f"{h['key']}: its state was written before the config was recorded; not compared")
            elif was != conf(h):
                fail(f"{h['key']}: the config changed since its pass A ({was} then, {conf(h)} now); "
                     f"clear {OUT} to start again")
            continue
        n = int(h["n"])
        a_file, a_log = gate(h, n, "A")
        r = ratio_of(a_log)
        say(f"A {h['key']} N {n} in-gate ratio {r}")
        entry = {"label": h["label"], "config": conf(h), "n0": n, "ratio0": r, "n": n, "ratio": r, "A": a_file,
                 "A_log": a_log}
        if r > 1.08:
            n2 = max(1, round(n / r))
            a_file, a_log = gate(h, n2, "A")
            r2 = ratio_of(a_log)
            say(f"A {h['key']} equal-CPU N {n2} in-gate ratio {r2}")
            entry.update(n=n2, ratio=r2, A=a_file, A_log=a_log)
        state[h["key"]] = entry
        save(state)
    specs_of = write_specs(state)
    for h in HEROES:                                  # pass B
        e = state[h["key"]]
        if "B" in e:
            continue
        b_file, b_log = gate(h, e["n"], "B", specs_of[h["key"]])
        e["ratioB"] = ratio_of(b_log)
        e["B"], e["B_log"] = b_file, b_log
        say(f"B {h['key']} N {e['n']} in-gate ratio {e['ratioB']}")
        save(state)

out = []


def add(*parts):
    out.append("".join(parts))


def over(mb, ma):
    return f"{mb / ma:.2f}" if ma > 1e-9 else "n/a (no gain in pass A)"


add(f"# Step 0: the pilot field ({time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime())})")
add("")
add(f"Config {CONFIG}; {PAIRS} pairs a hero and pass; baseline and untrained opponents {BASE}; points of win rate, ",
    "95% half-widths over pairs.")
add("")
allA, allB, alldrop, allkept, finished = [], [], [], [], 0
for h in HEROES:
    e = state.get(h["key"])
    if not e or "B" not in e:
        add(f"## {h['label']}: not finished")
        add("")
        continue
    finished += 1
    flabels = labels_of(h)
    a, b = load(e["A"]), load(e["B"])
    keys = sorted(set(a) & set(b))
    da = [a[k][0] - a[k][1] for k in keys]
    db = [b[k][0] - b[k][1] for k in keys]
    drop = [a[k][1] - b[k][1] for k in keys]
    kept = [db[i] - da[i] for i in range(len(keys))]
    allA += da
    allB += db
    alldrop += drop
    allkept += kept
    add(f"## {h['label']} (N {e['n']}; first N {e['n0']} ratio {e['ratio0']}; pass A ratio {e['ratio']}, ",
        f"pass B ratio {e.get('ratioB')}; {len(keys)} pairs)")
    add("")
    add(f"- pass A (opponents {BASE}): pilot {pct([a[k][0] for k in keys])}, ",
        f"default {pct([a[k][1] for k in keys])}, paired {pm(da)}")
    add(f"- pass B (opponents' own pilots): pilot {pct([b[k][0] for k in keys])}, ",
        f"default {pct([b[k][1] for k in keys])}, paired {pm(db)}")
    add(f"- the default pilot's fall A to B: {pm(drop)}")
    add(f"- the pilot's gain, B minus A: {pm(kept)}; B over A: {over(ms(db)[0], ms(da)[0])}")
    add("- by opponent, pass A pilot / default, pass B pilot / default:")
    for opp in sorted({a[k][2] for k in keys}):
        sub = [k for k in keys if a[k][2] == opp]
        add(f"  - {flabels[opp]} ({len(sub)} pairs): ",
            f"A {ms([a[k][0] for k in sub])[0]:.1f}% / {ms([a[k][1] for k in sub])[0]:.1f}%, ",
            f"B {ms([b[k][0] for k in sub])[0]:.1f}% / {ms([b[k][1] for k in sub])[0]:.1f}%")
    for tag in ("A_log", "B_log"):
        kept_lines = [x.rstrip() for x in lines(e[tag])
                      if "每步" in x or "放行" in x or "模型规则版本" in x or x.startswith("  对手 ")]
        add(f"- {tag}: ", " | ".join(kept_lines))
    add("")
add("## All heroes together")
add("")
if finished < len(HEROES):
    add(f"- {finished} of {len(HEROES)} heroes have both passes: no pooled numbers and no reading yet")
else:
    ma, mb = ms(allA)[0], ms(allB)[0]
    md = ms(alldrop)[0]
    add(f"- pairs: {len(allA)}")
    add(f"- pilot's gain, pass A: {pm(allA)}; pass B: {pm(allB)}; B minus A: {pm(allkept)}; B over A: {over(mb, ma)}")
    add(f"- the default pilot's fall A to B: {pm(alldrop)}")
    add(f"- reading 1 (EGG3.md): the fall is {'at least' if md >= 3 else 'under'} 3 points ",
        f"({'go on' if md >= 3 else 'STOP: the trained opponents are not harder'})")
    add(f"- reading 2: B's gain over A's is {over(mb, ma)} (under 0.5: much of what was learned only works against ",
        "the default pilot; near 1: it does not depend on the opponent's pilot)")
add("")
text = "\n".join(out)
with open(f"{OUT}/summary.md", "w", encoding="utf-8") as f:
    f.write(text + "\n")
print(text, flush=True)
say("done")
