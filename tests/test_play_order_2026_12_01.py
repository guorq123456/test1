"""Salem's ruling of 2026-12-01 (docs/rulings.md R-15): 「打出好奇的老鼠时，它自己的入场能力和场上大游戏世界的推进谁先？
这个是老鼠先，入场曲全部都是最早结算的」. When a follower is played, its own Fanfare and then its own "when this
follower enters the field" resolve before the leader-area and field cards that react to "you played a card"
(World of Games advancing its count); other cards' "whenever a follower enters" stay after those.
Followers summoned onto the field, a played follower's Fanfare and spells keep their order (the tests at the end),
except an Inquiring Mischief ahead of a World of Games advance (ruling of 2026-12-02, R-16)."""
from svsim.cards import demo, forest, haven, neutral, portal
from svsim.core import effects as E
from svsim.core.actions import PlayCard
from svsim.core.engine import apply, resolve_queue
from svsim.core.enums import Keyword
from svsim.core.state import DESTROYED

from helpers import give, put, set_pp, start

WOG = neutral.WORLD_OF_GAMES                 # 1-cost amulet, Countdown (5)
EVIDENCE = neutral.DIVINE_EVIDENCE           # 1-cost amulet
MISCHIEF = forest.INQUIRING_MISCHIEF         # 1-cost 1/1: enters with 2 other 1-cost allies -> +2/+1
SEED = 97189500                              # nothing here is random; a seed from the host's range for this change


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


def play(state, inst):
    apply(state, PlayCard(inst.uid))


def test_mischief_counts_world_of_games_before_it_advances_and_pops():
    state = fresh()
    p = state.players[0]
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    mischief = give(state, 0, MISCHIEF)
    deck = len(p.deck_view())
    play(state, mischief)
    assert (mischief.atk, mischief.life) == (3, 2)        # saw WoG and Evidence: before the ruling 1/1
    assert w.fate == DESTROYED and state.on_field(w.uid) is None
    assert len(p.hand) == 2 and len(p.deck_view()) == deck - 2   # WoG's Last Words: draw 2


def test_mischief_with_world_of_games_at_two_is_buffed_and_advances_it_once():
    state = fresh()
    w = wog(state, 2)
    put(state, 0, EVIDENCE)
    mischief = give(state, 0, MISCHIEF)
    play(state, mischief)
    assert (mischief.atk, mischief.life) == (3, 2)
    assert state.on_field(w.uid) is w and w.countdown == 1


def test_mischief_with_two_worlds_of_games_counts_both_before_the_first_pops():
    state = fresh()
    p = state.players[0]
    first, second = wog(state, 1), wog(state, 5)
    mischief = give(state, 0, MISCHIEF)
    play(state, mischief)
    assert (mischief.atk, mischief.life) == (3, 2)        # before the ruling the first WoG had gone: 1/1
    assert first.fate == DESTROYED and second.countdown == 4
    assert len(p.hand) == 2


def test_bunnies_evolve_themselves_before_cutthroat_crest_so_the_crest_evolves_the_next_follower():
    """A pair of our own where the order shows: Cutthroat Crest's once-per-turn is only spent on an actual
    evolution (docs/rulings.md C-10f). Bunnies of Desolation evolve themselves when they enter, now before the
    crest reacts, so the crest is still unused for the next follower (before the ruling the crest evolved the
    Bunnies and the Footman stayed unevolved)."""
    state = fresh()
    p = state.players[0]
    E.add_to_leader_area(state, 0, portal.CUTTHROAT_CREST)
    bunnies = give(state, 0, haven.BUNNIES_OF_DESOLATION)
    play(state, bunnies)
    assert bunnies.evolved and p.ep == 2                  # by its own ability, no evolution point
    footman = give(state, 0, demo.FOOTMAN)
    play(state, footman)
    assert footman.evolved


def test_mischief_summoned_by_nosche_comes_before_the_advance_nosche_queued():
    """Nosche advances WoG (an enemy 6-cost is on the field): that reaction was queued when Nosche was played, before
    its Fanfare summoned the Mischief. Until the ruling of 2026-12-02 (R-16, tests/test_rulings_2026_12_02.py) WoG
    was gone when the Mischief entered (1/1); now the Mischief goes ahead of that advance."""
    state = fresh()
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    put(state, 1, forest.NOSCHE)
    play(state, give(state, 0, forest.NOSCHE))
    [mischief] = [c for c in state.players[0].field if c.defn == MISCHIEF]
    assert w.fate == DESTROYED and (mischief.atk, mischief.life) == (3, 2)


# --- unchanged ------------------------------------------------------------------------------

def test_mischief_summoned_by_nosche_is_unchanged():
    """A summoned Mischief's "when this enters" is queued when the Fanfare summons it."""
    state = fresh()
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    play(state, give(state, 0, forest.NOSCHE))            # 6-cost: no other 6-cost card on the field, no advance
    [mischief] = [c for c in state.players[0].field if c.defn == MISCHIEF]
    assert (mischief.atk, mischief.life) == (3, 2) and w.countdown == 1


def test_monster_litterateur_fanfare_still_sees_world_of_games():
    state = fresh()
    w = wog(state, 1)
    litterateur = give(state, 0, neutral.MONSTER_LITTERATEUR)
    play(state, litterateur)
    assert (litterateur.atk, litterateur.life) == (2, 2) and w.fate == DESTROYED


def test_nosches_interrogation_resolves_before_world_of_games_advances():
    state = fresh()
    w = wog(state, 1)
    put(state, 0, EVIDENCE)
    enemy = put(state, 1, demo.LANCER)                    # the only other 3-cost card: WoG checks as the spell is played
    play(state, give(state, 0, forest.NOSCHES_INTERROGATION))
    [mischief] = [c for c in state.players[0].hand if c.defn == MISCHIEF]
    assert enemy.fate == DESTROYED
    assert mischief.has(Keyword.STORM)                    # WoG and Evidence were still there
    assert w.fate == DESTROYED                            # and then WoG advanced
