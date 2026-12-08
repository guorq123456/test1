from helpers import give, put, set_pp, start
from svsim.cards import forest, neutral
from svsim.core.actions import PlayCard
from svsim.core.engine import apply
from svsim.core.state import DESTROYED


def test_mouse_is_already_buffed_when_world_advances(monkeypatch):
    state = start()
    p = state.players[0]
    world = put(state, 0, neutral.WORLD_OF_GAMES)
    world.countdown = 1
    put(state, 0, forest.DIVINE_EVIDENCE)
    mouse = give(state, 0, forest.INQUIRING_MISCHIEF)
    snapshots = []
    advance = neutral.WorldOfGames.on_play

    def inspect(self, ctx):
        snapshots.append((mouse.atk, mouse.life, world.countdown))
        advance(self, ctx)

    monkeypatch.setattr(neutral.WorldOfGames, "on_play", inspect)
    before = len(p.deck_view())
    apply(state, PlayCard(mouse.uid))
    assert snapshots == [(3, 2, 1)]
    assert world.fate == DESTROYED and len(p.deck_view()) == before - 2


def test_testimony_resolves_with_full_field_before_world_opens_a_slot():
    state = start()
    p = state.players[0]
    world = put(state, 0, neutral.WORLD_OF_GAMES)
    world.countdown = 1
    put(state, 0, forest.VIREWIND_FENCER)  # matches Testimony's base cost of 2
    for _ in range(3):
        put(state, 0, forest.FAIRY)
    spell = give(state, 0, forest.UNTAMED_TESTIMONY)
    set_pp(state, 0, 2)
    apply(state, PlayCard(spell.uid))
    assert world.fate == DESTROYED and len(p.field) == 4
    assert all(c.defn != forest.DIVINE_EVIDENCE for c in p.field)
    assert any(c.defn == forest.UNTAMED_TESTIMONY_CREST for c in p.leader_area)


def test_trapper_fanfare_fills_hand_before_world_draws():
    state = start()
    p = state.players[0]
    p.hand.clear()
    world = put(state, 0, neutral.WORLD_OF_GAMES)
    world.countdown = 1
    trapper = give(state, 0, forest.ELVEN_TRAPPER)
    other = [give(state, 0, forest.VIREWIND_FENCER) for _ in range(8)]
    apply(state, PlayCard(trapper.uid, (other[0].uid,)))
    assert world.fate == DESTROYED
    assert sum(c.defn == forest.FAIRY for c in p.hand) == 2 and len(p.hand) == 9
