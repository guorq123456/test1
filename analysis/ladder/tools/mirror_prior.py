"""Offline league experiment: keep the selected coach, add a same-craft deck hypothesis.

Candidate spec: py:tools.mirror_prior:MirrorPriorCoach. On a same-craft match give
the owner's list and the coach's existing distribution equal prior mass. The base
updates those priors against publicly revealed original cards without replacement.
"""
from importlib import import_module

from ladder.strategy import BotStrategy
from svsim.cards.pool import card
from svsim.ui import league_coach


class MirrorPriorCoach:
    def __init__(self, seed=0):
        self.seed = seed
        self.coach = None
        self.own_craft = None

    def _select(self, pos):
        from ladder.base import craft_of
        self.own_craft = craft_of(card(cid) for cid in pos.my_list)
        row = league_coach.best_reference(self.own_craft, pos.my_list)
        if row is None:
            self.coach = BotStrategy(seed=self.seed)
        else:
            _, module, name = row["strategy"].split(":")
            policy = getattr(import_module("coachpack." + module), name)
            self.coach = policy(seed=self.seed)
        self.original_guess = self.coach.guess
        self.coach.guess = self.guess

    def guess(self, pos):
        if self.coach is None:
            self._select(pos)
        prior = self.original_guess(pos)  # host: a note on the coaches' internals removed
        if pos.opp_craft != self.own_craft:
            return prior
        if len(prior) == 1 and tuple(prior[0][0]) == pos.my_list:
            return prior
        return [*prior, (pos.my_list, sum(weight for _, weight in prior))]

    def act(self, pos, actions):
        if self.coach is None:
            self._select(pos)
        return self.coach.act(pos, actions)
