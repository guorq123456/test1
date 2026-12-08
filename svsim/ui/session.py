"""One game against the AI, driven by a graphical front end (web/index.html).

The front end only draws what `view()` returns and sends back the index of
the action the player picked; all rules stay in the engine. The same session
runs in the browser (Pyodide) and behind the local web server
(tools/web.py). Every method returns plain JSON-friendly data.

A finished game can also be opened for review (`review`): the front end steps
through it (`goto`), the player marks their own moves as mistakes (`mark`, kept
in the record's "mistakes" so learning leaves them out) and writes notes; the
hint and lethal check answer for the position on screen.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from svsim.cards import decks, library
from svsim.core.actions import Attack, EndTurn, Engage, Evolve, Fuse, Mulligan, PlayCard
from svsim.core.engine import apply, legal_actions, new_game, play_form
from svsim.core.enums import CardType, Phase
from svsim.core.state import CardInstance, GameState, leader_of
from svsim.tools import records
from svsim.ui.text import _follower_status, card_name, describe, describe_line, keywords_zh

assert library.__all__

DECKS = {"rhino": ("破魔虫精灵", decks.RHINO_FOREST), "ramp": ("跳费龙", decks.RAMP_DRAGON),
         "pirate": ("海盗皇家", decks.PIRATE_SWORD), "combo": ("连击精灵", decks.COMBO_FOREST),
         "face": ("快攻龙", decks.FACE_DRAGON), "elf-t": ("连击妖（比赛版）", decks.ELF_T),
         "nemesis-t": ("机锋（比赛版）", decks.NEMESIS_T), "ramp-t": ("跳费龙（比赛版）", decks.RAMP_T),
         "pirate-t": ("旗皇（比赛版）", decks.PIRATE_T)}
# Every level uses a deck's learned evaluation where there is one (svsim/learn/weights); normal and
# strong are arena.VERSIONS v2r and v2s (the refitted turn-end model, learn.phased; normal also keeps
# its search tree between the moves of a turn, at v2's time per move: 53.3% over v2 in a fixed 600
# games, 2026-10-07). Both use the per-pairing models in svsim/learn/phased_models where one is installed.
# normal = arena.VERSIONS["v2r"]: 115 iterations with +reuse is v2's time per move (2026-10-07, idle machine, the
# same games: mcts:115+...+reuse 53.1 ms against v2's 53.4 ms per move; docs/architecture.md, 搜索树复用).
# Since C2 (the hand feature set) went into the ramp-t mirror, the elf-t mirror and elf-t vs nemesis-t (2026-10-08,
# gated at the strong level only), normal plays v2r on Version 15's frozen models (arena.VERSIONS["v2r5558960"]):
# the same bot as before and its CR still good, until the hand models pass a gate at 115 iterations.
LEVELS = {"fast": "greedy+plan+learned", "normal": "mcts:115+plan+learned+phased=ref-5558960+reuse+mull=default",
          "strong": "mcts:200+plan+learned+phased",
          # 最强 (Salem, 2026-10-10 01:45Z): strong's bot with the iterations raised to 1043 and nothing else, the
          # split measurement's arm (analysis line 552156e): 56.5% (53.5-59.5) over strong in the original Ramp
          # mirror, about +62 CR, 300 pairs; about 4.4x strong's time per turn before the 2026-10-10 speed-up
          # (Salem's machine: 1661 ms a turn then, 1204 ms after it). The tournament decks' CR: not calibrated yet
          "max": "mcts:1043+plan+learned+phased",
          # the bot before 2026-10-08's improvements (f631e14, also the normal level of the build published
          # before, 5175def): its models (phased_models/orig-f631e14: the Game8 Ramp mirror's only), no mirror
          # alias, the lethal screen it had (200 iterations, no near-lethal deepening), the plain mulligan; on
          # the same seeds it plays both builds move for move, so the player can play the old bot to compare
          "original": "mcts:100+plan+learned+phased=orig-f631e14+noalias+screen=200+mull=default"}
# Matchups where a level plays another bot than its LEVELS spec: (level, the player's deck, the AI's deck) -> spec.
# Strong, by Salem's word in this session (2026-10-23: 「装档」, then 「非镜像也装，那几个nm都装吧」): a value net
# with its in-turn branch (+netmid) and a move prior per deck (+puct), each in the pairing it was trained and gated in
# (analysis/scaling/README.md): the ramp-t and elf-t mirrors, and the non-mirror lines NM1 gen 2 (ramp-t vs elf-t),
# NM2 gen 2 (ramp-t vs nemesis-t) and NM3 gen 3 (elf-t vs nemesis-t; gen 3 passed its gate on 10-24), whose one net
# answers both seats. Every other
# matchup, and every other level, is unchanged. N: each bot's time per decision matched to strong's own (v2s) on the
# same deck in real games in the page's runtime (Pyodide, 10 games a pairing; analysis/scaling/README.md, "N from
# real games"), by the gates' rule: inside 0.97-1.03 N stays, outside N = round(N / ratio) once.
_P = "plan+learned+phased=pkg-kc-ramp-ramp+xprune=3:3:cost"
_M = "analysis/scaling/models"


def _bot(n: int, net: str, prior: str) -> str:
    return f"mcts:{n}+{_P}+setnet={_M}/{net}.npz+netmid+puct={_M}/{prior}.npz:2:1"


MATCHUPS = {("strong", "ramp-t", "ramp-t"): _bot(83, "net-mid-ramp-t", "prior-ramp-ft-t05"),
            ("strong", "elf-t", "elf-t"): _bot(73, "net-mid-elf-t", "prior-elft-ft-t05"),
            ("strong", "elf-t", "ramp-t"): _bot(87, "net-nm1g2-ramp-elf", "prior-nm1g2-ramp-t"),        # NM1 gen 2
            ("strong", "ramp-t", "elf-t"): _bot(92, "net-nm1g2-ramp-elf", "prior-nm1g2-elf-t"),
            ("strong", "nemesis-t", "ramp-t"): _bot(72, "net-nm2g2f-ramp-nem", "prior-nm2g2-ramp-t"),   # NM2 gen 2
            ("strong", "ramp-t", "nemesis-t"): _bot(63, "net-nm2g2f-ramp-nem", "prior-nm2g2-nemesis-t"),
            ("strong", "nemesis-t", "elf-t"): _bot(62, "net-nm3g3f-elf-nem", "prior-nm3g3-elf-t"),      # NM3 gen 3
            ("strong", "elf-t", "nemesis-t"): _bot(57, "net-nm3g3f-elf-nem", "prior-nm3g3-nemesis-t")}
# A deck the levels' models were not made for (the player's own, or the bot's built decks: ui.deckbuilder) plays these
# instead: the hand-set evaluator, no per-deck or per-class models (2026-10-29: trained nets score 22-26% on unseen
# decks against it). normal is the deck search's own bot (deckbuild --agent default); its deck judgments matched
# mcts:400's (validation league 10-28, identical ranks), so the higher levels only search deeper.
GENERIC = {"fast": "greedy+plan", "normal": "mcts:100+plan", "strong": "mcts:400+plan", "max": "mcts:1000+plan",
           "original": "mcts:100+plan"}
# The bot's own decks with a pilot of their own (Salem, 2026-11-08: 「那就帮我都装进去吧」). Each is a value net with its
# in-turn branch that scores every game whatever the other deck (+netany), plus a move prior (+puct), both trained by
# self-play for that one list against the bot's six other frozen decks (analysis/pilot/PRIOR-HAVEN.md, PRIOR-PORTAL.md,
# ROUND2.md; analysis/process/PC-PILOTS.md). Each passed the hero gate against GENERIC's normal bot (mcts:100+plan)
# piloting the same list: 300 pairs on deals of its own, the field analysis/pilot/fields/bot-frozen7.txt opposite at
# mcts:100+plan, equal CPU. When the AI plays one of these lists (the same deck code; ui.deckbuilder.bot_decks),
# normal, strong and max play its pilot instead of GENERIC; fast and original stay generic.
#   key: (net, prior, the gate: its equal-CPU N natively, the pilot's score, the generic bot's score, both in %)
PILOT_MODELS = {
    "T1-SWORD-1": ("net-pilot-sword-bot-g2", "prior-pilot-sword-bot-ft-t05", (39, 76.7, 67.5)),
    "T1-ABYSS-1": ("net-pilot-abyss-bot-g3", "prior-pilot-abyss-bot-ft-t05", (39, 76.5, 58.8)),
    "T3-RUNE-1": ("net-pilot-rune-bot-g5", "prior2-pilot-rune-bot-ft-t05", (28, 55.5, 27.2)),
    "T1-HAVEN-1": ("net-pilot-haven-bot-g3", "prior-pilot-haven-bot-ft-t05", (35, 64.3, 48.8)),
    "T1-PORTAL-1": ("net-pilot-portal-bot-g3", "prior-pilot-portal-bot-ft-t05", (47, 82.3, 69.7)),
}
# N by level in the page's runtime (analysis/pilot/PAGE-INSTALL.md, data/page-time): the pilot's time per searched
# decision matched to GENERIC's at the same level (mcts:100 / 400 / 1000 +plan piloting the same list) in real games
# in Pyodide, by the gates' rule (inside 0.97-1.03 N stays, else N = round(N / ratio), once). In the page the net costs
# more than natively (normal: ratio 1.18-1.31 at the gated N), and the generic bot's time grows slower than its
# iterations (mcts:1000 about 5.5x mcts:100's time), so strong and max are far below 4x and 10x normal's N.
PILOT_N = {"T1-SWORD-1": {"normal": 30, "strong": 129, "max": 350},
           "T1-ABYSS-1": {"normal": 30, "strong": 125, "max": 315},
           "T3-RUNE-1": {"normal": 21, "strong": 112, "max": 305},
           "T1-HAVEN-1": {"normal": 30, "strong": 130, "max": 348},
           "T1-PORTAL-1": {"normal": 36, "strong": 131, "max": 343}}


def pilot_spec(key: str, level: str) -> str | None:
    """The spec of the pilot for the bot's deck `key` at `level` (None: no pilot for that deck or level)."""
    if key not in PILOT_MODELS or level not in PILOT_N.get(key, {}):
        return None
    net, prior, _ = PILOT_MODELS[key]
    return f"mcts:{PILOT_N[key][level]}+plan+setnet={_M}/{net}.npz+netmid+netany+puct={_M}/{prior}.npz:2:1"


# The acceptance at the page's N (analysis/pilot/PAGE-INSTALL.md; native, 100 pairs a deck, deals of its own): the
# pilot's score and the generic bot's of the same level piloting the same list, in %, against the bot's six other
# frozen decks (normal, strong) and against the bot's 12 decks it never saw (unseen, at normal). max: not measured.
PILOT_CHECKS = {"T1-SWORD-1": {"normal": (76.0, 65.0), "strong": (79.0, 68.5), "unseen": (82.5, 75.5)},
                "T1-ABYSS-1": {"normal": (79.0, 57.0), "strong": (82.5, 65.0), "unseen": (74.0, 72.5)},
                "T3-RUNE-1": {"normal": (51.0, 29.0), "strong": (55.5, 36.0), "unseen": (71.0, 43.0)},
                "T1-HAVEN-1": {"normal": (66.0, 48.0), "strong": (63.0, 56.5), "unseen": (68.5, 66.0)},
                "T1-PORTAL-1": {"normal": (80.0, 64.0), "strong": (85.5, 77.0), "unseen": (92.0, 87.5)}}
def pilot_native_spec(key: str) -> str | None:
    """The pilot of the bot's deck `key` as its gate played it natively (its equal-CPU N against mcts:100+plan), for
    tools.herogate --opp-pilots: an opponent that plays its own trained pilot (None: no pilot for `key`)."""
    if key not in PILOT_MODELS:
        return None
    net, prior, (n, _, _) = PILOT_MODELS[key]
    return f"mcts:{n}+plan+setnet={_M}/{net}.npz+netmid+netany+puct={_M}/{prior}.npz:2:1"


PILOTS = {(level, key): spec for key in PILOT_MODELS for level in ("normal", "strong", "max")
          if (spec := pilot_spec(key, level))}
RATINGS = Path(__file__).resolve().parent / "ratings.json"


def level_spec(level: str, you: str | None = None, opponent: str | None = None, ai_cards=None) -> str:
    """The spec `level` plays when the player has `you` and the AI `opponent` (MATCHUPS, else LEVELS; when either deck
    is no DECKS key, a custom deck: the pilot of the AI's deck where it is one of the bot's decks with a pilot
    ("bot/<key>", PILOTS), else GENERIC; a spec that is no level plays as itself)."""
    if level in ("normal", "coach"):
        from svsim.ui import league_coach
        fallback = level_spec("normal-frozen", you, opponent)
        if not league_coach.available():
            return fallback
        if ai_cards is None and opponent in DECKS:
            ai_cards = decks.build(DECKS[opponent][1])
        if ai_cards is None and isinstance(opponent, str) and opponent.startswith("bot/"):
            if opponent == "bot/" + league_coach.PROMOTED_RECEIPT:
                promoted = league_coach.promoted_deck()
                ai_cards = list(promoted[1].elements()) if promoted else None
            else:
                from svsim.ui.deckbuilder import bot_decks, deck_from
                listing = next((d for d in bot_decks()["decks"] if "bot/" + d["key"] == opponent), None)
                ai_cards = deck_from(listing) if listing else None
        if ai_cards is None:
            return fallback
        select = league_coach.select_default if level == "normal" else league_coach.select
        return select(ai_cards, fallback)
    if level == "normal-frozen":
        level = "normal"
    if (you not in DECKS or opponent not in DECKS) and level in GENERIC:
        if isinstance(opponent, str) and opponent.startswith("bot/") and (level, opponent[4:]) in PILOTS:
            return PILOTS[(level, opponent[4:])]
        return GENERIC[level]
    return MATCHUPS.get((level, you, opponent), LEVELS.get(level, level))


def _deck(choice) -> tuple:
    """(key, name, cards) of a deck the page picked: a DECKS key, or a deck {"name", "code"}: one of the bot's own
    decks (the same code; key "bot/<its key>"), else a custom deck (key "custom")."""
    if isinstance(choice, dict):
        from svsim.ui.deckbuilder import bot_decks, deck_from
        key = next((f"bot/{d['key']}" for d in bot_decks()["decks"] if d["code"] == choice.get("code")), "custom")
        return key, (choice.get("name") or "自组卡组").strip()[:40], deck_from(choice)
    return choice, DECKS[choice][0], decks.build(DECKS[choice][1])


CALIBRATED = ("ramp-t", "elf-t", "nemesis-t", "pirate-t")   # the decks the CR calibration measures


def ratings() -> dict:
    """Each level's measured class rating per deck (svsim/ui/ratings.json, kept by the CR calibration: a level
    playing one deck, 100 games against each of the ruler's four decks; each deck counted on its own from the
    anchor, the ruler's strong level at 1300), with the levels' specs and the build's commit filled in."""
    from svsim.build import commit
    data = json.loads(RATINGS.read_text(encoding="utf-8"))
    data["commit"] = data.get("commit") or commit()
    for level, spec in LEVELS.items():
        tier = data["tiers"].setdefault(level, {})
        tier["spec"] = spec
        matchups = {f"{you} vs {opponent}": m for (lv, you, opponent), m in MATCHUPS.items() if lv == level}
        if matchups:
            tier["matchups"] = matchups
        for deck in CALIBRATED:
            tier.setdefault("decks", {}).setdefault(deck, {"cr": None, "ci": None, "games": 0, "measured_vs": None,
                                                          "note": "待标定"})
    return data


def pilots_info() -> dict:
    """For the start screen: each bot deck with a pilot, its levels' specs and its gate (PILOT_MODELS)."""
    out = {}
    for key, (net, prior, (n, x, base)) in PILOT_MODELS.items():
        out[key] = {"net": net, "prior": prior, "levels": {lv: s for (lv, k), s in PILOTS.items() if k == key},
                    "gate": {"n": n, "pilot": x, "generic": base, "vs": GENERIC["normal"],
                             "field": "bot 的另外六副冻结卡组（mcts:100+plan）", "pairs": 300},
                    "checks": {name: {"pilot": a, "generic": b} for name, (a, b) in PILOT_CHECKS.get(key, {}).items()}}
    return out


def rating_of(level: str, deck: str):
    """The CR of `level` playing `deck` (None: not measured, or not a calibrated deck)."""
    return ratings()["tiers"].get(level, {}).get("decks", {}).get(deck, {}).get("cr")


def bot_info(level: str, spec: str, deck: str | None = None) -> dict:
    """What played the AI's side, for the record: the level picked, the version's name in
    arena.VERSIONS (None if the spec isn't one), the spec and the commit of the build."""
    from svsim.build import commit
    from svsim.tools.arena import VERSIONS
    info = ratings()
    return {"level": level if level in LEVELS or level == "coach" else None,
            "version": next((k for k, v in VERSIONS.items()
                             if (v == spec or k == spec) and not k.startswith("level-")), None),
            "spec": spec, "build": commit(), "commit": info["commit"],
            "cr": rating_of(level, deck) if level in LEVELS and deck else None}


def bot_of(record: dict) -> dict:
    """A record's bot_info; records from before it was kept give their spec only."""
    return record.get("bot") or {"level": None, "version": None, "spec": record.get("ai"), "build": None}


def deck_names(record: dict) -> tuple:
    """Both decks' names (records from before "names" was kept: by their cards)."""
    if len(record.get("labels") or []) == 2:      # custom decks keep their names in the record
        return tuple(record["labels"])
    keys = list(record.get("names") or [])
    if len(keys) != 2 or not all(k in DECKS for k in keys):
        lists = {key: sorted(c.card_id for c in decks.build(listing)) for key, (_, listing) in DECKS.items()}
        keys = [next((k for k, ids in lists.items() if ids == sorted(side)), None) for side in record["decks"]]
    return tuple(DECKS[k][0] if k in DECKS else "" for k in keys)


def _kind(defn) -> str:
    return {CardType.FOLLOWER: "follower", CardType.AMULET: "amulet", CardType.SPELL: "spell"}.get(
        defn.type, "other")


def card_view(state: GameState, c: CardInstance, in_hand: bool = False) -> dict:
    out = {"uid": c.uid, "name": card_name(c.defn), "kind": _kind(c.defn), "cost": c.cost,
           "base_cost": c.defn.cost, "keywords": keywords_zh(c.keywords)}
    if c.defn.is_follower:
        out.update(atk=c.atk, life=c.life, max_life=c.max_life,
                   evolved=2 if c.super_evolved else 1 if c.evolved else 0)
        if not in_hand:
            out["status"] = _follower_status(state, c)
    if c.countdown is not None:
        out["countdown"] = c.countdown
    return out


class Session:
    def __init__(self):
        self.state: GameState | None = None
        self.actions: list = []
        self.log: list[str] = []
        self.record: dict | None = None
        self.ai = None
        self.reviewing = False

    # --- game flow ------------------------------------------------------------------

    def start(self, you: str = "rhino", opponent: str = "ramp", level: str = "normal",
              seed: int | None = None, first: str | None = None) -> dict:
        seed = random.randrange(10 ** 9) if seed is None else seed
        (you, my_name, mine), (opponent, their_name, theirs) = _deck(you), _deck(opponent)
        order = None if first in (None, "random") else (0 if first == "you" else 1)
        self.state = new_game(mine, theirs, seed=seed, first=order)
        self.reviewing = False
        from svsim.ui import league_coach
        spec = level_spec(level, you, opponent, ai_cards=theirs)
        self.record = records.new_record(mine, theirs, seed, self.state.first, spec, first_arg=order)
        self.record["names"] = [you, opponent]
        self.record["labels"] = [my_name, their_name]
        self.record["bot"] = bot_info(level, spec, opponent)     # the AI plays `opponent`
        if spec == GENERIC.get(level) and spec != LEVELS.get(level):
            self.record["bot"]["generic"] = True
        if spec == PILOTS.get((level, opponent[4:])):                 # the AI's deck's own pilot
            self.record["bot"]["pilot"] = opponent[4:]
        if spec.startswith("coach:"):
            self.record["bot"]["coach"] = spec.split(":")[1]
        elif level == "coach":
            self.record["bot"]["coach"] = None
        self.ai = league_coach.new_agent(spec, seed, self.state)
        self.decks = (my_name, their_name)
        self.log = [f"对局开始：你用{self.decks[0]}，AI 用{self.decks[1]}；你{'先手' if self.state.first == 0 else '后手'}。"]
        if spec.startswith("coach:"):
            self.log.append("AI 使用联赛打法 " + self.record["bot"]["coach"] + "。")
        elif level == "coach":
            self.log.append("这副牌使用普通档打法。")
        return self.view()

    def resume(self, record: dict) -> dict:
        """Carry on a saved game: replay its actions (the engine is deterministic)."""
        from svsim.core.actions import from_dict
        from svsim.ui.league_coach import new_agent
        self.decks = deck_names(record)
        self.reviewing = False
        self.state = records.start(record)
        self.record = {**record, "actions": [], "winner": None, "notes": list(record.get("notes", []))}
        from svsim.build import commit
        if record.get("bot") and record["bot"].get("build") != commit():   # carried on by another build
            self.record["bot"] = {**record["bot"], "resumed_build": commit()}
        self.ai = new_agent(record["ai"], record["seed"], self.state)
        self.log = ["继续之前没下完的对局。"]
        for data in record["actions"]:
            action = from_dict(data)
            if action not in legal_actions(self.state):
                raise ValueError("这局的记录对不上，没法继续")
            if hasattr(self.ai, "tracker") and self.state.active == 1:
                # Rebuild the coach's RNG and turn-local plans from its original public decisions.
                self.ai.act(self.state, legal_actions(self.state))
            self._apply(action, "你" if self.state.active == 0 else "AI")
        return self.view()

    def summary(self) -> dict:
        """A line for "carry on" buttons: the turn and both leaders' defense."""
        me, ai = self.state.players
        return {"turn": self.state.turn, "you": me.leader_hp, "ai": ai.leader_hp, "over": self.state.over}

    def _apply(self, action, who: str) -> None:
        if self.state.phase == Phase.MAIN:
            text = describe(self.state, action)
            if isinstance(action, EndTurn):
                text = "结束回合"
            self.log.append(f"{who}：{text}")
        records.add(self.record, action)
        turn = self.state.turn
        tracker = getattr(self.ai, "tracker", None)
        if tracker is not None:
            tracker.before(self.state)
        apply(self.state, action)
        if tracker is not None:
            tracker.after(self.state)
        if self.state.over:
            self.record["winner"] = self.state.winner
            self.log.append({0: "你赢了！", 1: "AI 赢了。"}.get(self.state.winner, "平局。"))
        elif self.state.turn != turn and self.state.phase == Phase.MAIN:
            self.log.append(f"—— 第 {self.state.turn} 回合（{'你' if self.state.active == 0 else 'AI'}）——")

    def act(self, index: int) -> dict:
        """Play the action at `index` in the last view's action list."""
        if self.reviewing or self.state.active != 0 or self.state.over or not 0 <= index < len(self.actions):
            return self.view()
        self._apply(self.actions[index], "你")
        return self.view()

    def mulligan(self, indices: list) -> dict:
        if not self.reviewing and self.state.phase == Phase.MULLIGAN and self.state.active == 0:
            hand = self.state.players[0].hand
            self._apply(Mulligan(tuple(sorted({int(i) for i in indices if 0 <= int(i) < len(hand)}))), "你")
        return self.view()

    def ai_step(self) -> dict:
        """One action of the AI (it is the AI's turn or mulligan)."""
        if self.reviewing or self.state.over or self.state.active != 1:
            return self.view()
        action = self.ai.act(self.state, legal_actions(self.state))
        self._apply(action, "AI")
        return self.view()

    # --- help -------------------------------------------------------------------------

    def card_info(self, uid: int) -> dict:
        """What a card on the table is and what the engine is counting for it (see card_info)."""
        return card_info(self.state, uid, viewer=0)

    def hint(self) -> str:
        from svsim.search.mcts import ISMCTS
        if self.state.active != 0 or self.state.phase != Phase.MAIN:
            return "现在不是你的回合。"
        return "AI 会这样走：" + describe(self.state, ISMCTS(iterations=300).choose(self.state))

    def lethal(self) -> str:
        from svsim.search.combo import solve
        from svsim.search.lethal import find_lethal
        if self.state.active != 0 or self.state.phase != Phase.MAIN:
            return "现在不是你的回合。"
        hp = self.state.players[1].leader_hp
        quick = solve(self.state, search_nodes=0)
        lines = []
        if not quick.estimate.pattern.startswith("没有"):
            lines.append("速算：" + quick.estimate.text(hp))
        if quick.sure:
            return "\n".join(lines + ["有必杀：" + " → ".join(describe_line(self.state, quick.line))])
        r = find_lethal(self.state, max_nodes=5000)
        if r.sure:
            lines.append("有必杀：" + " → ".join(describe_line(self.state, r.line)))
        elif r.probability > 0:
            lines.append(f"没有必杀；靠运气的斩杀成功率约 {r.probability:.0%}：{describe(self.state, r.line[0])}")
        else:
            lines.append("这回合杀不了。" + ("" if r.complete else "（没搜完）"))
        return "\n".join(lines)

    def impact(self, samples: int = 4) -> dict:
        """When reviewing, at one of your decisions: the rest of your turn as you
        played it, the AI's way from here and ending the turn now, compared by
        their impact on winning (search.impact). Kept in the record's "impact"
        (by action index), so it is worked out once."""
        from svsim.search import impact
        from svsim.tools.impact import ai_turn
        if not self.reviewing:
            return {"error": "打完的对局在复盘里可以看每一步对胜负的影响。"}
        at, state = self.review_at, self.state
        if state.over or state.active != 0 or state.phase != Phase.MAIN:
            return {"error": "翻到你自己回合里的一步再看。"}
        cached = (self.record.get("impact") or {}).get(str(at))
        if cached:
            return cached
        from svsim.core.actions import from_dict
        end, played = None, 0
        for i in range(at, len(self.positions) - 1):
            action = from_dict(self.record["actions"][i])
            pos = self.positions[i]
            if pos.active != 0 or pos.turn != state.turn:
                break
            if isinstance(action, EndTurn):
                end = pos
                break
            played += isinstance(action, PlayCard)
        if end is None:
            return {"error": "你在这回合赢了（或对局在这回合结束），不用比较。"}
        ai_end, ai_played = ai_turn(state, "mcts:100+plan+learned", self.record["seed"] + at)
        if ai_end.over:
            return {"error": "AI 从这里能直接斩杀，你的打法没有斩杀。"}
        labels = ["你的打法", "AI的打法", "直接结束"]
        out = impact.assess(state, [end, ai_end, state], labels, [played, ai_played, 0], samples=samples,
                            seed=at, opponent="greedy+plan+learned")
        result = {"at": at, "turn": state.turn, "samples": samples, "columns": labels,
                  "rows": [[label] + [impact.cell(i, key) for i in out] for key, label, _ in impact.DIMENSIONS],
                  "reading": impact.reading(out[0], out[1]),
                  "meaning": [[label, text] for _, label, text in impact.DIMENSIONS]}
        self.record.setdefault("impact", {})[str(at)] = result
        return result

    def note(self, text: str) -> dict:
        """A note before the next action (when reviewing: about the action on screen)."""
        text = text.strip()
        if text:
            at = self.review_at if self.reviewing else len(self.record["actions"])
            self.record.setdefault("notes", []).append({"at": at, "text": text})
            if not self.reviewing:
                self.log.append(f"备注：{text}")
        return self.view()

    def ratings(self) -> dict:
        """The levels' class ratings for the start screen (see ratings())."""
        out = ratings()
        out["generic"] = GENERIC
        out["pilots"] = pilots_info()
        from svsim.ui.league_coach import available, promoted_deck
        out["league_coaches"] = available()
        promoted = promoted_deck()
        if promoted:
            row, _ = promoted
            out["normal_coach"] = {"receipt": row["receipt"], "deck": row["deck"]}
        return out

    # --- the player's own decks (ui.deckbuilder) -----------------------------------------

    def pool(self) -> dict:
        from svsim.ui.deckbuilder import pool
        return pool()

    def check_deck(self, code_or_ids, craft: int | None = None) -> dict:
        from svsim.ui.deckbuilder import check
        return check(code_or_ids, craft)

    def bot_decks(self) -> dict:
        """The bot's own decks (ui.deckbuilder.bot_decks), each saying whether it has a pilot of its own (PILOTS)."""
        from svsim.ui.deckbuilder import bot_decks
        out = bot_decks()
        for d in out["decks"]:
            d["pilot"] = d["key"] in PILOT_MODELS
        from svsim.ui.league_coach import promoted_deck
        promoted = promoted_deck()
        if promoted:
            row, _ = promoted
            out["decks"].append({"key": row["receipt"], "name": row["receipt"], "code": row["deck"],
                                 "craft": row["craft"], "problems": [], "pilot": False})
        return out

    def code(self) -> str:
        return records.encode(self.record)

    def record_data(self) -> dict:
        """The game record so far (for saving it outside the session)."""
        return self.record

    # --- reviewing a finished game ------------------------------------------------------

    def review(self, record: dict) -> dict:
        """Open a saved game: the view shows the position before its first move by
        the player, with `review` (that move, whether it is marked) and `moves`
        (every move of the game, to jump to)."""
        from svsim.core.actions import from_dict
        self.decks = deck_names(record)
        self.record = {**record, "mistakes": sorted(set(record.get("mistakes", []))),
                       "notes": list(record.get("notes", []))}
        self.ai, self.reviewing = None, True
        state = records.start(record)
        self.positions, self.moves = [], []
        for i, data in enumerate(record["actions"]):
            action = from_dict(data)
            self.positions.append(state.clone())
            if state.phase == Phase.MAIN:
                text = "结束回合" if isinstance(action, EndTurn) else describe(state, action)
                self.moves.append({"i": i, "turn": state.turn, "who": "you" if state.active == 0 else "ai",
                                   "text": text})
            apply(state, action)
        self.positions.append(state)
        first = next((m["i"] for m in self.moves if m["who"] == "you"), 0)
        return self.goto(first)

    def goto(self, at: int) -> dict:
        """Show the position before action `at` (the number of actions: the end)."""
        self.review_at = max(0, min(int(at), len(self.positions) - 1))
        self.state = self.positions[self.review_at]
        return self.view()

    def mark(self, on: bool = True, at: int | None = None) -> dict:
        """Mark the player's move (the one on screen, or action `at`) as a mistake, or unmark it."""
        at = self.review_at if at is None else int(at)
        move = next((m for m in self.moves if m["i"] == at), None)
        if not self.reviewing or move is None or move["who"] != "you":
            raise ValueError("只能标记你自己的操作")
        marks = set(self.record["mistakes"])
        (marks.add if on else marks.discard)(at)
        self.record["mistakes"] = sorted(marks)
        return self.view()

    def _review_view(self, out: dict) -> None:
        notes = records.notes_at(self.record)
        marks = set(self.record["mistakes"])
        lines, turn = [], None
        for m in self.moves:
            if m["i"] >= self.review_at:
                break
            if m["turn"] != turn:
                turn = m["turn"]
                lines.append(f"—— 第 {turn} 回合 ——")
            lines.append(("你" if m["who"] == "you" else "AI") + "：" + m["text"])
        out["log"] = lines[-60:]
        out["moves"] = [{**m, "mistake": m["i"] in marks, "notes": notes.get(m["i"], [])} for m in self.moves]
        move = next((m for m in out["moves"] if m["i"] == self.review_at), None)
        out["review"] = {"at": self.review_at, "end": len(self.positions) - 1, "move": move,
                         "winner": self.positions[-1].winner}

    # --- what the front end draws ------------------------------------------------------

    def view(self) -> dict:
        s = self.state
        legal = legal_actions(s) if not s.over and s.active == 0 and not self.reviewing else []
        self.actions = legal
        me, ai = s.players[0], s.players[1]
        out = {
            "turn": s.turn, "active": s.active, "over": s.over, "winner": s.winner,
            "phase": "over" if s.over else "mulligan" if s.phase == Phase.MULLIGAN else "main",
            "decks": list(getattr(self, "decks", ("", ""))),
            "you": self._side(me, True), "ai": self._side(ai, False),
            "log": self.log[-60:], "actions": [],
        }
        for i, a in enumerate(legal):
            if isinstance(a, Mulligan):
                continue
            entry = {"i": i, "text": "结束回合" if isinstance(a, EndTurn) else describe(s, a), "source": None,
                     "target": None, "type": type(a).__name__}
            if isinstance(a, PlayCard):
                entry["source"] = a.uid
            elif isinstance(a, Attack):
                entry["source"], entry["target"] = a.attacker, a.target
                entry["target_leader"] = leader_of(a.target) is not None
            elif isinstance(a, (Evolve, Engage, Fuse)):
                entry["source"] = a.uid
            out["actions"].append(entry)
        if s.phase == Phase.MULLIGAN and s.active == 0 and not self.reviewing:
            out["mulligan"] = True
        if s.over:
            out["code"] = self.code()
        if self.reviewing:
            self._review_view(out)
        return out

    def _side(self, p, mine: bool) -> dict:
        s = self.state
        out = {"hp": p.leader_hp, "max_hp": p.leader_max_hp, "pp": p.pp, "max_pp": p.max_pp, "ep": p.ep,
               "sep": p.sep, "deck": len(p.deck), "hand_count": len(p.hand), "grave": p.shadows,
               "combo": p.combo, "bonus": bool(p.bonus_ready), "bonus_active": bool(p.bonus_active),
               "field": [card_view(s, c) for c in p.field],
               "leader_area": [card_view(s, c) for c in p.leader_area]}
        if mine:
            out["hand"] = [card_view(s, c, in_hand=True) for c in p.hand]
        return out


# What a card's script reads, found in its source (the class and the module's functions it names, so a shared
# condition like portal.three_artifacts counts): the card details show these and nothing else.
REFERENCES = {
    "skybound": r"skybound", "spellboost": r"spellboost", "sigils": r"sigil", "value": r'"value"',
    "fused": r"\bfused\b", "traits": r'"traits"|has_trait|add_trait', "combo": r"\.combo\b|\bcombo\(",
    "rally": r"\.rally\b", "evolutions": r"\.evolutions\b", "artifacts": r"artifacts_entered|three_artifacts",
    "shadows": r"\.shadows\b", "destroyed": r"\.destroyed\b", "once": r"once_per_turn",
}
_REFERENCED: dict = {}


def referenced(script) -> set:
    """The counters and conditions a card script reads (REFERENCES), from its source; empty if unreadable."""
    import inspect
    import re
    cls = type(script)
    if cls.__module__ == "svsim.core.script":       # no script of its own (the base class lists every attribute)
        return set()
    if cls not in _REFERENCED:
        try:
            src = inspect.getsource(cls)
            module = inspect.getmodule(cls)
            for name in set(re.findall(r"\b([A-Za-z_]\w*)\b", src)):
                fn = getattr(module, name, None)
                if inspect.isfunction(fn) and fn.__module__ == module.__name__:
                    src += inspect.getsource(fn)
            _REFERENCED[cls] = {key for key, pattern in REFERENCES.items() if re.search(pattern, src)}
        except (OSError, TypeError):
            _REFERENCED[cls] = set()
    return _REFERENCED[cls]


def card_info(state: GameState, uid: int, viewer: int = 0) -> dict:
    """A card on the table as the engine has it, kept to what its own effect is about: its text (the card
    scripts' text, its granted abilities too) and the counts and conditions its scripts read (referenced:
    the Skybound Art gauge, spellboosts, earth sigils, its own count, gained traits, fused cards, combo, rally,
    evolutions this match, differently named Artifacts, cemetery, destroyed followers, a once-a-turn
    trigger), each the engine's own value; a countdown; and, only when it matters, how a card in
    hand would be played (not at all, or Enhanced / Accelerated / Crystallized). Cards `viewer` can't see
    (the other hand, the decks) aren't given."""
    from svsim.core import effects as E
    from svsim.core.script import has_script, prop, scripts_of
    from svsim.cards.pool import POOL
    where, c = None, None
    for i, p in enumerate(state.players):
        for zone, cards in (("hand", p.hand), ("field", p.field), ("leader_area", p.leader_area)):
            for x in cards:
                if x.uid == uid and (zone != "hand" or i == viewer):
                    where, c = zone, x
    if c is None:
        return {"error": "看不到这张卡"}
    owner = state.players[c.owner]
    scripts = scripts_of(c)
    texts = []
    for k, sc in enumerate(scripts):
        doc = " ".join((type(sc).__doc__ or "").split())
        if doc and not doc.startswith("A card's abilities"):
            texts.append(("获得的能力：" if k else "") + doc)
    if not texts and c.defn.text:
        texts.append(c.defn.text)
    if c.silenced:
        texts.insert(0, "能力已被移除。")
    refs = set().union(*(referenced(sc) for sc in scripts))
    mine = c.counters or {}
    rows = []
    if "skybound" in refs or prop(c, "skybound"):
        gauge = E.skybound_gauge(state, c)
        rows.append(["奥义计量（自己的回合数 + 在手时己方进化次数）", f"{gauge} / 10"])
        rows.append(["奥义", "已满足" if gauge >= 10 else "未满足"])
        if "super_skybound" in "".join(type(sc).__name__ for sc in scripts) or gauge >= 10:
            rows.append(["超奥义（计量 ≥ 15）", "已满足" if gauge >= 15 else "未满足"])
    if "spellboost" in refs:
        rows.append(["魔力增幅（这张卡被增幅的次数）", mine.get("spellboost", 0)])
    if "sigils" in refs and "sigils" in mine:
        rows.append(["土之印层数", mine["sigils"]])
    if "value" in refs:
        rows.append(["这张卡自己的计数", mine.get("value", 0)])
    if "fused" in refs and mine.get("fused"):
        rows.append(["已融合进来的卡", "、".join(card_name(POOL[i]) if i in POOL else str(i) for i in mine["fused"])])
    if "traits" in refs and mine.get("traits"):
        rows.append(["获得的种族", "、".join(mine["traits"])])
    if c.countdown is not None:
        rows.append(["吟唱", c.countdown])
    if "combo" in refs:
        rows.append(["连击（本回合己方使用的卡数）", owner.combo])
    if "rally" in refs:
        rows.append(["联合（本局进场的己方随从数）", owner.rally])
    if "evolutions" in refs:
        rows.append(["本局己方进化次数", owner.evolutions])
    if "artifacts" in refs:
        names = {POOL[i].name for i in owner.entered if i in POOL and "Artifact" in POOL[i].traits}
        rows.append(["本局进场的不同名造物", len(names)])
    if "shadows" in refs:
        rows.append(["墓地", owner.shadows])
    if "destroyed" in refs:
        rows.append(["本局被破坏的己方随从", len(owner.destroyed)])
    if "once" in refs and where != "hand":
        rows.append(["本回合已触发过", "是" if state.turn in mine.values() else "否"])
    play = None
    if where == "hand" and c.owner == state.active and state.phase == Phase.MAIN:
        form = play_form(owner, c)
        if form is None:
            play = "现在打不出"
        elif form.alt is not None:
            play = "现在会以" + ("激奏" if form.as_spell else "结晶") + "打出"
        elif form.enhanced:
            play = f"现在会以爆能强化 {form.enhanced} 打出"
    related = [card_name(POOL[i]) for i in c.defn.related if i in POOL]
    return {"uid": uid, "where": where, "owner": "you" if c.owner == viewer else "ai",
            "card": card_view(state, c, where == "hand"), "english": c.defn.name, "text": texts or ["没有特殊能力。"],
            "scripted": has_script(c.defn.card_id), "counters": rows, "play": play, "related": related}
