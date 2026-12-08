"""Safety of the candidate game-policy wrappers at existing entry points."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from ladder import guard, runner
from ladder.interface import PlayerStrategy
from ladder.review_coach import CoachReview
from svsim.core.actions import EndTurn
from svsim.core.enums import Phase


def test_review_preserves_solved_move_when_search_tree_is_stale():
    # A replay after a previous ordinary search can have a stale populated tree when
    # the lethal solver is able to play a sure line. That tree describes a different decision.
    solved = object()
    tree = SimpleNamespace(last_root=SimpleNamespace(children={"unused": 1}))
    coach = SimpleNamespace(tree=tree, act=lambda p, legal: solved)
    wrapper = CoachReview(coach)
    pos = SimpleNamespace(state=SimpleNamespace(phase=Phase.MAIN, turn=9))
    assert wrapper.act(pos, [EndTurn(), object(), solved]) is solved
    assert wrapper.reviewed == 0


def test_budget_is_only_spent_at_turn_start_and_restored_on_error():
    calls = []

    class Measured(PlayerStrategy):
        def search(self, pos):
            return {"iterations": 29}

        def act(self, pos, legal):
            calls.append(self.search(pos)["iterations"])
            if len(calls) == 3:
                raise ValueError("injected")
            return legal[0]

    coach = Measured()
    wrapper = CoachReview(coach, budget_only=True)
    pos = SimpleNamespace(state=SimpleNamespace(phase=Phase.MAIN, turn=9))
    actions = [EndTurn(), object(), object()]
    wrapper.act(pos, actions)
    wrapper.act(pos, actions)
    pos.state.turn += 2
    with pytest.raises(ValueError, match="injected"):
        wrapper.act(pos, actions)
    assert calls == [87, 29, 87]
    assert coach.search(pos) == {"iterations":29}
    assert "search" not in coach.__dict__


@pytest.mark.parametrize("mode", ["review", "budget"])
def test_wrapped_module_has_only_the_selected_coachs_file_permission(mode):
    bare = "py:ladder.interface:PlayerStrategy"
    assert guard._module_file(f"{mode}:{bare}") == guard._module_file(bare)
    assert guard._module_file(f"{mode}:bot:mcts:100+plan") is None
    assert type(runner.make_strategy(f"{mode}:{bare}", seed=4).coach) is PlayerStrategy

def test_worker_guard_denies_other_private_coaches(tmp_path):
    import subprocess
    import textwrap

    # Exercise real open/listdir events in a fresh worker, with a synthetic coachpack located inside its read root.
    fake_repo = tmp_path / "repo"
    pack = fake_repo / "analysis/ladder/coachpack"
    cache = pack / "__pycache__"
    stage = pack / "pending"
    cache.mkdir(parents=True)
    stage.mkdir()
    for path in (pack / "sub_own.py", pack / "sub_other.py", cache / "sub_other.cpython-313.pyc",
                 stage / "sub_pending.py", fake_repo / "public.txt"):
        path.write_text("value = 1", encoding="utf-8")
    worker = textwrap.dedent("""
        import os, sys
        from pathlib import Path
        sys.path.insert(0, sys.argv[1])
        from ladder import guard
        guard.ROOT = Path(sys.argv[2])
        pack = guard.ROOT / "analysis/ladder/coachpack"
        sys.path.insert(0, str(pack))
        guard.install()
        guard.begin(specs=["py:sub_own:Policy"])
        assert (pack / "sub_own.py").read_text() == "value = 1"
        assert (guard.ROOT / "public.txt").read_text() == "value = 1"
        for event in ((pack / "sub_other.py").read_bytes,
                      (pack / "__pycache__/sub_other.cpython-313.pyc").read_bytes,
                      (pack / "pending/sub_pending.py").read_bytes,
                      lambda: os.listdir(pack),
                      lambda: os.listdir(pack / "pending")):
            try:
                event()
            except PermissionError:
                continue
            raise AssertionError("private coachpack read or listing was allowed")
        assert len(guard.end()) == 5
    """)
    subprocess.run([sys.executable, "-c", worker, str(Path(guard.__file__).parents[1]), str(fake_repo)], check=True)
