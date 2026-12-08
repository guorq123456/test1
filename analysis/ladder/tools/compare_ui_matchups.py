"""Compare the coach and ordinary UI policy on the same deck against frozen nonmirror opponents."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from default_elo import runner
from ui_default_gate import play_ui_jobs, ui_rows
from svsim.ui.league_coach import select
from svsim.ui.session import level_spec


def specs(row, enemy):
    own_cards = runner.load_deck(row["deck"])
    normal = level_spec("normal-frozen", enemy["ui_deck_key"], row["ui_deck_key"], ai_cards=own_cards)
    return normal, select(own_cards, normal)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deck", required=True)
    parser.add_argument("--against", required=True, help="comma-separated UI gate roster IDs")
    parser.add_argument("--pairs", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = {row["ids"][0]: row for row in ui_rows()}
    own = rows[args.deck]
    opponents = args.against.split(",")
    if args.pairs < 1 or args.deck in opponents or len(opponents) != len(set(opponents)):
        parser.error("provide positive pairs and distinct nonmirror opponents")
    jobs = []
    for i, mid in enumerate(opponents):
        enemy = rows[mid]
        _, opponent = specs(enemy, own)
        normal, coach = specs(own, enemy)
        for k in range(args.pairs):
            seed = args.seed + k * len(opponents) + i
            for seat in (0, 1):
                decks = [enemy["deck"]] * 2
                decks[seat] = own["deck"]
                for name, spec in (("normal", normal), ("coach", coach)):
                    strategies = [opponent] * 2
                    strategies[seat] = spec
                    jobs.append(
                        dict(
                            id=f"{mid}-{seed}-{seat}-{name}",
                            seed=seed,
                            first=0,
                            decks=decks,
                            strategies=strategies,
                            labels=dict(opponent=mid, candidate_seat=seat, version=name),
                        )
                    )
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "plan.json").write_text(json.dumps(jobs, indent=1), encoding="utf-8")
    log = args.out / "games.jsonl"
    play_ui_jobs(jobs, log, args.workers)
    scores = defaultdict(list)
    for line in log.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        labels = rec["labels"]
        score = 0.5 if rec["winner"] is None else float(rec["winner"] == labels["candidate_seat"])
        scores[labels["opponent"], labels["version"]].append(score)
    summary = {}
    for mid in opponents:
        old = scores[mid, "normal"]
        new = scores[mid, "coach"]
        if len(old) != len(new) or len(old) != args.pairs * 2:
            raise ValueError(f"incomplete evaluation for {mid}")
        summary[mid] = dict(
            games_per_policy=len(old),
            normal_points=sum(old),
            coach_points=sum(new),
            score_delta=mean(new) - mean(old),
        )
    out = json.dumps(summary, indent=2)
    (args.out / "report.json").write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
