"""Diagnósticos ficticios. Las pruebas no consumen las semillas de evaluación."""
import json
import math

import numpy as np
import pytest

from quant_terminal.discovery.multi import calibration as lab
from quant_terminal.discovery.multi.contract import CAL, HASHES, RESULTS, SCENARIOS, experiment, windows


def test_interval_counts_campaigns_not_folds():
    a = dict(seed=1, scenario="iid", candidate=False, cash=3, liquidations=0, oracle=False,
             legacy=False, legacy_cash=3, arms={}, diagnostics=[], favorable=0)
    b = a | dict(seed=2)
    x = lab.aggregate([a,b])["iid"]
    assert x["n"] == x["legacy_n"] == 2 and x["cash"] == 6
    assert x["interval"] == pytest.approx([0, 1-math.sqrt(.025)])
    assert x["upper95"] == pytest.approx(1-math.sqrt(.05))
    for change in (dict(seed=1), dict(scenario="unknown"), dict(cash=4), dict(candidate=True)):
        with pytest.raises(ValueError):
            lab.aggregate([a, b | change])


def test_oracle_uses_only_future_programmed_drift_and_purges_boundaries():
    spec = experiment(dict(source="synthetic", seed=CAL["development"][0], scenario="partial"),"test")
    bounds = windows("demo",0)[-1]
    for j in range(5):
        pred = lab.oracle(spec | dict(seed=spec["seed"]+j),bounds)
        assert (pred[:, j]>0).any() and np.count_nonzero(pred) == np.count_nonzero(pred[:,j])
        assert not pred[-36:].any()
    assert not lab.oracle(spec | dict(scenario="friction"),bounds).any()
    for name in SCENARIOS:
        assert np.isfinite(lab.oracle(spec | dict(scenario=name),bounds)).all()
    with pytest.raises(ValueError):
        lab.oracle(spec | dict(source="asd05"),bounds)


def test_development_reduced_campaign_has_no_unpaired_legacy_counterpart():
    result = lab.run(CAL["development"][0], "rare")
    assert result["legacy"] is None and len(result["diagnostics"]) == 3
    assert all(d["trials"] == 20 for d in result["diagnostics"])
    assert result["cash"] == result["chosen"].count(None)
    stats = lab.aggregate([result])["rare"]
    assert stats["n"] == 1 and stats["legacy_n"] == 0
    assert set(stats["arms"]) == {"generalist","simple","flat1","raw"}


def test_published_evaluation_preserves_all_seeds_and_decisions():
    report = json.loads((RESULTS/"calibration.json").read_bytes())
    assert report["status"] == "completed" and report["verdict"] == "reduced"
    assert report["hashes"] == HASHES
    rows = report["runs"]
    assert [(r["seed"],r["scenario"]) for r in rows] == [
        (seed,s) for seed in CAL["evaluation"] for s in SCENARIOS]
    assert all(len(r["diagnostics"]) == 3 and sum(d["trials"] for d in r["diagnostics"]) == 60 for r in rows)
    for r in rows:
        assert r["cash"] == r["chosen"].count(None)
        assert r["candidate"] == (r["favorable"] == 3 and r["adverse"] > 0 and not r["cash"])
        assert r["oracle"] == all(min(w.values()) > 0 for w in r["oracle_net"])
        assert (r["legacy"] is not None) == (r["scenario"] in SCENARIOS[:9])
    assert lab.aggregate(rows) == report["aggregate"]
