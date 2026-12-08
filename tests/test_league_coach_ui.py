"""Local league coaching through the same session as the browser."""
from copy import deepcopy

import pytest

from svsim.tools.web import package_sources
from svsim.ui import league_coach
from svsim.ui.session import Session, level_spec


def coach_reference():
    return next(pair for pair in league_coach.roster() if pair[0]["receipt"] == "S-REDACTED-2")


def test_roster_match_and_verified_source_fallback(tmp_path, monkeypatch):
    original, counts = coach_reference()
    ids = list(counts.elements())
    assert league_coach.best_reference(original["craft"], ids)["receipt"] == original["receipt"]
    assert league_coach.best_reference(original["craft"], ids[:19]) is None

    # A fresh install with a known historical deck still needs its exact policy source.
    monkeypatch.setattr(league_coach, "PACK", tmp_path)
    baseline = level_spec("normal", "rhino", "custom")
    assert level_spec("coach", "rhino", "custom", ids) == baseline
    (tmp_path / "__init__.py").touch()
    assert level_spec("coach", "rhino", "custom", ids) == baseline
    league_coach.source(original).write_text("unrelated = True", encoding="utf-8")
    assert level_spec("coach", "rhino", "custom", ids) == baseline
    row = {**original, "sha256": league_coach.digest(league_coach.source(original))}
    monkeypatch.setattr(league_coach, "roster", lambda: [(row, counts)])
    expected = f"coach:{row['receipt']}:{row['sha256']}"
    assert level_spec("coach", "rhino", "custom", ids) == expected
    assert level_spec("coach", "pirate", "custom", ids) == expected


def test_public_static_bundle_excludes_local_coaches():
    assert not any("coachpack/" in path for path in package_sources())


def step(session, view):
    if view["active"] == 1:
        return session.ai_step()
    if view["phase"] == "mulligan":
        return session.mulligan([])
    return session.act(0)


@pytest.mark.skipif(not league_coach.available(), reason="local historical coaches are optional")
@pytest.mark.parametrize("level,receipt,seed", [("coach", "S-REDACTED-2", 3110), ("normal", "S-REDACTED-1", 9491)])
def test_local_coach_resume_replays_its_observations_and_choices(level, receipt, seed):
    row = next(row for row, _ in league_coach.roster() if row["receipt"] == receipt)
    session = Session()
    view = session.start("rhino", {"name": receipt, "code": row["deck"]}, level, seed, "ai")
    assert session.record["bot"]["level"] == level
    assert session.record["bot"]["coach"] == receipt
    assert any(receipt in entry for entry in view["log"])
    for _ in range(22):
        view = step(session, view)
    restored = Session()
    restored_view = restored.resume(deepcopy(session.record_data()))
    for _ in range(12):
        view = step(session, view)
        restored_view = step(restored, restored_view)
    assert restored.record["actions"] == session.record["actions"]

def test_promoted_normal_requires_exact_cards_and_pinned_source(tmp_path, monkeypatch):
    row, counts = next(pair for pair in league_coach.roster() if pair[0]["receipt"] == "S-REDACTED-1")
    ids = list(counts.elements())
    frozen = level_spec("normal-frozen", "rhino", "custom", ids)
    assert frozen == "mcts:100+plan"

    monkeypatch.setattr(league_coach, "PACK", tmp_path)
    assert level_spec("normal", "rhino", "custom", ids) == frozen
    assert "normal_coach" not in Session().ratings()
    assert not any(d["key"] == "S-REDACTED-1" for d in Session().bot_decks()["decks"])
    (tmp_path / "__init__.py").touch()
    league_coach.source(row).write_text("different_policy = True", encoding="utf-8")
    assert level_spec("normal", "rhino", "custom", ids) == frozen

    row = {**row, "sha256": league_coach.digest(league_coach.source(row))}
    monkeypatch.setattr(league_coach, "roster", lambda: [(row, counts)])
    expected = league_coach.coach_spec(row)
    assert Session().ratings()["normal_coach"]["receipt"] == "S-REDACTED-1"
    assert any(d["key"] == "S-REDACTED-1" for d in Session().bot_decks()["decks"])
    assert level_spec("normal", "rhino", "custom", ids[::-1]) == expected
    assert level_spec("normal", "rhino", "bot/S-REDACTED-1") == expected
    assert level_spec("normal-frozen", "rhino", "bot/S-REDACTED-1") == frozen
    replacement = next(i for i, count in counts.items() if i != ids[-1] and count < 3)
    changed = ids[:-1] + [replacement]
    assert Session().check_deck(changed, row["craft"])["problems"] == []
    assert level_spec("normal", "rhino", "custom", changed) == frozen
    assert level_spec("normal", "rhino", "custom", ids[:-1]) == frozen
    assert level_spec("normal-frozen", "rhino", "pirate") == level_spec("normal", "rhino", "pirate")
    # The player's deck can be S-REDACTED-1 while the computer's deck still gets its old pilot.
    assert level_spec("normal", "bot/S-REDACTED-1", "bot/T1-HAVEN-1") == level_spec(
        "normal-frozen", "bot/S-REDACTED-1", "bot/T1-HAVEN-1")

def test_install_stages_private_sources_under_the_restricted_directory(tmp_path, monkeypatch):
    from svsim.tools import coachpack

    target = tmp_path / "repo/analysis/ladder/coachpack"
    target.parent.mkdir(parents=True)
    host = tmp_path / "host"
    folder = host / "subs/code"
    folder.mkdir(parents=True)
    module = folder / "sub_example.py"
    module.write_text("value = 1", encoding="utf-8")
    row = {"strategy": "py:sub_example:Pilot", "sha256": league_coach.digest(module)}
    monkeypatch.setattr(league_coach, "PACK", target)
    monkeypatch.setattr(coachpack, "PACK", target)
    monkeypatch.setattr(coachpack, "roster", lambda: [(row, {})])
    checked = []
    def staging_digest(path):
        checked.append(path)
        return league_coach.digest(path)
    monkeypatch.setattr(coachpack, "digest", staging_digest)
    module.write_text("unverified", encoding="utf-8")
    with pytest.raises(ValueError, match="pinned source"):
        coachpack.install(host)
    assert not league_coach.available() and not list(target.iterdir())
    module.write_text("value = 1", encoding="utf-8")
    coachpack.install(host)
    assert league_coach.available()
    assert (target / "sub_example.py").read_bytes() == module.read_bytes()
    assert all(target in path.parents for path in checked)
    coachpack.install(host)
