"""The host's reference pilots against the frozen pool, on the ladder's own yardstick (the learning plan's step 0,
「按天梯条件打冻结池」; Salem 2026-12-07 「电脑直接全核跑」, 「线先不选」: the pilots are no player's and never enter the
pool; LD-117).

    python analysis/ladder/tools/pilot_pool.py prefill SRC DST
    python analysis/ladder/tools/pilot_pool.py run ARMS.json --out DIR [--host C:\\claude\\ladder-host]
        [--arena C:\\claude\\ladder-arena | none] [--workers 15 --mask 0x3FC3FC | --workers 23]
        [--games 1200 --tail 600 --repeats 5] [--allow-stale] [--expect-hash HASH]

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

The frozen pool: DIR/frozen.json, ladder.evaluator.freeze of HOST/pool (the evaluator's own rule; it and ladder.pool.Pool
only read the pool), taken once and kept, only in DIR: DIR is outside HOST or under HOST/pilot-pool, never where the
period tools keep theirs (tools/open_period.py freezes HOST/frozen/P<period>.json when it opens a period, from the pool
as it is then, and keeps one that is there);
the simulator here must be the environment of the pool's period (tools/environments.py). Seeds: each arm's own range,
at least SPAN wide and not overlapping another arm's, registered in SEEDS.md before the run.
Output: DIR/<label>/ (the evaluator's files; the games hold the members' play: host only), DIR/result.json (host and
Salem), DIR/summary.md (the arms only, no member: what the learning-plan line gets; none of these games goes into
training).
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

def frozen_pool(host: Path, out: Path, log=print, expect_hash: str | None = None):
    from ladder.evaluator import freeze, load_frozen
    from ladder.pool import Pool
    import environments as E
    fz = out / "frozen.json"
    if not fz.exists():
        body = freeze(host / "pool")
        if expect_hash and body["hash"] != expect_hash:   # the pool changed since it was looked at: stop, write nothing
            raise PilotPoolError(f"池子冻出来的哈希是 {body['hash']}，不是预期的 {expect_hash}：池子变过，先看清楚")
        fz.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"冻结池：{len(body['members'])} 个成员，第 {body['period']} 期，哈希 {body['hash']}")
    frozen, body = load_frozen(fz)
    if expect_hash and body["hash"] != expect_hash:
        raise PilotPoolError(f"{fz} 的哈希是 {body['hash']}，不是预期的 {expect_hash}")
    env = E.check(body["period"])                    # the pool's period's simulator, or stop
    if Pool(host / "pool").period != body["period"]:
        log(f"注意：池子已经到第 {Pool(host / 'pool').period} 期，这里用的是冻结时（第 {body['period']} 期）的")
    return fz, frozen, body, env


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
        tail=600, repeats=5, allow_stale=False, log=print, expect_hash: str | None = None) -> dict:
    from ladder.evaluator import Candidate, Evaluation
    from ladder.pool import PoolError
    from special_eval import let_others_in, welch
    hostr, outr = host.resolve(), out.resolve()
    if (outr == hostr or hostr in outr.parents) and hostr / "pilot-pool" not in (outr, *outr.parents):
        raise PilotPoolError(f"{out}：输出要放在 {host / 'pilot-pool'} 下面或主持方目录外面，不和开期、关期用的冻结池"
                             "（HOST/frozen、HOST/special）、池子放一起")
    arms = load_arms(arms_path, allow_stale)
    out.mkdir(parents=True, exist_ok=True)
    cond = conditions(out, mask, workers)
    fz, frozen, body, env = frozen_pool(host, out, log, expect_hash)
    mids = {f.mid for f in frozen}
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
               "cpu_per_decision": cpu / steps if steps else None, "decisions": steps, "ref": a.get("ref")}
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
           "environment": env["name"], "games": games, "tail": tail, "repeats": repeats, "conditions": cond,
           "allow_stale": allow_stale, "stale_models": stale, "arms": rows}
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "summary.md").write_text(summary(res), encoding="utf-8")
    return res


def summary(res: dict) -> str:
    """The arms only (no member, no member's result): what may leave the host."""
    cond = res["conditions"]
    out = [f"# 参考驾驶员打冻结池（第 {res['period']} 期的池子，{res['members']} 个成员，环境 {res['environment']}）", "",
           f"每臂 {res['repeats']} 个重复 × {res['games']} 局取后 {res['tail']} 局的相对 CR；差 = 这臂减它的对照（Welch 95%）。",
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
    r.add_argument("--expect-hash", help="the frozen pool's hash as looked at beforehand: stop if the pool changed")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "prefill":
            print(json.dumps(prefill(a.src, a.dst), ensure_ascii=False))
            return 0
        arena = None if str(a.arena).lower() == "none" else a.arena
        res = run(a.arms, a.out, a.host, arena, a.workers, a.mask, a.games, a.tail, a.repeats, a.allow_stale,
                  expect_hash=a.expect_hash)
    except PilotPoolError as e:
        print(f"停下：{e}")
        return 1
    print(f"完成：{len(res['arms'])} 臂；结果 {a.out / 'result.json'}，可以给出去的 {a.out / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
