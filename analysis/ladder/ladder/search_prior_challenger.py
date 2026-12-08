"""An optional league challenger that learns which actions deserve search visits."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from ladder.interface import PlayerStrategy
from svsim.core.actions import Attack, EndTurn, Engage, Evolve, Fuse, Mulligan, PlayCard, UseBonusPP
from svsim.core.enums import Keyword


def action_features(state, actions):
    mine = state.players[state.active]
    theirs = state.players[1 - state.active]
    turn = min(7, mine.turns_taken)
    cards = {
        c.uid: c
        for zone in (mine.hand, mine.field, theirs.field, mine.leader_area, theirs.leader_area)
        for c in zone
    }
    has_attack = any(isinstance(a, Attack) for a in actions)
    has_play = any(isinstance(a, PlayCard) for a in actions)
    for a in actions:
        kind = type(a).__name__
        keys = [kind, f"{kind}/turn/{turn}"]
        if isinstance(a, Attack):
            attacker = cards[a.attacker]
            if a.target < 0:
                keys.extend(
                    (
                        "face",
                        f"face/hp/{min(5, (theirs.leader_hp + 3) // 4)}",
                        f"face/body/{attacker.atk}/{min(attacker.life, 7)}",
                    )
                )
            else:
                enemy = cards[a.target]
                kill = attacker.atk >= enemy.life or bool(attacker.keywords & Keyword.BANE)
                die = enemy.atk >= attacker.life or bool(enemy.keywords & Keyword.BANE)
                keys.extend(
                    (
                        f"trade/{int(kill)}{int(die)}",
                        f"trade/target/{enemy.defn.card_id}",
                        f"trade/atk/{min(9, enemy.atk)}",
                        f"trade/over/{min(5, max(-5, attacker.atk - enemy.life))}",
                    )
                )
        elif isinstance(a, (PlayCard, Evolve, Engage, Fuse)):
            c = cards[a.uid]
            cid = c.defn.card_id
            keys.extend((f"{kind}/{cid}", f"{kind}/{cid}/turn/{turn}"))
            if isinstance(a, PlayCard):
                keys.extend((f"play/mana/{min(7, c.cost)}", f"play/{cid}/modes/{a.modes}"))
            if isinstance(a, Evolve):
                keys.append(f"evolve/{cid}/{int(a.super_)}")
            if isinstance(a, Fuse):
                keys.append(f"fuse/{len(a.cards)}")
                keys.extend(f"fodder/{cards[uid].defn.card_id}" for uid in a.cards)
            for uid in getattr(a, "targets", ()):
                target = cards.get(uid)
                side = (
                    "ownface"
                    if uid == -1 - state.active
                    else "foeface"
                    if uid < 0
                    else "own"
                    if target and target.owner == state.active
                    else "foe"
                )
                keys.append(f"{kind}/{cid}/to/{side}")
                if target:
                    keys.append(f"to/{cid}/{target.defn.card_id}")
        elif isinstance(a, EndTurn):
            keys.extend((f"end/pp/{min(7, mine.pp)}", f"end/options/{int(has_attack)}{int(has_play)}"))
        elif isinstance(a, UseBonusPP):
            keys.extend(
                (f"bonus/pp/{mine.pp}", f"bonus/curve/{int(any(c.cost == mine.pp + 1 for c in mine.hand))}")
            )
        yield keys


@lru_cache(maxsize=1)
def model():
    return json.loads(Path(__file__).with_name("challenger-policy.json").read_text(encoding="utf-8"))


class SearchPrior:
    def __init__(self, weights):
        self.weights = weights

    def priors(self, state, actions):
        logits = [sum(self.weights.get(k, 0.0) for k in keys) for keys in action_features(state, actions)]
        best = max(logits)
        raw = [math.exp(min(0.0, (v - best) * 0.85)) for v in logits]
        total = sum(raw)
        return [0.93 * v / total + 0.07 / len(raw) for v in raw]


class PolicyChallenger(PlayerStrategy):
    def __init__(self, seed=0):
        super().__init__(seed)
        self.tree.puct = SearchPrior(model()["weights"])
        self.tree.c_puct = 1.7

    def mulligan(self, state):
        fallback = super().mulligan(state)
        decisions = set(fallback.indices)
        for i, c in enumerate(state.players[state.active].hand):
            entry = model()["redraw"].get(str(c.defn.card_id))
            if entry is None:
                continue
            if entry >= 0.70:
                decisions.add(i)
            elif entry <= 0.30:
                decisions.discard(i)
        return Mulligan(tuple(sorted(decisions)))
