"""Salem's tests in the official game, 2026-12-06 (docs/rulings.md R-18, C-13): what svsim already does, pinned so
that later changes to the trigger order (R-15, 2026-12-07) can't move it.

- R-18: at the end of your turn, your Crest: Erralde heals your leader (Executor of the Vow then destroys a random
  enemy follower) and the opponent's Crest: Lilanthim summons an evolved Lilanthim. In the game Lilanthim is
  destroyed: the Executor's reaction goes to the back of the queue, behind the opponent's crest, so Lilanthim is
  already on the field when it resolves. In svsim the turn player's turn-end crests queue before the opponent's
  whichever was added first (engine._end_turn); the loop below pins that.
- C-13: super-evolving Roughwater First Mate with 8 cards in hand: the Gilded Blade (黄金短剑, 0) is added first and stays,
  the Gilded Necklace has no room and is destroyed ("这个没问题")."""
from svsim.cards import demo, haven, rune, sword
from svsim.core import effects as E
from svsim.core.actions import EndTurn, Evolve
from svsim.core.engine import apply, legal_actions, resolve_queue

from helpers import give, put, start, unlock_evolution

SEED = 97189500          # nothing here is random (one enemy follower at most); the R-15 tests' seed


def _erralde_vs_lilanthim(opponent_crest_first):
    state = start(first=0, seed=SEED)
    me, opp = state.players
    me.leader_hp = 15
    put(state, 0, haven.EXECUTOR_OF_THE_VOW)     # cost 7: Erralde's "base cost 6 or more" holds; put() summons, no Fanfare
    resolve_queue(state)
    if opponent_crest_first:
        E.add_to_leader_area(state, 1, rune.LILANTHIM_CREST)
        E.add_to_leader_area(state, 0, haven.ERRALDE_CREST)
    else:
        E.add_to_leader_area(state, 0, haven.ERRALDE_CREST)
        E.add_to_leader_area(state, 1, rune.LILANTHIM_CREST)
    hp_me, hp_opp = me.leader_hp, opp.leader_hp
    apply(state, EndTurn())
    return state, hp_me, hp_opp


def test_executor_destroys_the_lilanthim_summoned_at_the_same_turn_end():
    for opponent_crest_first in (False, True):
        state, hp_me, hp_opp = _erralde_vs_lilanthim(opponent_crest_first)
        me, opp = state.players
        assert state.active == 1
        assert not any(c.defn.card_id == rune.LILANTHIM.card_id for c in opp.field), opponent_crest_first
        assert any(d.card_id == rune.LILANTHIM.card_id for d in opp.destroyed), opponent_crest_first
        assert me.leader_hp == hp_me + 1 and opp.leader_hp == hp_opp - 1


def test_roughwater_first_mate_super_evolve_with_eight_cards_keeps_the_dagger():
    state = start(first=0, seed=SEED)
    p = state.players[0]
    p.hand.clear()
    for _ in range(8):
        give(state, 0, demo.FOOTMAN)
    mate = put(state, 0, sword.ROUGHWATER_FIRST_MATE)
    put(state, 1, demo.FOOTMAN)
    resolve_queue(state)
    unlock_evolution(state, 0)
    shadows = p.shadows
    acts = [a for a in legal_actions(state) if isinstance(a, Evolve) and a.uid == mate.uid and a.super_]
    assert acts
    apply(state, acts[0])
    assert len(p.hand) == 9
    added = p.hand[8]
    assert added.defn.card_id == sword.GILDED_BLADE.card_id and added.cost == 0
    assert p.shadows == shadows + 1                     # the necklace: no room, destroyed
