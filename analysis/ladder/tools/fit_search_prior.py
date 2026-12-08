"""Train the optional search-ordering prior on actual legal choices in historical local games."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
from ladder import deal
from ladder.search_prior_challenger import action_features
from svsim.core.actions import from_dict, Mulligan
from svsim.core.engine import legal_actions, apply


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--logs", type=Path, nargs="+", required=True)
    ap.add_argument("--limit", type=int, default=600, help="games sampled per input file")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.limit < 1:
        ap.error("--limit must be positive")
    vocab = {}
    starts = []
    groups = []
    keys = []
    labels = []
    gamefold = []
    keeps = Counter()
    seen = Counter()
    accepted = 0
    for path in args.logs:
        with path.open("rb") as f:
            lines = sum(1 for _ in f)
            f.seek(0)
            take = min(lines, args.limit)
            picks = {j * lines // take for j in range(take)}
            for i, line in enumerate(f):
                if i not in picks:
                    continue
                g = json.loads(line)
                if g.get("result") != "normal":
                    continue
                _, s = deal.start(g)
                collected = []
                opening = []
                for rec in g["actions"]:
                    a = from_dict(rec)
                    legal = legal_actions(s)
                    if a not in legal:
                        break
                    if isinstance(a, Mulligan):
                        opening.extend(
                            (c.defn.card_id, j in a.indices) for j, c in enumerate(s.players[s.active].hand)
                        )
                    elif len(legal) > 1:
                        collected.append((list(action_features(s, legal)), legal.index(a)))
                    apply(s, a)
                if not s.over or s.winner != g["winner"]:
                    continue
                accepted += 1
                hold = (g["seed"] % 7) == 0
                if not hold:
                    for cid, redraw in opening:
                        seen[cid] += 1
                        keeps[cid] += redraw
                for options, j in collected:
                    groups.append(len(starts))
                    labels.append(len(starts) + j)
                    gamefold.append(hold)
                    for feats in options:
                        starts.append(len(keys))
                        keys.extend(vocab.setdefault(k, len(vocab)) for k in feats)
        print(path.name, accepted, flush=True)
    if not any(gamefold) or all(gamefold):
        ap.error("need replayable games with legal choices in both training and held-out folds")
    starts, groups, keys, labels = map(np.asarray, (starts, groups, keys, labels))
    options = np.repeat(np.arange(len(groups)), np.diff(np.append(groups, len(starts))))
    terms = np.repeat(np.arange(len(starts)), np.diff(np.append(starts, len(keys))))
    train = ~np.asarray(gamefold)
    chosen = np.zeros(len(starts))
    chosen[labels] = 1
    dimension = len(vocab)
    weights = np.zeros(dimension)
    for _ in range(90):
        logits = np.add.reduceat(weights[keys], starts)
        exp = np.exp(logits - np.maximum.reduceat(logits, groups)[options])
        p = exp / np.add.reduceat(exp, groups)[options]
        grad = (
            np.bincount(keys, weights=((p - chosen) * train[options])[terms], minlength=dimension)
            + 12.0 * weights
        )
        diag = np.bincount(keys, weights=(p * (1 - p) * train[options])[terms], minlength=dimension) + 12.0
        weights -= 0.2 * np.clip(grad / diag, -2.0, 2.0)
    # Score the parameters actually serialized, including pruning and rounding.
    saved_weights = np.where(np.abs(weights) > 0.025, np.round(weights, 5), 0.0)
    logits = np.add.reduceat(saved_weights[keys], starts)
    exp = np.exp(logits - np.maximum.reduceat(logits, groups)[options])
    held_out_probs = (exp / np.add.reduceat(exp, groups)[options])[labels[~train]]
    output = {
        "games": accepted,
        "decisions": len(groups),
        "held_out_decisions": int((~train).sum()),
        "held_out_cross_entropy": float(-np.log(held_out_probs).mean()),
        "weights": {k: round(float(weights[i]), 5) for k, i in vocab.items() if abs(weights[i]) > 0.025},
        "redraw": {str(k): round((keeps[k] + 5) / (n + 10), 4) for k, n in seen.items() if n >= 25},
    }
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
