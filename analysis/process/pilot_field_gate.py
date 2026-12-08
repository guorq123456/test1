"""The pilot field: one hero's pilot against decks that play pilots of their own (analysis/pilot/EGG3.md).

    py analysis/process/pilot_field_gate.py --hero glory/FOREST-1 --field analysis/pilot/fields/league4.txt \
        --specs analysis/pilot/fields/league4-specs.txt --x "mcts:50+plan+setnet=NET+netmid+netany" \
        --seed 97533000 --pairs 300 --workers 22 --out runs/league/field-gloryforest-pilots.jsonl --allow-stale
    ... and the same line without --specs: every opponent plays --opp (the other pass over the same deals)

svsim.tools.herogate with one difference: an opponent whose label is in --specs (lines `label|spec`, # comments)
plays that spec; the others play --opp. The pairs, deals, seats, agent seeds, the output file and the report are
herogate's own (play_pair, report), so a run without --specs is herogate's run with the same arguments. After the
report: the opponents' CPU per searched decision in the hero's X games and in its baseline games, and their moves, so
the two passes' opponents can be compared for compute. Run from the repo root with PYTHONPATH set to it; resumable.
Nothing in svsim/ changes.

Condition: 对手卡表已知（牌序、手牌未知）.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from multiprocessing import Pool

from svsim.tools.herogate import CONDITION, _InProcess, cpu, opponents, play_pair, report


def read_specs(path: str | None) -> dict:
    """{label: spec} from lines `label|spec`; blank lines and # comments are skipped."""
    out: dict = {}
    if not path:
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            label, _, spec = line.partition("|")
            if not spec or label in out:
                raise SystemExit(f"{path}: bad or repeated line for {label!r}")
            out[label.strip()] = spec.strip()
    return out


def opp_cpu(done: list, arm: str) -> tuple:
    """The opponents' CPU seconds per searched decision in the hero's `arm` games, and how many decisions."""
    t = sum(g["opp_cpu"] for d in done for g in d["games"] if g["arm"] == arm)
    n = sum(g["opp_moves"] for d in done for g in d["games"] if g["arm"] == arm)
    return t / max(n, 1), n


def main() -> None:
    from svsim.tools.deckgate import read_field
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hero", required=True, help="the field label of the hero's deck")
    ap.add_argument("--field", required=True, help="the decks (lines label|deck code)")
    ap.add_argument("--specs", default=None, help="lines label|spec: the opponents that play a pilot of their own")
    ap.add_argument("--x", required=True, help="the pilot under test, on the hero's side")
    ap.add_argument("--base", default="mcts:100+plan", help="the baseline pilot, on the hero's side")
    ap.add_argument("--opp", default="mcts:100+plan", help="the agent of an opponent without a line in --specs")
    ap.add_argument("--seed", type=int, required=True, help="pair k plays deal seed + k")
    ap.add_argument("--pairs", type=int, default=300)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=None)
    ap.add_argument("--allow-stale", action="store_true",
                    help="let a model trained on other rules through (learn.provenance; printed in the output)")
    args = ap.parse_args()
    field = read_field(args.field)
    labels = [label for label, _ in field]
    hero = labels.index(args.hero) if args.hero in labels else None
    opps = opponents(field, args.hero)
    specs = read_specs(args.specs)
    unknown = sorted(set(specs) - set(labels))
    if unknown:
        raise SystemExit(f"--specs names decks the field does not have: {', '.join(unknown)}")
    opp_spec = {i: specs.get(labels[i], args.opp) for i in opps}
    done: dict = {}
    if args.out and os.path.exists(args.out):
        with open(args.out, encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                done[d["k"]] = d
    if args.out and os.path.dirname(args.out):
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
    print(f"条件：英雄 {args.hero} 对 {len(opps)} 套对手轮流（{args.field}）；每对 = 一副发牌，X 和基线各坐两边；{CONDITION}",
          flush=True)
    print(f"X = {args.x}\n基线 = {args.base}", flush=True)
    for i in opps:
        own = labels[i] in specs
        print(f"  对手 {labels[i]}：{'它自己的驾驶员 ' if own else ''}{opp_spec[i]}", flush=True)
    from svsim.learn.provenance import guard, pending_rulings_line, simulator_line
    print(simulator_line(args.x, args.allow_stale), flush=True)
    print(f"种子：{args.seed}～{args.seed + args.pairs - 1}", flush=True)
    print(pending_rulings_line(), flush=True)
    guard([args.x, args.base, *sorted(set(opp_spec.values()))], args.allow_stale, out=lambda s: print(s, flush=True))
    print("BLAS 线程：" + "，".join(f"{k}={os.environ.get(k, '未设')}" for k in
                                  ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")), flush=True)
    todo = [(k, args.seed + k, opps[k % len(opps)], field[hero][1], field[opps[k % len(opps)]][1], args.x, args.base,
             opp_spec[opps[k % len(opps)]]) for k in range(args.pairs) if k not in done]
    t0 = time.time()
    fh = open(args.out, "a", encoding="utf-8") if args.out else None  # noqa: SIM115
    with (Pool(args.workers) if args.workers > 1 else _InProcess()) as pool:
        for res in pool.imap_unordered(play_pair, todo):
            done[res["k"]] = res
            if fh:
                fh.write(json.dumps(res) + "\n")
                fh.flush()
            if len(done) % 25 == 0:
                print(f"  …{len(done)} 对 {time.time() - t0:.0f}s", flush=True)
    if fh:
        fh.close()
    results = [done[k] for k in sorted(done) if k < args.pairs]
    for line in report(results, labels):
        print(line, flush=True)
    (ox, nx), (ob, nb) = opp_cpu(results, "x"), opp_cpu(results, "base")
    print(f"对手每步（搜索过的决定）CPU：X 的局 {1000 * ox:.0f} ms（{nx} 步），基线的局 {1000 * ob:.0f} ms（{nb} 步）；"
          f"英雄基线每步 {1000 * cpu(results, 'base'):.0f} ms", flush=True)


if __name__ == "__main__":
    main()
