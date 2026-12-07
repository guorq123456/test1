"""Salem's ruling of 2026-12-02 (docs/rulings.md R-16, R-17), confirmed by him in the project 2026-12-07:
「鸟兽陈述，好奇的老鼠结算全部早于大游戏世界，入场曲结算有最高优先级」. It answered the host's two questions of
2026-12-02: whether an Inquiring Mischief summoned by a Fanfare (Nosche) or a spell also counts a World of Games
before that WoG advances (R-16: yes), and whether Crest: Untamed Testimony's start-of-turn Mischief comes before a
WoG counting down to 0 at the same time (R-17: yes). The unchanged cases are at the end."""
from svsim.cards import demo, dragon, forest, neutral, portal
from svsim.core import effects as E
from svsim.core.actions import EndTurn, PlayCard
from svsim.core.engine import apply, resolve_queue
from svsim.core.script import script_for
from svsim.core.state import DESTROYED, FIELD_LIMIT

from helpers import give, put, set_pp, start

WOG = neutral.WORLD_OF_GAMES                 # 1-cost amulet, Countdown (5)
EVIDENCE = neutral.DIVINE_EVIDENCE           # 1-cost amulet
MISCHIEF = forest.INQUIRING_MISCHIEF         # 1-cost 1/1: enters with 2 other 1-cost allies -> +2/+1
CREST = forest.UNTAMED_TESTIMONY_CREST       # Countdown (2): at the start of your turn, summon a Mischief
SEED = 97189540                              # nothing here is random; the host's range for the order tests


def fresh():
    """Turn 1, player 0 to act with 10 PP; both hands empty."""
    state = start(first=0, seed=SEED)
    for p in state.players:
        p.hand.clear()
    set_pp(state, 0, 10)
    resolve_queue(state)
    return state


def wog(state, count, player=0):
    w = put(state, player, WOG)
    w.countdown = count
    return w


def play(state, inst, modes=()):
    apply(state, PlayCard(inst.uid, (), tuple(modes)))


def mischiefs(state, player=0):
    return [c for c in state.players[player].field if c.defn == MISCHIEF]


def to_my_next_turn(state):
    apply(state, EndTurn())
    apply(state, EndTurn())


# --- R-16: a summoned Mischief goes ahead of the advance already queued ------------------------

def test_mischief_summoned_by_nosche_counts_the_world_of_games_nosche_advances():
    """Nosche advances WoG (an enemy 6-cost is on the field). Before the ruling the advance resolved first and the
    Mischief entered after WoG had gone: 1/1."""
    state = fresh()
    p = state.players[0]
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    put(state, 1, forest.NOSCHE)
    deck = len(p.deck_view())
    play(state, give(state, 0, forest.NOSCHE))
    [mischief] = mischiefs(state)
    assert (mischief.atk, mischief.life) == (3, 2)
    assert w.fate == DESTROYED and state.on_field(w.uid) is None    # and then WoG advanced and left
    assert len(p.deck_view()) == deck - 2                           # its Last Words: draw 2


def test_mischief_summoned_by_a_spell_counts_the_world_of_games_the_spell_advances():
    """Bird's-Eye View (3-cost) summons a Mischief; WoG advances because an enemy 3-cost is on the field."""
    state = fresh()
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    put(state, 1, demo.LANCER)
    play(state, give(state, 0, dragon.BIRDS_EYE_VIEW), modes=(0, 2))   # summon a Mischief; 3 Evidence to hand
    [mischief] = mischiefs(state)
    assert (mischief.atk, mischief.life) == (3, 2)
    assert w.fate == DESTROYED


def test_summoned_mischief_goes_ahead_of_the_world_of_games_advance_only(monkeypatch):
    """The Mischief's "when this enters" goes right before the pending WoG advance, not to the front: a leader-area
    reaction to the same play (Crest: Rezeal's), queued before the advance, still resolves first."""
    order = []
    for card, hook in ((neutral.REZEAL_CREST, "on_play"), (WOG, "on_play"), (MISCHIEF, "on_enter")):
        cls = type(script_for(card.card_id))
        monkeypatch.setattr(cls, hook, lambda self, ctx, _f=getattr(cls, hook), _c=card:
                            (order.append(_c), _f(self, ctx))[1])
    state = fresh()
    E.add_to_leader_area(state, 0, neutral.REZEAL_CREST)
    wog(state, 1)
    put(state, 0, EVIDENCE)
    put(state, 1, forest.NOSCHE)
    play(state, give(state, 0, forest.NOSCHE))
    assert order == [neutral.REZEAL_CREST, MISCHIEF, WOG]             # before the ruling: crest, WoG, Mischief
    [mischief] = mischiefs(state)
    assert (mischief.atk, mischief.life) == (3, 2)


def test_nosche_still_summons_its_best_friend_first_and_world_of_games_still_draws():
    """Unchanged by R-16 (passes before the ruling too): Nosche's own Sleuth's Best Friend is summoned before the
    Mischief, and WoG's Last Words still resolve after the advance."""
    state = fresh()
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    put(state, 1, forest.NOSCHE)
    play(state, give(state, 0, forest.NOSCHE))
    names = [c.defn for c in state.players[0].field]
    assert names.index(forest.SLEUTHS_BEST_FRIEND) < names.index(MISCHIEF)
    assert w.fate == DESTROYED and len(state.players[0].hand) == 2


# --- R-17: Crest: Untamed Testimony before a World of Games counting down to 0 ----------------

def test_testimony_crest_mischief_with_one_other_one_cost_card_is_buffed_only_now():
    """WoG is one of the two 1-cost allies the Mischief needs: before the ruling WoG went at 0 first and the crest's
    Mischief, entering after it, was 1/1."""
    state = fresh()
    p = state.players[0]
    crest = E.add_to_leader_area(state, 0, CREST)
    crest.countdown = 2
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    deck = len(p.deck_view())
    to_my_next_turn(state)
    [mischief] = mischiefs(state)
    assert (mischief.atk, mischief.life) == (3, 2)
    assert w.fate == DESTROYED and state.on_field(w.uid) is None
    assert len(p.hand) == 3 and len(p.deck_view()) == deck - 3     # WoG's Last Words 2 + the turn's draw


def test_testimony_crest_summon_fails_on_a_full_field_before_world_of_games_leaves():
    """The crest resolves while WoG still takes a place on the field: a full field means no Mischief, even though
    WoG leaves right after (before the ruling the Mischief took the place WoG left)."""
    state = fresh()
    crest = E.add_to_leader_area(state, 0, CREST)
    crest.countdown = 2
    w = wog(state, 1)
    for _ in range(FIELD_LIMIT - 1):
        put(state, 0, demo.FOOTMAN)
    assert len(state.players[0].field) == FIELD_LIMIT
    to_my_next_turn(state)
    assert mischiefs(state) == []
    assert w.fate == DESTROYED and len(state.players[0].field) == FIELD_LIMIT - 1


def test_last_testimony_crest_tick_and_world_of_games_at_zero_together():
    """The crest's own count also reaches 0 that turn: it still summons (its start-of-turn ability activates on the
    turn the count reaches 0), before WoG leaves."""
    state = fresh()
    crest = E.add_to_leader_area(state, 0, CREST)
    crest.countdown = 1
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    to_my_next_turn(state)
    [mischief] = mischiefs(state)
    assert (mischief.atk, mischief.life) == (3, 2)
    assert crest not in state.players[0].leader_area and w.fate == DESTROYED


def test_an_older_crest_still_resolves_before_the_testimony_crest():
    """The queue keeps its order up to the crest: Crest: Slaus, gained before the Testimony crest, resolves first
    (all allies -2/-2, nothing on the field yet), then the Mischief enters while WoG is still there, 3/2, and lives.
    Before the ruling: 1/1. A version that took the Testimony crest out of the queue first gave a 3/2 that Slaus then
    killed."""
    state = fresh()
    slaus = E.add_to_leader_area(state, 0, portal.SLAUS_CREST)
    slaus.countdown = 3
    E.counters(slaus)["wheel"] = [0, 2]                  # only the -2/-2 option left
    crest = E.add_to_leader_area(state, 0, CREST)
    crest.countdown = 2
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    to_my_next_turn(state)
    [mischief] = mischiefs(state)
    assert (mischief.atk, mischief.life) == (3, 2) and w.fate == DESTROYED


def test_the_leader_area_resolves_whole_before_the_field_counts_down_whether_or_not_the_mischief_fits():
    """A crest gained after the Testimony crest (Slaus, -2/-2) and what it brings about (Ruflet's Last Words: a Fairy to
    hand) also resolve before the field counts down, so before WoG's Last Words draw 2: with 7 cards in hand the Fairy
    is the 8th and kept. The same with one more Footman, when the Mischief has no place. Before the ruling WoG drew
    first and the Fairy was the 10th, burned, both ways."""
    for footmen in (1, 2):
        state = fresh()
        crest = E.add_to_leader_area(state, 0, CREST)
        crest.countdown = 2
        slaus = E.add_to_leader_area(state, 0, portal.SLAUS_CREST)
        slaus.countdown = 3
        E.counters(slaus)["wheel"] = [0, 2]              # only the -2/-2 option left
        wog(state, 1)
        put(state, 0, EVIDENCE)
        put(state, 0, forest.RUFLET)
        for _ in range(footmen):
            put(state, 0, demo.FOOTMAN)
        apply(state, EndTurn())
        for _ in range(7):
            give(state, 0, demo.FOOTMAN)
        apply(state, EndTurn())
        assert any(c.defn == forest.FAIRY for c in state.players[0].hand), footmen
        assert len(mischiefs(state)) == 0                # summoned 3/2 and killed by Slaus, or no place for it


def test_another_amulet_counting_down_to_zero_is_still_there_whichever_came_first():
    """The crest resolves before the field counts down at all, so a City of Babelon (1-cost, count 1) going the same
    turn is counted whether it is older or newer than the WoG (before the ruling: 1/1 both ways); on a full field it
    holds its place both ways."""
    for babelon_first in (True, False):
        for footmen in (0, 3):
            state = fresh()
            crest = E.add_to_leader_area(state, 0, CREST)
            crest.countdown = 2
            if babelon_first:
                b = put(state, 0, neutral.CITY_OF_BABELON)
            w = wog(state, 1)
            if not babelon_first:
                b = put(state, 0, neutral.CITY_OF_BABELON)
            b.countdown = 1
            for _ in range(footmen):
                put(state, 0, demo.FOOTMAN)
            to_my_next_turn(state)
            got = [(m.atk, m.life) for m in mischiefs(state)]
            assert got == ([(3, 2)] if footmen == 0 else []), (babelon_first, footmen, got)
            assert w.fate == DESTROYED and b.fate == DESTROYED


# --- unchanged ------------------------------------------------------------------------------

def test_world_of_games_not_reaching_zero_keeps_the_crest_after_the_countdown():
    """At a count above 1 nothing moves: the countdown first, the crest's summon when the queue resolves (3/2 either
    way, WoG still there)."""
    state = fresh()
    crest = E.add_to_leader_area(state, 0, CREST)
    crest.countdown = 2
    w = wog(state, 3)
    put(state, 0, EVIDENCE)
    to_my_next_turn(state)
    [mischief] = mischiefs(state)
    assert (mischief.atk, mischief.life) == (3, 2) and w.countdown == 2


def test_world_of_games_at_zero_without_a_testimony_crest_leaves_as_before():
    state = fresh()
    p = state.players[0]
    w = wog(state, 1)
    to_my_next_turn(state)
    assert w.fate == DESTROYED and len(p.hand) == 3                 # Last Words 2 + the turn's draw


def test_played_mischief_unchanged_by_this_ruling():
    """R-15 (played: its own "when this enters" before the reactions) already gave 3/2."""
    state = fresh()
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    mischief = give(state, 0, MISCHIEF)
    play(state, mischief)
    assert (mischief.atk, mischief.life) == (3, 2) and w.fate == DESTROYED
