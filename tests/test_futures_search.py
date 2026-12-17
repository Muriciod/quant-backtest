from copy import deepcopy
from dataclasses import replace
from decimal import Decimal

import numpy as np
import pytest

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.futures.contract import experiment, grid, windows
from quant_terminal.discovery.futures.panel import assemble, prepare, synthetic
from quant_terminal.discovery.futures.search import (decision, external, internal, select, utility, failures,
                                                      intervals)
from quant_terminal.discovery.models import fit


@pytest.fixture(scope="module")
def panel():
    return prepare({"source": "perpetual", "scenario": "positive", "seed": 27883}, None)


def test_outer_change_does_not_change_scores_or_precommitted_winner(panel):
    series = []
    t = windows("synthetic", 0)[-1][0]
    for market, marks, payments in synthetic(panel.config):
        bars = list(market.candles)
        for i in range(t, len(bars)):
            bar = bars[i]
            bars[i] = replace(bar, close=bar.high, open=bar.low)
        series.append((replace(market, candles=tuple(bars)), marks, payments))
    altered = assemble(panel.config, series)
    assert not np.array_equal(panel.x[t:], altered.x[t:])
    chosen = []
    for p in (panel, altered):
        rows = [internal(p, 0, r) for r in grid(p.config)]
        chosen.append((digest(rows), select(rows)))
    assert chosen[0] == chosen[1] and chosen[0][1] is not None
    outside = external(panel, 0, chosen[0][1])
    assert digest(outside) != digest(external(altered, 0, chosen[0][1]))
    w = outside["windows"][0]
    assert w["fit"]["last"][-1] == w["curve"][0][0]-3600
    assert len(w["decisions"]) == len(w["forecast"]) == 2*(8*24-6)
    assert w["prediction"]["observations"] == len(w["forecast"])
    assert w["metrics"]["count"] > 0 and w["benchmarks"]["passive"]["base"]["metrics"]["count"] == 2
    assert w["free"]["metrics"]["costs"] == w["free"]["metrics"]["funding"] == 0
    assert len(w["delay"]["decisions"]) == len(w["decisions"])-2
    assert w["funded"]["profile"]["target_pct"] == 8
    assert set(w["inputs"]) >= {"columns", "features", "symbols", "close", "quote", "open"}


@pytest.mark.parametrize("index", [0, 1, 14, 15])
def test_training_matches_declared_scaler_and_causal_cut(panel, index):
    rule = grid(panel.config)[index]
    a, b = windows("synthetic", 1)[-1]
    pred, info = fit(panel, rule, a, b)
    assert pred.shape == (b-a-6, 2) and np.array_equal(pred, pred.round(8))
    np.testing.assert_allclose(info["mean"], panel.x[24:a-6, :, :len(rule["columns"])].mean(axis=(0, 1)))
    assert info["samples"] == (a-30)*2 and info["last"][2] < panel.clock[a-24][0]-3600


def test_selection_is_strict_complete_stable_and_limited_to_interiors():
    rules = grid(experiment({"source":"perpetual"}))
    rows = [dict(fold=1, stage="internal", rule=r, score=0, eligible=True) for r in rules]
    assert select(rows) is None
    rows[1]["score"] = 2
    rows[0]["score"] = rows[4]["score"] = 2
    assert select(rows[::-1]) == rules[0]
    rows[0]["eligible"] = False
    assert select(rows) == rules[4]
    for change in ({"stage": "external"}, {"fold": 2}, {"rule":rules[3]}, {"score": float("nan")},
                   {"rule":rules[0] | {"threshold": 1}}):
        with pytest.raises(ValueError):
            select([rows[0] | change, *rows[1:]])
    with pytest.raises(ValueError):
        select(rows[:-1])


def test_costs_concentration_and_stress_are_separate_checks():
    m = dict(net=-.002, gross=.001, adverse=-.003, reference=-.004, drawdown=.04, turnover=8,
             excess=.002, count=6, days=3, risk=False, concentration=.60)
    assert utility(m) == pytest.approx(-111)
    assert not failures(m, False)
    assert {x[1] for x in failures(m, True)} == {"net"}
    m.update(days=2, count=5, concentration=.6001, risk=True)
    assert {x[1] for x in failures(m, False)} == {"days","count","concentration","risk"}


def test_all_cash_has_no_prediction_no_expectancy_or_candidate(panel):
    rows = [external(panel, i, None) for i in range(3)]
    for r in rows:
        w = r["windows"][0]
        assert w["forecast"] is w["fit"] is w["prediction"] is w["metrics"]["expectancy"] is None
        assert w["veto"] == {"efectivo":372}
        assert w["metrics"]["net"] == 0 and not r["passes"]
        assert w["intervals"]["net"] == [0, 0]
    assert decision(rows)["outcome"] == "cash" and not decision(rows)["candidate"]
    assert decision(rows[:2])["outcome"] == "incomplete"
    with pytest.raises(ValueError):
        decision([rows[0], rows[1], rows[1]])


def test_joint_not_best_window_and_all_failed_gates():
    rows = [dict(stage="external", fold=i, rule={"number":1}, metrics=dict(net=.01, adverse=.005,
            excess=.001, reference=.009, count=6, days=3, risk=False, concentration=.60, gross=.02))
            for i in range(3)]
    assert decision(rows)["candidate"]
    changed = deepcopy(rows)
    changed[1]["metrics"].update(adverse=-.011, excess=0, risk=True, concentration=.9)
    report = decision(changed)
    assert not report["candidate"] and report["outcome"] == "insufficient"
    assert {e[-1] for e in report["failed"]} == {"adverse","risk","concentration","excess"}
    changed[2]["metrics"].update(net=-.03)
    assert decision(changed)["outcome"] == "loss"
    changed[2]["metrics"].update(net=-.02)
    assert decision(changed)["outcome"] == "flat"


def test_block_indices_preserve_calendar_alignment_and_truncate_last_block():
    curve = [[i*3600, float(Decimal(10000)+i), 0] for i in range(24*7+1)]
    ci = intervals(curve, curve, 2)
    assert ci["excess"] == [0, 0] and ci["net"] == pytest.approx([.0024]*2)
    with pytest.raises(ValueError):
        intervals(curve[:10]+curve[11:], curve, 2)
