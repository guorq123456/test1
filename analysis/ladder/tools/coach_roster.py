"""Frozen expert reference selection shared by the offline host and the practice UI."""
from svsim.cards.deckcode import decode_deck
from svsim.ui.league_coach import best_reference


def select_coach(deck_code):
    _, craft, cards = decode_deck(deck_code)
    row = best_reference(craft, cards)
    return row["strategy"] if row else "bot:mcts:100+plan"
