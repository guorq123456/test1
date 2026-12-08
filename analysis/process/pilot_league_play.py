"""Self-play for one hero against a pool whose decks may each have a pilot of their own (analysis/pilot/EGG3.md).

    py analysis/process/pilot_league_play.py --pool analysis/pilot/fields/league4.txt --hero glory/FOREST-1 \
        --hero-spec "mcts:N+plan+setnet=NET+netmid+netany" --spec mcts:100+plan \
        --opp-specs runs/pilot-DECK-bot-g1/league/opp-specs.txt --base S --shards 0 10 --workers 22 --out DIR

`svsim.learn.scaledata play --pool --hero --hero-spec` with one difference: an opponent whose label has a line in
--opp-specs (`label|spec`) plays that spec, the others --spec. Shards, games, deals, seats, agent seeds, the
opponent drawn for each game (scaledata.hero_pair), the part files and the finished shards are scaledata's own
(its _play, _read_part, _finish), so the records go through `scaledata encode` and learn.midrows as before, and a
run without --opp-specs writes the records `scaledata play` writes. Resumable the same way. It prints one line a
model with its rules status (learn.provenance), which `scaledata play` does not; a model trained on other rules is
named, not stopped. Nothing in svsim/ changes. Run from the repo root with PYTHONPATH set to it.
"""
from __future__ import annotations

import argparse
import json
import time
from multiprocessing import Pool
from pathlib import Path

from pilot_field_gate import read_specs                      # beside this file

from svsim.learn.provenance import LABEL, model_info, models_in_spec, status
from svsim.learn.scaledata import _finish, _play, _read_part, _sha256, hero_pair, pool_of


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pool", required=True, help="deck codes (lines label|code)")
    ap.add_argument("--hero", required=True, help="the pool label of the hero's deck")
    ap.add_argument("--hero-spec", required=True, help="the hero's agent")
    ap.add_argument("--spec", default="mcts:100+plan", help="the agent of an opponent without a line in --opp-specs")
    ap.add_argument("--opp-specs", default=None, help="lines label|spec: the opponents that play a pilot of their own")
    ap.add_argument("--base", type=int, required=True, help="the seed of shard 0")
    ap.add_argument("--stride", type=int, default=2, help="shard k is seed BASE + STRIDE * k")
    ap.add_argument("--shards", type=int, nargs=2, required=True, metavar=("FROM", "TO"))
    ap.add_argument("--per-shard", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--every", type=int, default=500, help="print progress every this many games")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    decks = pool_of(args.pool)
    labels = [d[0] for d in decks]
    specs = read_specs(args.opp_specs)
    unknown = sorted(set(specs) - set(labels))
    if unknown:
        raise SystemExit(f"--opp-specs names decks the pool does not have: {', '.join(unknown)}")
    named = []                                   # one line a model, as the gates print; self-play is not stopped
    for spec in [args.hero_spec, args.spec, *specs.values()]:
        for m in models_in_spec(spec):
            if m in named:
                continue
            named.append(m)
            try:
                st, changed = status(model_info(m))
                extra = f"，{len(changed)} 个规则文件已改（自对弈不拦，只记这一行）" if st == "stale" else ""
                print(f"模型规则版本：{Path(m).name} {LABEL.get(st, st)}{extra}", flush=True)
            except Exception as e:                # noqa: BLE001  a model that cannot be read fails in the workers
                print(f"模型规则版本：{Path(m).name} 读不了（{e!r}）", flush=True)
    todo, seeds = [], []
    for k in range(args.shards[0], args.shards[1]):
        seed = args.base + args.stride * k
        if (out / f"rec-{seed}.jsonl.gz").exists() or _finish(out, seed, args.per_shard):
            continue
        have = {r["g"] for r in _read_part(out / f"rec-{seed}.part.jsonl")}
        seeds.append(seed)
        for g in range(args.per_shard):
            if g in have:
                continue
            mine, other = hero_pair(decks, args.hero, seed, g)
            todo.append((seed, g, mine, other, args.hero_spec, specs.get(other[0], args.spec)))
    print(json.dumps({"spec": args.spec, "pool": args.pool, "pool_sha256": _sha256(args.pool), "pool_labels": labels,
                      "hero": args.hero, "hero_spec": args.hero_spec,
                      "opp_specs": {label: specs[label] for label in labels if label in specs and label != args.hero},
                      "base": args.base, "stride": args.stride, "shards": args.shards, "per_shard": args.per_shard,
                      "open_shards": seeds, "games_to_play": len(todo), "workers": args.workers},
                     ensure_ascii=False), flush=True)
    if not todo:
        return
    left = {s: sum(1 for j in todo if j[0] == s) for s in seeds}
    handles = {s: open(out / f"rec-{s}.part.jsonl", "a", encoding="utf-8") for s in seeds}  # noqa: SIM115
    t0, cpu = time.time(), 0.0
    try:
        with Pool(args.workers) as pool:
            for n, (seed, record) in enumerate(pool.imap_unordered(_play, todo, chunksize=1), 1):
                fh = handles[seed]
                fh.write(json.dumps(record) + "\n")
                fh.flush()
                cpu += record["cpu"]
                left[seed] -= 1
                if left[seed] == 0:
                    fh.close()
                    _finish(out, seed, args.per_shard)
                if n % args.every == 0 or n == len(todo):
                    wall = time.time() - t0
                    print(json.dumps({"games": n, "of": len(todo), "wall_s": round(wall),
                                      "cpu_s_per_game": round(cpu / n, 2),
                                      "games_per_hour": round(3600 * n / max(wall, 1e-9))}), flush=True)
    finally:
        for fh in handles.values():
            if not fh.closed:
                fh.close()


if __name__ == "__main__":
    main()
