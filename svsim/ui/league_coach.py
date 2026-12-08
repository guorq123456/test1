"""Select pinned local-league coaches from the AI's own deck. No opponent list enters the selector."""
from collections import Counter
from functools import lru_cache
import hashlib
import importlib
import json
from pathlib import Path
import sys

from svsim.cards.deckcode import decode_deck

ROOT = Path(__file__).resolve().parents[2]
LADDER = ROOT / "analysis/ladder"
PACK = LADDER / "coachpack"
PROMOTED_RECEIPT = "S-REDACTED-1"


@lru_cache(maxsize=1)
def roster():
    rows = json.loads(Path(__file__).with_name("coach-roster.json").read_text(encoding="utf-8"))
    return [(row, Counter(decode_deck(row["deck"])[2])) for row in rows]


def best_reference(craft, cards):
    own = Counter(cards)
    best = None
    best_overlap = 19  # host: comment removed
    for row, reference in roster():
        if row["craft"] == craft:
            overlap = sum((own & reference).values())
            if overlap > best_overlap:
                best, best_overlap = row, overlap
    return best


def available():
    return (PACK / "__init__.py").is_file()


def source(row):
    module = row["strategy"].split(":")[1]
    return PACK / (module + ".py")


def digest(source_file):
    # Stable across Windows and Unix checkouts.
    return hashlib.sha256(source_file.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def verified(row):
    path = source(row)
    return path.is_file() and digest(path) == row["sha256"]


def coach_spec(row):
    return "coach:" + row["receipt"] + ":" + row["sha256"]


def promoted_deck():
    if available():
        for row, counts in roster():
            if row["receipt"] == PROMOTED_RECEIPT and verified(row):
                return row, counts
    return None


def select_default(cards, fallback):
    promoted = promoted_deck()
    if promoted:
        row, counts = promoted
        if Counter(c if isinstance(c, int) else c.card_id for c in cards) == counts:
            return coach_spec(row)
    return fallback


def select(cards, fallback):
    from svsim.cards.pool import card
    cards = [card(c) if isinstance(c, int) else c for c in cards]
    crafts = Counter(int(c.craft) for c in cards if int(c.craft))
    if not crafts or not available():
        return fallback
    row = best_reference(crafts.most_common(1)[0][0], (c.card_id for c in cards))
    return coach_spec(row) if row is not None and verified(row) else fallback


class LeagueCoach:
    def __init__(self, policy, initial_state, base):
        self.policy = policy
        self.base = base
        self.tracker = base.Tracker(initial_state)

    def act(self, state, actions):
        public = self.base.public_position(state, state.active, self.tracker)
        return self.policy.act(public, actions)


def new_agent(spec, seed, initial_state):
    if not spec.startswith("coach:"):
        from svsim.tools.arena import make_agent
        return make_agent(spec, seed)
    _, receipt, sha = spec.split(":")
    row = next((r for r, _ in roster() if r["receipt"] == receipt and r["sha256"] == sha), None)
    if row is None or not verified(row):
        raise ValueError(f"此存档需要已冻结的联赛打法 {receipt}，请先安装匹配的教练包。")
    # Load the same tournament interface as the native runner.
    if str(LADDER) not in sys.path:
        sys.path.insert(0, str(LADDER))
    from ladder import base
    _, module, name = row["strategy"].split(":")
    policy = getattr(importlib.import_module("coachpack." + module), name)(seed=seed)
    return LeagueCoach(policy, initial_state, base)

