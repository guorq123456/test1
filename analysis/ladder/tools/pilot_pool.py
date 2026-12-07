"""The host's reference pilots against the frozen pool, on the ladder's own yardstick (the learning plan's step 0,
「按天梯条件打冻结池」; Salem 2026-12-07 「电脑直接全核跑」, 「线先不选」: the pilots are no player's and never enter the
pool; LD-117).

    python analysis/ladder/tools/pilot_pool.py prefill SRC DST
    python analysis/ladder/tools/pilot_pool.py run ARMS.json --out DIR [--host C:\\claude\\ladder-host]
        [--arena C:\\claude\\ladder-arena | none] [--workers 15 --mask 0x3FC3FC | --workers 23]
        [--games 1200 --tail 600 --repeats 5] [--allow-stale] [--expect-hash HASH] [--opponents RULE | file:PATH]

ARMS.json: {"arms": [{"label": "eggsword-prior", "deck": CODE, "strategy": "bot:<spec>", "seeds": [LO, HI],
"ref": "eggsword-default" | null}, ...]}. Each arm, a list with one of the host's strategies, plays the frozen pool as
an outside candidate of ladder.evaluator.Evaluation (locked, unchanged): `repeats` repeats of `games` decided games,
the last `tail` counted, the pool's own matching, through ladder.runner with the tripwire and the audit hook, every
member on its own strategy (the players' code from HOST/subs/code, as tools/special_eval.py), arm by arm under the
arena's lock as the host. The report gives each arm's relative CR and, for an arm that names its reference (the same
list with the default strategy), the difference (Welch over the repeats, as special_eval) and the per-decision CPU of
the arm's side over the reference's: only where every game runs on one core type (A44: on Windows --mask 0x3FC3FC
and at most 15 workers; without a mask the ratio is left out). An arm already finished in DIR is read back from its
games (the evaluator refuses a DIR that holds another evaluation); DIR/conditions.json keeps the core setting.

Not ladder/outside.py: it refuses players' strategies (S17). So the games go through the tripwire, and a pilot's prior
(svsim.learn.setpolicy.SetPolicy, `puct=`) must not grow its card table during a game: the tripwire voids that game
(LD-59), and only the games where a card it never trained on shows up, so the voids are not a random loss. `prefill`
writes a copy of a prior whose table already holds the row of every card in svsim's pool (the rows priors() would add
in play: tokens.static of the card; the same moves and about the same CPU per decision, LD-117); `run` refuses a prior
without them. The value nets' rows are not compared by the tripwire (LD-42). Model paths are relative to the
repository and inside it (the audit hook lets a game read the repository and Python only); `run` records each file's
sha256 and refuses a model trained on other rules (svsim.learn.provenance) unless --allow-stale, and the result then
names the stale files.

The frozen pool: DIR/frozen-full.json, ladder.evaluator.freeze of HOST/pool (the evaluator's own rule; it and
ladder.pool.Pool only read the pool), taken once and kept (--expect-hash checks its hash), and DIR/frozen.json, the
opponents the evaluator gets: --opponents keeps the whole pool (all) or cuts it on the frozen CR against the baseline
members (RULES; Salem 2026-12-07 「把baseline之下的都排除掉，用baseline和baseline之上的做冻结池」, LD-119) or to a list of
member ids (file:PATH); the same hash formula as freeze over the kept members, and the cut recorded. The relative CR
is then against the kept members' mean, not the whole pool's. Both files only in DIR: DIR is outside HOST or under HOST/pilot-pool, never where the
period tools keep theirs (tools/open_period.py freezes HOST/frozen/P<period>.json when it opens a period, from the pool
as it is then, and keeps one that is there);
the simulator here must be the environment of the pool's period (tools/environments.py). Seeds: each arm's own range,
at least SPAN wide and not overlapping another arm's, registered in SEEDS.md before the run.
Output: DIR/<label>/ (the evaluator's files; the games hold the members' play: host only), DIR/result.json (host and
Salem), DIR/summary.md (the arms only, no member: what the learning-plan line gets; none of these games goes into
training). The summary also gives the cut in counts (how many baseline members it keeps: the bot lists on the default
strategy, the field the November-recipe pilots trained on), the CRs past which a repeat stops for want of an opponent,
and each arm's games and win rate against the baseline members and against the players' members, two groups only. A
cut that keeps one to MIN_PLAYERS - 1 players' members is refused (the summary would be their own result); a list's
name and fingerprint stay in the host's files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LADDER = HERE.parent
ROOT = LADDER.parents[1]
sys.path[:0] = [str(LADDER), str(ROOT), str(HERE)]

SPAN = 7000                              # as special_eval: 6000 decided games and room for draws and voids
DEFAULT = "bot:mcts:100+plan"
LABEL = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")


class PilotPoolError(Exception):
    pass


# --- the prior's card table -----------------------------------------------------------------------------------

def missing_rows(pol) -> list[int]:
    """The cards of svsim's pool the prior has no row for."""
    import svsim.cards.library  # noqa: F401  (every card's script, as a game has them)
    from svsim.cards.pool import POOL
    have = {int(c) for c in pol.card_ids}
    return sorted(c for c in POOL if c not in have)


def prefill(src, dst) -> dict:
    """A copy of the prior at `src` with a row for every card of the pool, written to `dst`; its provenance is the
    source's, and its info records the source's sha256 and how many rows were added."""
    import numpy as np
    from svsim.cards.pool import POOL
    from svsim.learn import tokens as T
    from svsim.learn.setpolicy import SetPolicy
    if Path(dst).suffix != ".npz":
        raise PilotPoolError(f"{dst}：目标文件名要以 .npz 结尾（numpy 会自己补，路径就对不上了）")
    pol = SetPolicy.load(src)
    if not isinstance(pol.info.get("provenance"), dict):
        raise PilotPoolError(f"{src} 没有规则版本记录：补出来的文件会被盖上现在的版本，不做")
    add = missing_rows(pol)
    if add:
        pol.card_ids = np.concatenate([pol.card_ids, np.asarray(add, np.int64)])
        pol.static = np.concatenate([pol.static, np.asarray([T.static(POOL[c]) for c in add], dtype=np.float64)])
    pol.info = {**pol.info, "prefilled": {"from": Path(src).name, "from_sha256": sha256(src), "rows": len(add)}}
    pol.save(dst)
    return {"src": str(src), "dst": str(dst), "rows_added": len(add), "rows": len(pol.card_ids)}


# --- arms ---------------------------------------------------------------------------------------------------

def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


FILE_OPTIONS = ("vnet=", "phased=", "mimic=", "infer=")     # other options that name a file: not checked here


def bot_options(strategy: str) -> list[str]:
    """The options of a `bot:` strategy, as svsim.tools.arena.make_agent reads them: the redraw (mull=) taken out
    wherever it stands, then the named version at the head spelled out (a leading mull= would otherwise hide one)."""
    from svsim.tools.arena import VERSIONS
    if not strategy.startswith("bot:"):
        raise PilotPoolError(f"这个工具只跑 bot: 打法：{strategy!r}")
    parts = [p for p in strategy[len("bot:"):].split("+") if not p.startswith("mull=")]
    for _ in range(5):                                # make_agent spells out twice; more can only find more
        if not parts or parts[0] not in VERSIONS:
            break
        parts = [p for p in VERSIONS[parts[0]].split("+") if not p.startswith("mull=")] + parts[1:]
    return parts[1:]


def model_paths(strategy: str) -> list[tuple[str, str]]:
    """(option, path) of every model file a host `bot:` strategy loads by name: setnet=PATH, puct=PATH:K:M. A
    strategy naming any other model file (FILE_OPTIONS) is refused: its file would go unchecked and unrecorded."""
    out = []
    for o in bot_options(strategy):
        if o.startswith(FILE_OPTIONS):
            raise PilotPoolError(f"{o}：这个工具只核对 setnet= 和 puct= 的模型文件")
        if o.startswith("setnet="):
            out.append(("setnet", o[len("setnet="):]))
        elif o.startswith("puct="):
            out.append(("puct", o[len("puct="):].rsplit(":", 2)[0]))
    return out


def check_models(strategy: str, allow_stale: bool = False, root: Path = ROOT) -> list[dict]:
    import numpy as np
    from svsim.learn import provenance
    recs = []
    for opt, rel in model_paths(strategy):
        if Path(rel).is_absolute() or ":" in rel or "\\" in rel:
            raise PilotPoolError(f"{rel}：模型路径要写成仓库里的相对路径（正斜杠），对局里守卫只许读仓库")
        p = (root / rel).resolve()
        if not p.is_file():
            raise PilotPoolError(f"没有这个模型文件：{rel}")
        if root.resolve() not in p.parents:
            raise PilotPoolError(f"{rel} 不在仓库里：对局里守卫只许读仓库（LD-52）")
        with np.load(p, allow_pickle=False) as z:
            info = json.loads(str(z["info"])) if "info" in z.files else {}
        st, changed = provenance.status(info)
        if st != "current" and not allow_stale:
            raise PilotPoolError(f"{rel} 和现在的规则不符（{st}，{len(changed)} 个规则文件不同）；要用就加 --allow-stale，结果里会写")
        rec = {"option": opt, "path": rel, "sha256": sha256(p), "rules": st}
        if opt == "puct":
            from svsim.learn.setpolicy import SetPolicy
            gap = missing_rows(SetPolicy.load(p))
            if gap:
                raise PilotPoolError(f"{rel} 的牌表少 {len(gap)} 张牌：对局里会补行，被绊线作废（LD-59）。先跑 "
                                     f"pilot_pool.py prefill {rel} <新文件>")
            rec["prefilled"] = info.get("prefilled")
        recs.append(rec)
    return recs


def load_arms(path, allow_stale: bool = False) -> list[dict]:
    from ladder import base
    from ladder.runner import load_deck
    from ladder.outside import host_only
    body = json.loads(Path(path).read_text(encoding="utf-8"))
    arms = body["arms"]
    labels = [a["label"] for a in arms]
    if len(set(labels)) != len(labels):
        raise PilotPoolError(f"臂的名字重复：{labels}")
    spans = []
    for a in arms:
        if not LABEL.match(a["label"]):
            raise PilotPoolError(f"臂的名字只用小写字母、数字和 -：{a['label']!r}")
        host_only([a["strategy"]])                    # the host's own strategies only: a player's never comes here
        if a.get("ref") is not None and a["ref"] not in labels:
            raise PilotPoolError(f"{a['label']} 的对照 {a['ref']} 不在这些臂里")
        lo, hi = a["seeds"]
        if hi - lo < SPAN:
            raise PilotPoolError(f"{a['label']} 的种子段 {lo}～{hi - 1} 不够 {SPAN} 个")
        for l2, (lo2, hi2) in spans:
            if lo < hi2 and lo2 < hi:
                raise PilotPoolError(f"{a['label']} 和 {l2} 的种子段重叠")
        spans.append((a["label"], (lo, hi)))
        cards = load_deck(a["deck"])
        a["craft"] = base.craft_of(cards)
        a["cards"] = [c.card_id for c in cards]
        a["models"] = check_models(a["strategy"], allow_stale)
    for a in arms:
        r = next((x for x in arms if x["label"] == a.get("ref")), None)
        if r is not None and sorted(r["cards"]) != sorted(a["cards"]):
            raise PilotPoolError(f"{a['label']} 和它的对照 {r['label']} 不是同一副卡表")
    return arms


# --- run ----------------------------------------------------------------------------------------------------

# --- the opponents -------------------------------------------------------------------------------------------

BASELINE = "baseline"                    # the owner of the host's baseline members (phase 1: the default strategy)
RULES = {
    "all": "全池",
    "baseline-mean": "冻结 CR 不低于 baseline 各副的均值，baseline 各副都留",
    "baseline-min": "冻结 CR 不低于最弱那副 baseline",
    "owners-baseline-mean": "成员冻结 CR 的均值不低于 baseline 各副均值的选手的全部成员，加 baseline 各副",
    "craft-baseline:all": "每个职业只留冻结 CR 不低于同职业 baseline 的；没有 baseline 的职业全留",
    "craft-baseline:mean": "每个职业只留冻结 CR 不低于同职业 baseline 的；没有 baseline 的职业按 baseline 各副均值切",
    "craft-baseline:drop": "每个职业只留冻结 CR 不低于同职业 baseline 的；没有 baseline 的职业整个去掉",
}


def read_list(rule: str) -> tuple[Path, list[str]]:
    """file:PATH: the member ids, one a line, '#' starts a comment; UTF-8 with or without a BOM."""
    spec = rule[len("file:"):]
    if not spec:
        raise PilotPoolError("file: 后面要写名单的路径")
    path = Path(spec)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise PilotPoolError(f"{path} 读不了（{type(e).__name__}）：名单要是 UTF-8 文本，一行一个成员") from e
    want = [w for w in (l.split("#")[0].strip() for l in text.splitlines()) if w]
    if not want:
        raise PilotPoolError(f"{path} 里一个成员都没有")
    if len(set(want)) != len(want):
        raise PilotPoolError(f"{path} 里有重复的成员")
    return path, want


def check_rule(rule: str) -> None:
    """Refuse an unknown rule or an unreadable list before anything is frozen or written."""
    if rule.startswith("file:"):
        read_list(rule)
    elif rule not in RULES:
        raise PilotPoolError(f"不认识的对手规则 {rule!r}：可选 {', '.join(RULES)} 或 file:名单")


def select(members: list[dict], owner: dict, rule: str) -> tuple[list[str], str]:
    """The members kept as opponents (their mids, in the frozen pool's order) and the rule in words. Every cut is on
    the frozen CR, the one the evaluator matches on. `rule`: one of RULES, or file:PATH (one mid a line, # comments)."""
    check_rule(rule)
    if rule.startswith("file:"):
        path, want = read_list(rule)
        mids = {m["mid"] for m in members}
        unknown = sorted(set(want) - mids)
        if unknown:                                   # the host's console only, never the summary
            raise PilotPoolError(f"{path} 里有 {len(unknown)} 个不在冻结池里的成员：{', '.join(unknown[:5])}")
        keep = set(want)
        return [m["mid"] for m in members if m["mid"] in keep], f"名单 {path.name}（sha256 {sha256(path)[:16]}）"
    if rule == "all":
        return [m["mid"] for m in members], RULES[rule]
    base = [m for m in members if owner[m["mid"]] == BASELINE]
    if not base:
        raise PilotPoolError("冻结池里没有 baseline 成员，这条规则没法用")
    bmean = sum(m["cr"] for m in base) / len(base)
    bmin = min(m["cr"] for m in base)
    if rule == "baseline-mean":
        ok = lambda m: m["cr"] >= bmean or owner[m["mid"]] == BASELINE      # noqa: E731
    elif rule == "baseline-min":
        ok = lambda m: m["cr"] >= bmin                                       # noqa: E731
    elif rule == "owners-baseline-mean":
        by = {}
        for m in members:
            by.setdefault(owner[m["mid"]], []).append(m["cr"])
        good = {o for o, v in by.items() if sum(v) / len(v) >= bmean} | {BASELINE}
        ok = lambda m: owner[m["mid"]] in good                               # noqa: E731
    else:
        per = {}
        for m in base:
            per.setdefault(m["craft"], []).append(m["cr"])
        cut = {c: min(v) for c, v in per.items()}              # one baseline a class in the pool; the weakest if more
        rest = rule.split(":")[1]
        fallback = {"all": float("-inf"), "mean": bmean, "drop": float("inf")}[rest]
        ok = lambda m: m["cr"] >= cut.get(m["craft"], fallback)              # noqa: E731
    return [m["mid"] for m in members if ok(m)], RULES[rule]


def by_craft(members) -> dict:
    from ladder.pool import CRAFT_ZH
    out = {v: 0 for v in CRAFT_ZH.values()}
    for m in members:
        out[CRAFT_ZH[m["craft"]]] += 1
    return out


MIN_PLAYERS = 5                          # a cut keeps no player member or at least this many (else the summary
                                         # would be one member's result)


def _write(path: Path, body) -> None:
    """Whole or not at all: a later run trusts what it finds."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def frozen_pool(host: Path, out: Path, log=print, expect_hash: str | None = None, opponents: str = "all"):
    """DIR/frozen-full.json: the whole pool frozen (once, kept; checked against `expect_hash`); DIR/frozen.json: the
    opponents the evaluator gets, the members `opponents` keeps (the whole pool for "all"), with the same hash
    formula as ladder.evaluator.freeze over the kept members, and a record of the cut. Nothing is written until the
    cut is known to be good; a later run into DIR must cut the same way to the same members."""
    from ladder.evaluator import freeze, load_frozen
    from ladder.pool import Pool
    import environments as E
    check_rule(opponents)
    full, fz = out / "frozen-full.json", out / "frozen.json"
    if full.exists():
        whole = json.loads(full.read_text(encoding="utf-8"))
        if expect_hash and whole["hash"] != expect_hash:
            raise PilotPoolError(f"{full} 的哈希是 {whole['hash']}，不是预期的 {expect_hash}")
    else:
        if fz.exists():
            raise PilotPoolError(f"{fz} 不是这个版本的工具写的（没有 frozen-full.json）：换个 --out")
        whole = freeze(host / "pool")
        if not whole["members"]:
            raise PilotPoolError(f"{host / 'pool'} 冻出来一个成员都没有：--host 对吗")
        if expect_hash and whole["hash"] != expect_hash:  # the pool changed since it was looked at: stop, write nothing
            raise PilotPoolError(f"池子冻出来的哈希是 {whole['hash']}，不是预期的 {expect_hash}：池子变过，先看清楚")
    pool = Pool(host / "pool")
    owner = {mid: m.owner for mid, m in pool.members.items()}
    missing = [m["mid"] for m in whole["members"] if m["mid"] not in owner]
    if missing:
        raise PilotPoolError(f"冻结池里有 {len(missing)} 个成员在池子的记录里找不到：池子不是冻的那个")
    kept, words = select(whole["members"], owner, opponents)
    keep = set(kept)
    members = [m for m in whole["members"] if m["mid"] in keep]
    players = sum(1 for m in members if owner[m["mid"]] != BASELINE)
    if not members:
        raise PilotPoolError(f"按「{words}」一个对手都不剩")
    if 0 < players < MIN_PLAYERS:
        raise PilotPoolError(f"按「{words}」只留下 {players} 个选手成员：结果就成了个别成员的成绩，要么 0 个要么至少 "
                             f"{MIN_PLAYERS} 个")
    from ladder import rules
    lo, hi = min(m["cr"] for m in members), max(m["cr"] for m in members)
    cut = {"rule": opponents, "words": words, "full_hash": whole["hash"], "full_members": len(whole["members"]),
           "kept": len(members), "baselines": len(members) - players, "by_craft": by_craft(members),
           "mu": sum(m["cr"] for m in members) / len(members),
           "reach": [lo - rules.WINDOW, hi + rules.WINDOW]}     # a repeat whose CR leaves this stops (FAR wait)
    body = {k: v for k, v in whole.items() if k not in ("members", "hash")}
    body["members"] = members
    body["hash"] = hashlib.sha256(json.dumps(members, sort_keys=True).encode()).hexdigest()[:16]
    body["opponents"] = cut
    if fz.exists():
        old = json.loads(fz.read_text(encoding="utf-8"))
        was = old.get("opponents") or {}
        same_rule = (was.get("words") == words if opponents.startswith("file:") else was.get("rule") == opponents)
        if old.get("hash") != body["hash"] or not same_rule:
            raise PilotPoolError(f"{fz} 是另一次评测的对手（{was.get('rule')}）：换个 --out")
    else:
        if not full.exists():
            _write(full, whole)
            log(f"冻结池：{len(whole['members'])} 个成员，第 {whole['period']} 期，哈希 {whole['hash']}")
        _write(fz, body)
        if opponents != "all":
            log(f"对手：按「{words}」留下 {len(members)} 个，哈希 {body['hash']}")
    frozen, body = load_frozen(fz)
    env = E.check(body["period"])                    # the pool's period's simulator, or stop
    if pool.period != body["period"]:
        log(f"注意：池子已经到第 {pool.period} 期，这里用的是冻结时（第 {body['period']} 期）的")
    baselines = {mid for mid, o in owner.items() if o == BASELINE}
    return fz, frozen, body, env, whole, baselines


def opponent_split(games_path: Path, baselines: set) -> dict:
    """An evaluation's decided games split by who the opponent was: the baseline members and the players' members
    (games and the candidate's wins, over every repeat; no member on its own)."""
    out = {"baseline": {"games": 0, "wins": 0}, "players": {"games": 0, "wins": 0}}
    if not games_path.exists():
        return out
    for line in games_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            g = json.loads(line)
        except ValueError:
            continue
        lab = g.get("labels") or {}
        if g.get("winner") not in (0, 1) or lab.get("cand_seat") is None:
            continue
        side = out["baseline" if lab.get("opponent") in baselines else "players"]
        side["games"] += 1
        side["wins"] += g["winner"] == lab["cand_seat"]
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return float("nan"), float("nan")
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return c - h, c + h


def side_cpu(games_path: Path) -> tuple[int, int]:
    """(the candidate side's CPU summed over its decisions, its decisions) over an evaluation's logged games."""
    cpu = steps = 0
    if not games_path.exists():
        return 0, 0
    for line in games_path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            g = json.loads(line)
        except ValueError:
            continue
        seat = (g.get("labels") or {}).get("cand_seat")
        if seat is None:
            continue
        for s, c, *_ in g.get("steps") or []:
            if s == seat:
                cpu += c
                steps += 1
    return cpu, steps


def conditions(out: Path, mask, workers: int) -> dict:
    """How this run's games use the machine, kept in DIR/conditions.json: a later run into DIR must match it, or the
    per-decision CPU of its arms would not compare with the earlier ones'. The ratio is reported only where every
    game runs on one core type (A44): on Windows, with the E-cores' mask (runner.one_core_type), at most one worker
    fewer than the mask's cores; elsewhere (a test machine, one core type) without one."""
    if mask is not None and workers > bin(mask).count("1") - 1:
        raise PilotPoolError(f"掩码 {hex(mask)} 只有 {bin(mask).count('1')} 个核：最多 {bin(mask).count('1') - 1} 个进程（A44）")
    now = {"os": os.name, "mask": None if mask is None else hex(mask),
           "cpu_ratio": os.name != "nt" or mask is not None}
    path = out / "conditions.json"
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old != now:
            raise PilotPoolError(f"{out} 上次是 {old} 跑的，这次是 {now}：算力比接不上，换个 --out")
    else:
        path.write_text(json.dumps(now, ensure_ascii=False), encoding="utf-8")
    return now


def tally(results: dict) -> dict:
    """An evaluation's game results by kind: void (the tripwire, LD-59, or the machine), drawn, and decided by a
    fault (a crash, an illegal move or a timeout: decided games, the side at fault loses)."""
    return {"void": results.get("void", 0), "draw": results.get("draw", 0),
            "fault": sum(results.get(k, 0) for k in ("crash", "illegal", "timeout")),
            "other": sum(v for k, v in results.items()
                         if k not in ("normal", "void", "draw", "crash", "illegal", "timeout"))}


def run(arms_path, out: Path, host: Path, arena: Path | None = None, workers: int = 23, mask=None, games=1200,
        tail=600, repeats=5, allow_stale=False, log=print, expect_hash: str | None = None, opponents: str = "all") -> dict:
    from ladder.evaluator import Candidate, Evaluation
    from ladder.pool import PoolError
    from special_eval import let_others_in, welch
    check_rule(opponents)                             # before anything is written
    hostr, outr = host.resolve(), out.resolve()
    if (outr == hostr or hostr in outr.parents) and hostr / "pilot-pool" not in (outr, *outr.parents):
        raise PilotPoolError(f"{out}：输出要放在 {host / 'pilot-pool'} 下面或主持方目录外面，不和开期、关期用的冻结池"
                             "（HOST/frozen、HOST/special）、池子放一起")
    arms = load_arms(arms_path, allow_stale)
    out.mkdir(parents=True, exist_ok=True)
    cond = conditions(out, mask, workers)
    fz, frozen, body, env, whole, baselines = frozen_pool(host, out, log, expect_hash, opponents)
    mids = {m["mid"] for m in whole["members"]}
    clash = [a["label"] for a in arms if a["label"] in mids]
    if clash:
        raise PilotPoolError(f"臂的名字和池子成员重名：{clash}")
    code = str((host / "subs" / "code").resolve())
    if code not in sys.path:
        sys.path.insert(0, code)
    os.environ["LADDER_EXTRA_PATH"] = os.pathsep.join(x for x in (code, os.environ.get("LADDER_EXTRA_PATH", "")) if x)
    results = {}
    for k, a in enumerate(arms):
        d = out / a["label"]
        try:                                          # the evaluator's own check: the same pool, arm, seeds and sizes
            ev = Evaluation(fz, d, Candidate(a["label"], a["craft"], list(a["cards"]), a["strategy"]),
                            tuple(a["seeds"]), games, tail, repeats)
        except PoolError as e:
            raise PilotPoolError(f"{d} 里是另一次评测（{e}）：先挪走那个目录") from e
        if ev.done():                                 # finished before: read back from its games, not played again
            results[a["label"]] = ev.result()
            continue
        log(f"[{k + 1}/{len(arms)}] {a['label']} 种子 {a['seeds'][0]}～{a['seeds'][1] - 1}")
        lock = None
        if arena is not None:                         # one run at a time (D2), arm by arm, as special_eval
            from ladder.arena import _lock, _unlock
            lock = _lock(arena, "host")
        try:
            results[a["label"]] = ev.run(workers=workers, mask=mask, quiet=True)
        finally:
            if lock is not None:
                _unlock(lock)
                let_others_in(arena)
        r = results[a["label"]]
        log(f"    相对 CR {r['rel_cr']:+.0f}（{r['lo']:+.0f}～{r['hi']:+.0f}）" + ("，有重复够不着对手（界限）" if r["stuck"] else ""))
    rows = []
    for a in arms:
        r = results[a["label"]]
        cpu, steps = side_cpu(out / a["label"] / "games.jsonl")
        row = {"label": a["label"], "craft": a["craft"], "strategy": a["strategy"], "models": a["models"],
               "seeds": a["seeds"], "rel_cr": r["rel_cr"], "lo": r["lo"], "hi": r["hi"], "se": r["se"],
               "repeats": r["repeats"], "results": r["results"], "tally": tally(r["results"]), "stuck": r["stuck"],
               "cpu_per_decision": cpu / steps if steps else None, "decisions": steps, "ref": a.get("ref"),
               "split": opponent_split(out / a["label"] / "games.jsonl", baselines)}
        rows.append(row)
    by = {x["label"]: x for x in rows}
    for row in rows:
        ref = by.get(row["ref"]) if row["ref"] else None
        if ref is None:
            continue
        w = welch(results[row["label"]], results[ref["label"]])
        row.update(diff=w["diff"], diff_lo=w["lo"], diff_hi=w["hi"])
        if cond["cpu_ratio"] and row["cpu_per_decision"] and ref["cpu_per_decision"]:
            row["cpu_ratio"] = row["cpu_per_decision"] / ref["cpu_per_decision"]
    stale = sorted({m["path"] for a in arms for m in a["models"] if m["rules"] != "current"})
    res = {"frozen": str(fz), "frozen_hash": body["hash"], "period": body["period"], "members": len(frozen),
           "opponents": body["opponents"],
           "environment": env["name"], "games": games, "tail": tail, "repeats": repeats, "conditions": cond,
           "allow_stale": allow_stale, "stale_models": stale, "arms": rows}
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "summary.md").write_text(summary(res), encoding="utf-8")
    return res


def opponents_line(cut: dict) -> str:
    """The cut in counts only (no member, no list's name or fingerprint)."""
    reach = f"一臂的 CR 低于 {cut['reach'][0]} 或高于 {cut['reach'][1]} 就够不着对手，那个重复记为界限"
    base = f"其中 baseline {cut['baselines']} 个（bot 卡表配默认打法，照 11 月配方练的驾驶员就是在这些对手上练的）"
    if cut["rule"] == "all":
        return (f"对手：全池 {cut['full_members']} 个，{base}；相对 CR 是相对这 {cut['kept']} 个的冻结 CR 均值"
                f"（{cut['mu']:.0f}）；{reach}。")
    words = "一份成员名单" if cut["rule"].startswith("file:") else cut["words"]
    crafts = "、".join(f"{k} {v}" for k, v in cut["by_craft"].items())
    return (f"对手：全池 {cut['full_members']} 个里按「{words}」留下 {cut['kept']} 个（{crafts}），{base}；"
            f"相对 CR 是相对留下这 {cut['kept']} 个的冻结 CR 均值（{cut['mu']:.0f}），和全池的数不能直接比，臂和臂之间能比；"
            f"{reach}。")


def summary(res: dict) -> str:
    """The arms only (no member, no member's result): what may leave the host."""
    cond = res["conditions"]
    out = [f"# 参考驾驶员打冻结池（第 {res['period']} 期的池子，环境 {res['environment']}）", "",
           f"每臂 {res['repeats']} 个重复 × {res['games']} 局取后 {res['tail']} 局的相对 CR；差 = 这臂减它的对照（Welch 95%）。",
           opponents_line(res["opponents"]),
           ("算力比 = 这臂这一方每步 CPU / 对照每步 CPU"
            + (f"（只用掩码 {cond['mask']} 的核，A44）。" if cond["mask"] else "。")
            + "加先验的臂用补全牌表的先验（和按需补行的同一个先验走法一样、每步 CPU 差不多，LD-117）。")
           if cond["cpu_ratio"] else "全核跑（大小核混着），不报算力比（A44）。"]
    if res["stale_models"]:
        out.append(f"**这些模型和现在的规则不符（--allow-stale）：{'、'.join(res['stale_models'])}。**")
    out += ["", "| 臂 | 相对 CR | 95% | 对照 | 差 | 95% | 算力比 | 作废 / 平 / 出错判负 |", "|---|---|---|---|---|---|---|---|"]
    for r in res["arms"]:
        t = r["tally"]
        diff = (f"{r['diff']:+.0f} | {r['diff_lo']:+.0f}～{r['diff_hi']:+.0f}" if "diff" in r else "— | —")
        ratio = f"{r['cpu_ratio']:.2f}" if r.get("cpu_ratio") else "—"
        out.append(f"| {r['label']} | {r['rel_cr']:+.0f} | {r['lo']:+.0f}～{r['hi']:+.0f} | {r['ref'] or '—'} | {diff} | "
                   f"{ratio} | {t['void']} / {t['draw']} / {t['fault']} |"
                   + (" 有重复够不着对手（界限）" if r["stuck"] else ""))
    out += ["", "按对手分开（每臂全部重复里分出胜负的局；配对跟着这臂当时的 CR 走，不是固定的对手；只分两组，不到个别成员）：", "",
            "| 臂 | 对 baseline 局数（占比） | 胜率 | 95% | 对选手成员局数 | 胜率 | 95% |", "|---|---|---|---|---|---|---|"]
    for r in res["arms"]:
        b, q = r["split"]["baseline"], r["split"]["players"]
        n = b["games"] + q["games"]
        cells = []
        for side in (b, q):
            lo, hi = wilson(side["wins"], side["games"])
            cells.append(("—", "—") if not side["games"] else
                         (f"{side['wins'] / side['games']:.1%}", f"{lo:.1%}～{hi:.1%}"))
        out.append(f"| {r['label']} | {b['games']}（{b['games'] / n:.0%}） | {cells[0][0]} | {cells[0][1]} | "
                   f"{q['games']} | {cells[1][0]} | {cells[1][1]} |" if n else f"| {r['label']} | 0 | — | — | 0 | — | — |")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prefill")
    p.add_argument("src")
    p.add_argument("dst")
    r = sub.add_parser("run")
    r.add_argument("arms")
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--host", type=Path, default=Path(r"C:\claude\ladder-host"))
    r.add_argument("--arena", type=Path, default=Path(r"C:\claude\ladder-arena"), help="whose lock it takes; 'none' "
                   "to take none (a test machine)")
    r.add_argument("--workers", type=int, default=23)
    r.add_argument("--mask", type=lambda x: int(x, 0), default=None)
    r.add_argument("--games", type=int, default=1200)
    r.add_argument("--tail", type=int, default=600)
    r.add_argument("--repeats", type=int, default=5)
    r.add_argument("--allow-stale", action="store_true")
    r.add_argument("--expect-hash", help="the whole frozen pool's hash as looked at beforehand: stop if the pool changed")
    r.add_argument("--opponents", default="all", help="which members of the frozen pool to play: " + ", ".join(RULES)
                   + ", or file:PATH (one member id a line)")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "prefill":
            print(json.dumps(prefill(a.src, a.dst), ensure_ascii=False))
            return 0
        arena = None if str(a.arena).lower() == "none" else a.arena
        res = run(a.arms, a.out, a.host, arena, a.workers, a.mask, a.games, a.tail, a.repeats, a.allow_stale,
                  expect_hash=a.expect_hash, opponents=a.opponents)
    except PilotPoolError as e:
        print(f"停下：{e}")
        return 1
    print(f"完成：{len(res['arms'])} 臂；结果 {a.out / 'result.json'}，可以给出去的 {a.out / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
