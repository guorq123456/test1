"""A host-side comparison of extra within-turn search against looking through the opponent's reply.

Both wrap the selected coach unchanged between turn openings. A solved lethal is always the coach's.
"""

from __future__ import annotations

import math
import random

from svsim.agents.crossturn_agent import principal_line
from svsim.agents.greedy_agent import GreedyAgent
from svsim.agents.turnpick_agent import match
from svsim.core.actions import EndTurn
from svsim.core.engine import apply, legal_actions
from svsim.core.enums import Phase
from svsim.search.evaluate import evaluate
from svsim.search.mcts import action_key

from . import base
from .interface import PlayerStrategy


def search_tree(coach):
    if hasattr(coach, "tree"):
        return coach.tree
    agent = coach.agent
    while agent is not None:
        tree = getattr(agent, "search", None)
        if hasattr(tree, "last_root"):
            return tree
        agent = getattr(agent, "base", None)
    return None


def continuation(world, line, me, seed, weights):
    state = world.clone()
    mine = GreedyAgent(seed=seed, samples=1, weights=weights)
    other = GreedyAgent(seed=seed + 1, samples=1)
    for key in line:
        if state.over or state.active != me:
            break
        action = match(state, key, legal_actions(state))
        if action is None:
            break
        apply(state, action)
    start = world.turn
    for _ in range(48):
        if state.over or state.turn >= start + 2:
            break
        agent = mine if state.active == me else other
        apply(state, agent.act(state, legal_actions(state)))
    if state.over:
        return 60.0 if state.winner == me else -60.0 if state.winner == 1 - me else 0.0
    value = evaluate(state, me, weights, player_moves_next=state.active == me)
    return max(-40.0, min(40.0, value))


class CoachReview:
    def __init__(self, coach, seed=0, budget_only=False):
        self.coach = coach
        self.tree = search_tree(coach)
        self.budget_only = budget_only
        self.turn = None
        self.rng = random.Random(seed ^ 0x36D1CA75)
        self.reviewed = self.switched = 0

    def guess(self, pos):
        return self.coach.guess(pos)

    def _extra_search(self, pos, actions):
        tree = self.tree
        if isinstance(self.coach, PlayerStrategy):
            # Its per-decision settings are applied inside act(), immediately before the search.
            search = self.coach.search
            old = self.coach.__dict__.get("search")

            def expanded(position):
                settings = dict(search(position) or {})
                settings["iterations"] = 3 * settings.get("iterations", self.coach.defaults["iterations"])
                return settings

            self.coach.search = expanded
            try:
                return self.coach.act(pos, actions)
            finally:
                if old is None:
                    del self.coach.search
                else:
                    self.coach.search = old
        iterations = tree.iterations
        tree.iterations = 3 * iterations
        try:
            return self.coach.act(pos, actions)
        finally:
            tree.iterations = iterations

    def act(self, pos, actions):
        tree = self.tree
        if tree is None or pos.state.phase != Phase.MAIN or self.turn == pos.state.turn:
            return self.coach.act(pos, actions)
        self.turn = pos.state.turn
        if len(actions) < 3:
            return self.coach.act(pos, actions)
        if self.budget_only:
            return self._extra_search(pos, actions)
        previous = tree.last_root
        incumbent = self.coach.act(pos, actions)
        root = tree.last_root
        if root is previous or root is None:
            return incumbent  # a forced or solved move bypassed this turn's MCTS
        original = action_key(pos.state, incumbent)
        if original not in root.children:
            return incumbent
        # Only revisit moves the coach itself searched. Never bypass its veto or lethal layer.
        legal = {action_key(pos.state, a): a for a in actions}
        alternatives = [
            k
            for k, node in sorted(root.children.items(), key=lambda item: -item[1].visits)
            if k != original and k in legal and node.visits >= 2
        ][:2]
        if not alternatives:
            return incumbent
        candidates = [original, *alternatives]
        lines = [[key, *principal_line(root.children[key], max_len=16)] for key in candidates]
        differences = [[] for _ in alternatives]
        guess = self.guess(pos)
        for _ in range(3):
            seed = self.rng.getrandbits(63)
            world, _ = base.sample(pos, guess, random.Random(seed))
            values = [continuation(world, line, pos.me, seed, tree.weights) for line in lines]
            for i, diffs in enumerate(differences):
                diffs.append(values[i + 1] - values[0])
        self.reviewed += 1
        best, required = incumbent, 1.25
        for key, diffs in zip(alternatives, differences):
            mean = sum(diffs) / len(diffs)
            se = math.sqrt(sum((v - mean) ** 2 for v in diffs) / (len(diffs) * (len(diffs) - 1)))
            if mean - se > required:
                best, required = legal[key], mean - se
        self.switched += int(best != incumbent)
        return best
