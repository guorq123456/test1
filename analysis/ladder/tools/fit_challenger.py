"""Fit the opt-in challenger's linear evaluation from logged, fully replayable games.

Run with both the repository root and analysis/ladder on PYTHONPATH:
    python -m tools.fit_challenger --logs PATH ... --limit 2400 --out model.json
All selected rows from a single game belong to the same train/held-out fold.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np

from ladder import deal
from ladder.challenger import phase_index, side_stats
from svsim.cards import library
from svsim.core.actions import EndTurn, from_dict
from svsim.core.engine import apply, legal_actions
from svsim.search.evaluate import after_end_of_turn


def features(state, decks):
    key = Counter()
    for seat, p in enumerate(state.players):
        sign = 1 if seat == 0 else -1
        for i, value in enumerate(side_stats(p)):
            key[("stats", i)] += sign * value
        for zone, cards in (("hand", p.hand), ("field", p.field), ("crest", p.leader_area)):
            for c in cards:
                key[(zone, c.defn.card_id)] += sign
        # Absorb the deck/matchup's baseline strength during fitting. This constant cannot rank moves.
        key[("deck", tuple(sorted(c.card_id for c in decks[seat])))] += sign
    return [(k, v) for k, v in key.items() if v]


def read_game(g):
    decks, state = deal.start(g)
    rows = []
    for rec in g["actions"]:
        action = from_dict(rec)
        if state.over or action not in legal_actions(state):
            return []
        if isinstance(action, EndTurn):
            leaf = after_end_of_turn(state)
            if not leaf.over:
                rows.append((phase_index(leaf), features(leaf, decks)))
        apply(state, action)
    return rows if state.over and g["winner"] == state.winner else []


def fit(rows):
    indexes, cols, vals, starts, owners, train, ys = {}, [], [], [], [], [], []
    for x, y, valid in rows:
        starts.append(len(cols))
        for key, value in x:
            cols.append(indexes.setdefault(key, len(indexes)))
            vals.append(value)
            owners.append(len(ys))
        train.append(not valid)
        ys.append(y)
    cols, vals, owners = np.array(cols), np.array(vals), np.array(owners)
    y, train = np.array(ys), np.array(train)
    if not train.any() or train.all():
        raise ValueError("need both training and held-out games per phase")
    # Diagonal preconditioner and curvature-bound backtracking; ridge regularized binomial log loss.
    w = np.zeros(len(indexes))
    reg = np.full(len(w), 12.0)
    for key, idx in indexes.items():
        if key[0] == "stats":
            reg[idx] = 1.0
    h = 0.25 * np.bincount(cols, weights=vals**2 * train[owners], minlength=len(w)) + reg

    def evaluate(w):
        z = np.add.reduceat(vals * w[cols], starts)
        return np.logaddexp(0, z) - y * z, z

    for _ in range(100):
        losses, z = evaluate(w)
        gradrow = (1 / (1 + np.exp(-np.clip(z, -50, 50))) - y) * train
        d = (np.bincount(cols, weights=vals * gradrow[owners], minlength=len(w)) + reg * w) / h
        objective = losses[train].sum() + 0.5 * (reg * w**2).sum()
        step = 1.0
        while step > 1e-6:
            nxt = w - step * d
            if evaluate(nxt)[0][train].sum() + 0.5 * (reg * nxt**2).sum() <= objective:
                break
            step *= 0.5
        w = w - step * d
    score = evaluate(w)[0][~train].mean()
    params = {z: {} for z in ("stats", "hand", "field", "crest")}
    for (zone, key), idx in indexes.items():
        if zone in params:
            params[zone][key] = round(float(w[idx]), 6)
    params["stats"] = [params["stats"].get(i, 0.0) for i in range(14)]
    return params, round(float(score), 6)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--logs", type=Path, nargs="+", required=True)
    ap.add_argument("--limit", type=int, default=2400, help="records selected per log file")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.limit < 1:
        ap.error("--limit must be positive")
    phases = [[], [], []]
    n = attempts = 0
    fingerprints = []
    for path in args.logs:
        # A deterministic evenly spread sample avoids fitting to just the first deck pairing.
        with path.open("rb") as f:
            lines = sum(1 for _ in f)
            f.seek(0)
            next_pick = 0
            for i, line in enumerate(f):
                if next_pick >= args.limit or i != next_pick * lines // min(lines, args.limit):
                    continue
                next_pick += 1
                g = json.loads(line)
                if g.get("result") != "normal":
                    continue
                attempts += 1
                rows = read_game(g)
                if not rows:
                    continue
                n += 1
                identity = hashlib.sha256(str(g["seed"]).encode()).hexdigest()
                valid = int(identity[:8], 16) % 5 == 0
                for phase, x in rows:
                    phases[phase].append((x, int(g["winner"] == 0), valid))
                fingerprints.append((path.name, i, g["seed"]))
        print(f"{path.name}: cumulative accepted {n}/{attempts}", flush=True)
    model = {
        "games": n,
        "attempts": attempts,
        "sample_sha256": hashlib.sha256(repr(fingerprints).encode()).hexdigest(),
        "phases": [],
        "held_out_logloss": [],
    }
    for rows in phases:
        param, loss = fit(rows)
        model["phases"].append(param)
        model["held_out_logloss"].append(loss)
    args.out.write_text(json.dumps(model, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: v for k, v in model.items() if k != "phases"})


if __name__ == "__main__":
    main()
