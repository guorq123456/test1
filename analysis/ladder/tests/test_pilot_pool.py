"""tools/pilot_pool.py (LD-117): the host's reference pilots against the frozen pool through the ladder's referee.
The November sword pilot's models (trained on older rules: allow_stale in these tests), against decks it never trained
on (analysis/pilot/fields/unseen/T1-SWORD-1.txt), so its prior meets cards it has no row for. Tiny settings; game
seeds 97199900-97199939 (host probe segment 4, SEEDS.md), the pool's own 99001460-99001469 as
tests/test_special_eval.py."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parent / "tools"))
import pilot_pool as P  # noqa: E402
from ladder.pool import Pool  # noqa: E402
from ladder.submit import check_deck  # noqa: E402

ROOT = HERE.parents[2]
MODELS = "analysis/scaling/models"
NET = f"{MODELS}/net-pilot-sword-bot-g2.npz"
PRIOR = f"{MODELS}/prior-pilot-sword-bot-ft-t05.npz"


def _field(rel):
    return {l.split("|")[0]: l.strip().split("|")[1] for l in (ROOT / rel).read_text(encoding="utf-8").splitlines()
            if "|" in l and not l.startswith("#")}


UNSEEN = _field("analysis/pilot/fields/unseen/T1-SWORD-1.txt")
SWORD = UNSEEN["bot/T1-SWORD-1"]
OPPONENTS = [UNSEEN[k] for k in ("bot/T3-FOREST-1", "bot/T3-ABYSS-1", "bot/T3-PORTAL-1", "bot/T3-RUNE-3",
                                 "bot/T3-HAVEN-1", "bot/T3-DRAGON-2", "bot/T2-FOREST-1")]
HAVEN = UNSEEN["bot/T3-HAVEN-1"]


def net_only(n=5):
    return f"bot:mcts:{n}+plan+setnet={NET}+netmid+netany"


def with_prior(prior, n=5):
    return f"{net_only(n)}+puct={prior}:2:1"


@pytest.fixture
def prefilled():
    """A prefilled copy of the November prior inside the repository (the audit hook reads only there), removed after."""
    rel = f"{MODELS}/zz-test-prefilled-{id(object())}.npz"
    P.prefill(ROOT / PRIOR, ROOT / rel)
    try:
        yield rel
    finally:
        (ROOT / rel).unlink(missing_ok=True)


def test_prefill_completes_the_table_and_keeps_the_priors(tmp_path):
    from svsim.learn.setpolicy import SetPolicy
    from svsim.core.engine import apply, legal_actions
    from ladder import deal
    dst = tmp_path / "p.npz"
    with pytest.raises(P.PilotPoolError, match=".npz"):
        P.prefill(ROOT / PRIOR, tmp_path / "p.bin")
    got = P.prefill(ROOT / PRIOR, dst)
    old, new = SetPolicy.load(ROOT / PRIOR), SetPolicy.load(dst)
    assert got["rows_added"] > 0 and P.missing_rows(new) == [] and P.missing_rows(old)
    assert new.info["provenance"] == old.info["provenance"]                     # not stamped with today's rules
    assert new.info["prefilled"]["from_sha256"] == P.sha256(ROOT / PRIOR)
    assert len(new.card_ids) == len(old.card_ids) + got["rows_added"]
    n0, compared = len(old.card_ids), 0
    _, state = deal.start({"seed": 97199900, "decks": [SWORD, OPPONENTS[0]], "first": None})
    for _ in range(80):                                                        # the same priors, position by position
        acts = legal_actions(state)
        if not acts:
            break
        if len(acts) > 1:
            assert np.allclose(old.priors(state, acts), new.priors(state, acts))
            compared += 1
        apply(state, acts[-1])
    assert compared > 5 and len(old.card_ids) > n0                             # positions with cards it never had


def test_models_are_checked(tmp_path, prefilled):
    with pytest.raises(P.PilotPoolError, match="LD-59"):                     # a prior that would grow in play
        P.check_models(with_prior(PRIOR), allow_stale=True)
    with pytest.raises(P.PilotPoolError, match="LD-59"):                     # the same, behind a version and a redraw
        P.check_models("bot:mull=default+pilot-T1-SWORD-1", allow_stale=True)
    with pytest.raises(P.PilotPoolError, match="--allow-stale"):              # trained on other rules
        P.check_models(net_only())
    with pytest.raises(P.PilotPoolError, match="相对路径"):
        P.check_models(f"bot:mcts:5+plan+setnet={ROOT / NET}", allow_stale=True)
    with pytest.raises(P.PilotPoolError, match="不在仓库里"):
        P.check_models("bot:mcts:5+plan+setnet=../scaling/models/net-pilot-sword-bot-g2.npz", allow_stale=True,
                       root=ROOT / "analysis/ladder")
    with pytest.raises(P.PilotPoolError, match="只核对"):                      # a model file it would not record
        P.check_models("bot:mcts:5+plan+vnet=somewhere", allow_stale=True)
    with pytest.raises(P.PilotPoolError, match="bot:"):
        P.check_models("mix:bot:mcts:5+plan:1", allow_stale=True)
    assert [o for o, _ in P.model_paths("bot:mull=default+pilot-T1-SWORD-1")] == ["setnet", "puct"]
    recs = P.check_models(with_prior(prefilled), allow_stale=True)
    assert [r["option"] for r in recs] == ["setnet", "puct"] and recs[1]["prefilled"]["rows"] > 0
    assert recs[0]["sha256"] == P.sha256(ROOT / NET) and recs[0]["rules"] == "stale"
    assert P.check_models("bot:mcts:100+plan") == []


def _arms(tmp_path, arms, name="arms.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"arms": arms}), encoding="utf-8")
    return p


def test_arms_are_checked(tmp_path, monkeypatch):
    ok = [{"label": "sword-net", "deck": SWORD, "strategy": net_only(), "seeds": [97199900, 97199910],
           "ref": "sword-default"},
          {"label": "sword-default", "deck": SWORD, "strategy": P.DEFAULT, "seeds": [97199910, 97199920], "ref": None}]
    monkeypatch.setattr(P, "SPAN", 10)
    arms = P.load_arms(_arms(tmp_path, ok), allow_stale=True)
    assert [a["craft"] for a in arms] == [2, 2] and arms[1]["models"] == []
    bad = [
        ([dict(ok[0], seeds=[97199900, 97199905]), ok[1]], "不够"),
        ([ok[0], dict(ok[1], seeds=[97199905, 97199915])], "重叠"),
        ([dict(ok[0], ref="nobody"), ok[1]], "不在这些臂里"),
        ([ok[0], dict(ok[1], deck=HAVEN)], "同一副"),
        ([dict(ok[0], label="Sword_net", ref=None)], "小写"),
        ([ok[0], dict(ok[1], label="sword-net")], "重复"),
    ]
    for arms_, msg in bad:
        with pytest.raises(P.PilotPoolError, match=msg):
            P.load_arms(_arms(tmp_path, arms_), allow_stale=True)
    from ladder.outside import OutsideError
    with pytest.raises(OutsideError):                                          # a player's strategy never comes here
        P.load_arms(_arms(tmp_path, [dict(ok[1], strategy="py:somebody.strategy")]))


def _host(tmp_path):
    host = tmp_path / "host"
    pool = Pool.create(host / "pool", seeds=(99001460, 99001470), rng_seed=1)
    for code in OPPONENTS:                                                     # seven members the prior never saw
        pool.enter(check_deck(code)[0], P.DEFAULT, "baseline")
    for k in range(5):                                                         # period 5: this tree's environment
        pool.advance(force=f"test: period {k + 1}")
    (host / "subs" / "code").mkdir(parents=True)
    return host


def test_against_the_frozen_pool_through_the_referee(tmp_path, monkeypatch, prefilled):
    """The prior arm, the net-only arm and their reference, each 2 repeats of 2 games: no game voided (the prefilled
    prior), the report and the shareable summary (arms only). The control, the same prior not prefilled (let through
    by hand), has games voided by the tripwire against the same pool (LD-59)."""
    host = _host(tmp_path)
    monkeypatch.setattr(P, "SPAN", 10)
    kw = dict(workers=2, games=2, tail=1, repeats=2, log=lambda *_: None)

    control = [{"label": "sword-raw", "deck": SWORD, "strategy": with_prior(PRIOR), "seeds": [97199930, 97199940],
                "ref": None}]
    with pytest.raises(P.PilotPoolError, match="LD-59"):
        P.run(_arms(tmp_path, control, "control.json"), tmp_path / "control", host, allow_stale=True, **kw)
    check = P.check_models
    with monkeypatch.context() as m:
        m.setattr(P, "check_models", lambda s, allow_stale=False, root=P.ROOT: check(s, allow_stale, root)
                  if "puct=" not in s else [])
        raw = P.run(_arms(tmp_path, control, "control.json"), tmp_path / "control", host, allow_stale=True, **kw)
    assert raw["arms"][0]["tally"]["void"] > 0, raw["arms"][0]["results"]

    arms = [{"label": "sword-prior", "deck": SWORD, "strategy": with_prior(prefilled), "seeds": [97199900, 97199910],
             "ref": "sword-default"},
            {"label": "sword-net", "deck": SWORD, "strategy": net_only(), "seeds": [97199910, 97199920],
             "ref": "sword-default"},
            {"label": "sword-default", "deck": SWORD, "strategy": P.DEFAULT, "seeds": [97199920, 97199930],
             "ref": None}]
    out = tmp_path / "out"
    for wrong in (host / "frozen", host / "special" / "P5", host):             # not where the period tools freeze
        with pytest.raises(P.PilotPoolError, match="pilot-pool"):
            P.run(_arms(tmp_path, arms), wrong, host, allow_stale=True, **kw)
    assert not (host / "frozen").exists() and not (host / "special").exists()
    with pytest.raises(P.PilotPoolError, match="--allow-stale"):
        P.run(_arms(tmp_path, arms), out, host, **kw)
    with pytest.raises(P.PilotPoolError, match="最多 1 个进程"):              # A44: one worker fewer than the cores
        P.run(_arms(tmp_path, arms), out, host, allow_stale=True, **dict(kw, mask=0b11))
    with pytest.raises(P.PilotPoolError, match="池子变过"):                  # a pool other than the one looked at
        P.run(_arms(tmp_path, arms), out, host, allow_stale=True, expect_hash="0" * 16, **kw)
    assert not (out / "frozen.json").exists()
    from ladder.evaluator import freeze
    res = P.run(_arms(tmp_path, arms), out, host, arena=tmp_path / "arena", allow_stale=True,
                expect_hash=freeze(host / "pool")["hash"], **kw)
    assert res["period"] == 5 and res["members"] == 7 and res["environment"] == "order-2026-12-07"
    by = {a["label"]: a for a in res["arms"]}
    for a in by.values():
        assert a["tally"]["void"] == 0, a["results"]                           # nothing voided by the tripwire
        assert a["decisions"] > 0 and a["cpu_per_decision"] > 0
    assert "diff" in by["sword-prior"] and "diff" in by["sword-net"] and "diff" not in by["sword-default"]
    assert by["sword-prior"]["cpu_ratio"] > 0                                  # one core type here (not Windows)
    assert res["stale_models"] == sorted({NET, prefilled})
    text = (out / "summary.md").read_text(encoding="utf-8")
    frozen = json.loads((out / "frozen.json").read_text(encoding="utf-8"))
    assert all(m["mid"] not in text for m in frozen["members"])               # no member in what may leave the host
    assert "--allow-stale" in text and prefilled in text

    again = P.run(_arms(tmp_path, arms), out, host, allow_stale=True, **kw)
    assert [a["rel_cr"] for a in again["arms"]] == [a["rel_cr"] for a in res["arms"]]   # read back, not run again
    assert [a["decisions"] for a in again["arms"]] == [a["decisions"] for a in res["arms"]]
    with pytest.raises(P.PilotPoolError, match="另一次评测"):                 # the evaluator's own check: repeats
        P.run(_arms(tmp_path, arms), out, host, allow_stale=True, **dict(kw, repeats=3))
    moved = [dict(a, seeds=[s + 100 for s in a["seeds"]]) for a in arms]
    with pytest.raises(P.PilotPoolError, match="另一次评测"):                 # ... and the arm's seeds
        P.run(_arms(tmp_path, moved), out, host, allow_stale=True, **kw)
    with pytest.raises(P.PilotPoolError, match="接不上"):                    # the core setting is kept
        P.run(_arms(tmp_path, arms), out, host, allow_stale=True, **dict(kw, mask=0b111))
    shutil.rmtree(out)
