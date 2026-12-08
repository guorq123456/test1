"""A searchable value function fitted to historical league games (opt-in challenger)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ladder.interface import PlayerStrategy
from svsim.core.enums import Keyword
from svsim.search.evaluate import DEFAULT, WIN, evaluate


def side_stats(p):
    """Visible resources beyond those encoded by each individual card."""
    followers = p.followers
    return (
        p.leader_hp,
        min(10, p.leader_hp),
        len(p.hand),
        p.max_pp,
        p.ep,
        p.sep,
        int(p.bonus_ready),
        len(followers),
        sum(c.atk for c in followers),
        sum(c.life for c in followers),
        sum(c.life for c in followers if c.keywords & Keyword.WARD),
        sum(max(0, c.defn.cost - c.cost) for c in p.hand),
        min(p.rally, 20),
        min(p.shadows, 20),
    )


def phase_index(state):
    return int(state.turn > 8) + int(state.turn > 14)


@lru_cache(maxsize=1)
def tables():
    raw = json.loads(Path(__file__).with_name("challenger-value.json").read_text(encoding="utf-8"))
    return [
        (row["stats"], *({int(k): v for k, v in row[z].items()} for z in ("hand", "field", "crest")))
        for row in raw["phases"]
    ]


def resource_score(player, params):
    weights, hand, field, crest = params
    return (
        sum(v * w for v, w in zip(side_stats(player), weights))
        + sum(hand.get(c.defn.card_id, 0.0) for c in player.hand)
        + sum(field.get(c.defn.card_id, 0.0) for c in player.field)
        + sum(crest.get(c.defn.card_id, 0.0) for c in player.leader_area)
    )


class Challenger(PlayerStrategy):
    """Public-position search; unseen cards are sampled by the same interface as the incumbent."""

    def __init__(self, seed=0):
        super().__init__(seed)
        self.params = tables()

    def evaluate(self, state, me, me_next):
        base = evaluate(state, me, DEFAULT, player_moves_next=me_next)
        if state.over:
            return base
        params = self.params[phase_index(state)]
        value = resource_score(state.players[me], params) - resource_score(state.players[1 - me], params)
        # Keep tactical leverage for wards, combat keywords and lethal threats that the linear fit cannot encode.
        return 0.40 * base + 6.0 * value
