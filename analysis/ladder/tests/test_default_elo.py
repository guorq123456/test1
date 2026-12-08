"""A forfeit or a missing mate must never certify +200 in a two-seat mirror."""
import json
import sys

import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from default_elo import make_jobs, summarize


def test_only_complete_normal_pairs_can_certify(tmp_path):
    rows = [{"ids": ["m1"], "deck": "deck", "strategy": "incumbent"}]
    plan = {"pairs": 128, "opponents": rows, "first_seed": 100, "candidate": "candidate"}
    games = make_jobs(rows, "candidate", 100, plan["pairs"])
    for game in games:
        seat = game["strategies"].index("candidate")
        game.update(result="normal", winner=seat)
    path = tmp_path / "results.jsonl"

    def check():
        path.write_text("".join(json.dumps(g) + "\n" for g in games), encoding="utf-8")
        return summarize(plan, path)

    assert check()["passes_all"]
    games[0]["result"] = "crash"
    assert not check()["passes_all"]
    games[0]["result"] = "void"
    report = check()
    assert not report["passes_all"]
    assert report["opponents"][0]["complete_pairs"] == 127
    games[0]["result"] = "normal"
    games.pop()
    assert not check()["passes_all"]
    for game in games:
        game["winner"] = 0  # deterministic first-seat advantage; each pair averages 0.5
    assert check()["opponents"][0]["score"] == .5


def test_wrong_seed_and_missing_opponent_cannot_pass(tmp_path):
    rows = [{"ids": [m], "deck": "deck", "strategy": "incumbent"} for m in ("m1", "m2")]
    plan = {"pairs": 128, "opponents": rows, "first_seed": 100, "candidate": "candidate"}
    games = [g for g in make_jobs(rows, "candidate", 100, 128) if g["labels"]["opponent"] == "m1"]
    for g in games:
        g.update(result="normal", winner=g["labels"]["candidate_seat"])
    path = tmp_path / "log"
    def check():
        path.write_text("".join(json.dumps(g) + "\n" for g in games), encoding="utf-8")
        return summarize(plan, path)
    assert not check()["passes_all"]
    games[0]["seed"] += 1
    with pytest.raises(ValueError, match="seed differs"):
        check()


def test_ui_mirror_uses_frozen_normal_even_after_promotion():  # host: receipt id redacted
    from ui_default_gate import ui_rows
    from svsim.ui.session import level_spec
    from ladder.runner import load_deck
    rows = ui_rows()
    promoted = next(r for r in rows if r["ids"] == ["S-REDACTED-1"])
    cards = load_deck(promoted["deck"])
    assert promoted["strategy"] == "mcts:100+plan"
    key = promoted["ui_deck_key"]
    assert level_spec("normal-frozen", key, key, ai_cards=cards) == promoted["strategy"]
    assert next(r for r in rows if r["ids"] == ["rhino"])["strategy"] == "mcts:115+plan+learned+phased=ref-5558960+reuse+mull=default"
    from svsim.ui.league_coach import available
    if available():
        assert level_spec("normal", key, key, ai_cards=cards).startswith("coach:S-REDACTED-1:")
