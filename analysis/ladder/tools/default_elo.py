"""Offline mirror matches against the active pool plus the P4 round-robin finalists.

Use --list to inspect the full roster; --only selects comma-separated member/receipt IDs
for development. One independent deal is the unit of inference, with the seats swapped.
A confirmation run needs an untouched seed bank, fixed candidate and predeclared sample size.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT), str(HERE.parents[1])]

from ladder.pool import Pool
from ladder import runner

TARGET = 1 / (1 + 10 ** (-200 / 400))


def roster(host):
    pool = Pool(host / "pool")
    if not pool.members:
        raise ValueError(f"empty pool: {host}")
    rows = {}
    def add(identifier, deck, spec):
        key = (deck, spec)
        if key in rows:
            rows[key]["ids"].append(identifier)
        else:
            rows[key] = {"ids": [identifier], "deck": deck, "strategy": spec}
    for m in pool.active():
        add(m.mid, m.deck_code, m.strategy)
    special = json.loads((host / "special/P4/rr-plan.json").read_text(encoding="utf-8"))
    for m in special["members"].values():
        identifier = m["receipt"]
        sub = host / "subs" / identifier / "submission.json"
        add(identifier, json.loads(sub.read_text(encoding="utf-8"))["deck"], m["spec"])
    return list(rows.values())


def make_jobs(rows, candidate, start, pairs):
    jobs = []
    for k in range(pairs):
        for i, row in enumerate(rows):
            seed = start + k * len(rows) + i
            for seat in (0, 1):
                agents = [row["strategy"]] * 2
                agents[seat] = row.get("resolved_candidate", candidate)
                mid = row["ids"][0]
                jobs.append(dict(id=f"{mid}-{seed}-{seat}", seed=seed, first=0,
                                 decks=[row["deck"]] * 2, strategies=agents,
                                 labels={"opponent": mid, "candidate_seat": seat}))
    return jobs


def summarize(plan, path):
    rows, planned = plan["opponents"], plan["pairs"]
    mids = [row["ids"][0] for row in rows]
    if not mids or len(set(mids)) != len(mids) or planned < 1:
        raise ValueError("expected a nonempty roster of distinct opponents and at least one seed")
    jobs = make_jobs(rows, plan["candidate"], plan["first_seed"], planned)
    expected = {j["id"]: j for j in jobs}
    groups = defaultdict(dict)
    problems = defaultdict(Counter)
    totals = defaultdict(Counter)
    cpu = defaultdict(lambda: [0, 0])
    for line in path.open(encoding="utf-8"):
        g = json.loads(line)
        original = expected.pop(g["id"], None)
        if original is None:
            raise ValueError(f"unknown or duplicate job: {g['id']}")
        for key in ("seed", "labels", "decks", "strategies"):
            if g[key] != original[key]:
                raise ValueError(f"{key} differs from the frozen job: {g['id']}")
        if g.get("first_arg", g.get("first")) != original["first"]:
            raise ValueError(f"first seat differs from the frozen job: {g['id']}")
        label = g["labels"]
        mid, seat, seed = label["opponent"], label["candidate_seat"], g["seed"]
        bank = groups[mid].setdefault(seed, {})
        if seat in bank:
            raise ValueError(f"duplicate game {g['id']}")
        status = g["result"]
        if status not in ("normal", "draw"):
            problems[mid][status] += 1
        if status == "void":
            bank[seat] = None
            continue
        if status == "draw" and g["winner"] is not None or status == "normal" and g["winner"] not in (0, 1):
            raise ValueError(f"inconsistent winner and status: {g['id']}")
        score = 0.5 if g["winner"] is None else float(g["winner"] == seat)
        totals[mid]["W" if score == 1 else "D" if score == 0.5 else "L"] += 1
        bank[seat] = score
        for s, ticks, _ in g.get("steps", []):
            cpu[mid][int(s != seat)] += ticks
    results = []
    for row in rows:
        mid = row["ids"][0]
        scores = [sum(p.values()) / 2 for p in groups[mid].values()
                  if len(p) == 2 and None not in p.values()]
        n = len(scores)
        rate = sum(scores) / n if n else None
        # Simultaneous, one-sided 95% Hoeffding bounds on scores in [0,1].
        low = max(0., rate - math.sqrt(math.log(len(rows) / 0.05) / (2 * n))) if n else None
        complete = n == planned and not problems[mid]
        elo = 400 * math.log10(rate / (1 - rate)) if rate is not None and 0 < rate < 1 else None
        results.append(dict(opponent=mid, aliases=row["ids"], WDL=[totals[mid][x] for x in "WDL"],
                            complete_pairs=n, score=rate, elo_interior=elo, score_lower=low,
                            pass_200=bool(complete and low >= TARGET), anomalies=dict(problems[mid]),
                            cpu_ratio=cpu[mid][0] / cpu[mid][1] if cpu[mid][1] else None))
    return {"target_score": TARGET, "passes_all": all(r["pass_200"] for r in results),
            "requested_pairs": planned, "opponents": results}


def fingerprint(host, scope):
    """Hash code, strategy selection, models and field data that can change this run."""
    tools = HERE.parent
    ladder = tools.parent
    inputs = [("sim", ROOT / "svsim"), ("models", ROOT / "analysis/scaling/models"),
              ("field", ROOT / "analysis/pilot/fields/bot-frozen7.txt"),
              ("referee", ladder / "ladder"), ("elo", HERE)]
    if scope == "ui-normal":
        inputs.extend([("native_gate", tools / "ui_default_gate.py"), ("coaches", ladder / "coachpack")])
    else:
        inputs.extend([("submissions", host / "subs/code"), ("selector", tools / "coach_roster.py"),
                       ("value_fit", tools / "fit_challenger.py"), ("prior_fit", tools / "fit_search_prior.py")])
    extensions = {".py", ".json", ".npz", ".csv", ".tsv", ".txt"}
    h = hashlib.sha256()
    for label, source in inputs:
        if not source.exists():
            raise FileNotFoundError(source)
        files = [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.suffix in extensions)
        for file in files:
            relative = file.name if source.is_file() else file.relative_to(source).as_posix()
            h.update(f"{label}/{relative}".encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", type=Path, default=Path("C:/claude/ladder-host"))
    p.add_argument("--candidate", default="py:ladder.challenger:Challenger")
    p.add_argument("--out", type=Path)
    p.add_argument("--seed", type=int)
    p.add_argument("--pairs", type=int, default=2)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--opponents", choices=["league", "ui-normal"], default="league")
    p.add_argument("--only")
    p.add_argument("--list", action="store_true")
    args = p.parse_args()
    if args.opponents == "ui-normal":
        from ui_default_gate import ui_rows
        rows = ui_rows()
    else:
        rows = roster(args.host)
    full_size = len(rows)
    if args.only:
        ids = set(args.only.split(","))
        missing = ids.difference(x for row in rows for x in row["ids"])
        if missing:
            p.error(f"unknown opponents {sorted(missing)}")
        rows = [r for r in rows if ids.intersection(r["ids"])]
    if args.list:
        print(json.dumps(rows, indent=1))
        return
    if args.out is None or args.seed is None or args.pairs < 1 or not 1 <= args.workers <= 23:
        p.error("supply new --out DIR, --seed INT, positive --pairs and 1..23 workers")
    if args.opponents == "ui-normal":
        from svsim.ui.session import level_spec
        if not args.candidate.startswith("ui:"):
            p.error("UI matches use a native UI level, for example --candidate ui:coach")
        level = args.candidate[3:]
        for row in rows:
            key = row["ui_deck_key"]
            cards = runner.load_deck(row["deck"])
            row["resolved_candidate"] = level_spec(level, key, key, ai_cards=cards)
    elif args.candidate in ("host:coach", "host:review", "host:budget"):
        from coach_roster import select_coach
        for row in rows:
            coach = select_coach(row["deck"])
            mode = args.candidate.split(":")[1]
            row["resolved_candidate"] = coach if mode == "coach" else f"{mode}:{coach}"
    os.environ["LADDER_EXTRA_PATH"] = str((args.host / "subs/code").resolve())
    plan = {"scope": args.opponents, "candidate": args.candidate, "pairs": args.pairs, "first_seed": args.seed,
            "source_sha256": fingerprint(args.host, args.opponents), "opponents": rows}
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    log = args.out / "games.jsonl"
    jobs = make_jobs(rows, args.candidate, args.seed, args.pairs)
    if args.opponents == "ui-normal":
        from ui_default_gate import play_ui_jobs
        play_ui_jobs(jobs, log, args.workers)
    else:
        runner.run(jobs, str(log), workers=args.workers, key=None)
    report = summarize(plan, log)
    if args.opponents == "ui-normal":
        from ui_default_gate import add_intervals
        add_intervals(report, log)
    report["source_unchanged"] = fingerprint(args.host, args.opponents) == plan["source_sha256"]
    report["passes_selected"] = report["passes_all"] and report["source_unchanged"]
    report["passes_all"] = report["passes_selected"] and len(rows) == full_size
    (args.out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{len(rows)} opponents, pass all: {report['passes_all']}")

if __name__ == "__main__":
    main()
