from itertools import combinations

from helpers import give, set_pp, start
from svsim.cards import rune
from svsim.core.actions import Fuse
from svsim.core.engine import apply, legal_actions
from svsim.search.combo import listed


def test_a_full_hand_can_fuse_any_nonempty_subset_and_resolve_the_trigger_once():
    state = start()
    player = state.players[0]
    player.hand.clear()
    set_pp(state, 0, 4)
    sephie = give(state, 0, rune.SEPHIE)
    materials = [give(state, 0, card) for card in (
        rune.KEY_SPIRIT, rune.OBSESSED_TEST_SUBJECT, rune.ENAMORED_RESEARCHER,
        rune.NOBLE_PHILOSOPHER, rune.HUMANE_LOVE, rune.OBSIDIAN_RAVEN,
        rune.MISCALCULATED_EXPERIMENT, rune.PHYLENE)]
    ids = tuple(c.uid for c in materials)
    actions = legal_actions(state)
    expected = {group for size in range(1, 9) for group in combinations(ids, size)}
    assert {a.cards for a in actions if isinstance(a, Fuse) and a.uid == sephie.uid} == expected
    assert listed(state, Fuse(sephie.uid, ()), actions) is None
    apply(state, Fuse(sephie.uid, ids))
    assert player.hand == [sephie]
    assert sephie.counters["fused"] == [c.defn.card_id for c in materials]
    assert player.pp == 2 and len(player.followers) == 1
