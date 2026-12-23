"""El presupuesto de una cartera nunca se replica por moneda."""
from decimal import Decimal as D

import numpy as np
import pandas as pd
import pytest

from quant_terminal.discovery.config import ASSETS, digest
from quant_terminal.discovery.lab import analytics, engine, mechanisms, plan, data


def job(family="persistence", step=60, **changes):
    return mechanisms.anchor(plan.configure({}), family, "swing", step) | changes


@pytest.mark.parametrize("mode", ("equal", "inverse"))
def test_allocations_have_one_capital_and_reconciled_ledgers(mode):
    proposal = job("recovery")
    proposal["profile"]["allocation"] = mode
    result = engine.Simulator("synthetic").run(proposal)
    for name, rows in (("base","trades"), ("adverse","adverse_trades")):
        x = result[name]
        assert x["initial"] == 10000 and x["portfolio"]["policy"] == mode
        cells = x["portfolio"]["accounts"]
        assert sum(D(v["initial"]) for v in cells.values()) == D("10000")
        assert set(cells) == set(ASSETS)
        assert len({v["initial"] for v in cells.values()}) == (1 if mode=="equal" else len(cells))
        assert x["portfolio"]["worst_joint_risk"] <= .0025
        assert x["count"] == len(result[rows]) > 0
        assert x["exposure"] <= 1
        assert sum(D(v["final"]) for v in cells.values()) == pytest.approx(D(str(x["final"])), abs=D("1e-9"))
        assert x["net"] == pytest.approx(sum(float(r["net"]) for r in result[rows]))
        for asset, cell in cells.items():
            capital = D(cell["initial"])
            for t in result[rows]:
                if t["asset"]==asset:
                    assert D(t["margin"]) <= capital
                    assert D(t["risk"]) <= capital*D(".001")+D("1e-16")
                    capital += D(t["net"])
                    assert D(t["capital"]) == pytest.approx(capital, abs=D("1e-12"))
            assert D(cell["final"]) == pytest.approx(capital, abs=D("1e-12"))


def test_inverse_risk_uses_only_a_prefix():
    from quant_terminal.discovery.lab.portfolio import allocate
    before = data.stamp(2019)
    frames = {a:data.synthetic(a,60)[0] for a in ASSETS}
    first = allocate(frames, "inverse", before)
    for f in frames.values():
        f.loc[f.index >= pd.Timestamp(before, unit="ms", tz="UTC"), "close"] *= 2
    assert first == allocate(frames, "inverse", before)
    assert sum(first.values()) == 10000
    with pytest.raises(ValueError):
        allocate(frames, "inverse", data.stamp(2018))


@pytest.mark.parametrize("name", ["persistence", "residual", "recovery"])
def test_engine_preserves_causal_indicators_for_specialists_and_risk_variants(name):
    base = job(name)
    base["rule"]["assets"] = ["ETH"]
    sim = engine.Simulator("synthetic")
    unfiltered = sim.run(base)
    assert unfiltered["base"]["count"] and unfiltered["edge"]["gross_expectancy"] is not None
    assert all("initial_stop" in t and "initial_target" in t and
        t["signal"] < t["entry"] <= t["exit"] for t in unfiltered["trades"])
    gated = sim.run(base | {"regime":"changed"})
    assert gated["base"]["count"] <= unfiltered["base"]["count"]
    again = sim.run(base)
    assert digest(again["trades"]) == digest(unfiltered["trades"])
    assert again["signals"] == unfiltered["signals"]


@pytest.mark.parametrize("step", (60, 240, 1440))
@pytest.mark.parametrize("days", (1, 2, 3, 5, 7))
def test_swing_all_horizons_and_gaps(step, days):
    spec = job("residual", step)
    spec["rule"].update(assets=["AVAX"], hold=days*1440//step)
    result = engine.Simulator("synthetic").run(spec)
    for t in result["trades"]:
        assert t["exit"]-t["entry"] <= days*data.DAY
        assert all(t["entry"] < p["at"] <= t["exit"] for p in t["payments"])


def test_interior_model_checks_all_cutoffs_before_freeze_and_never_opens_outer(monkeypatch):
    original = data.synthetic
    def guarded(a, step, outer):
        assert not outer
        return original(a, step, outer)
    monkeypatch.setattr(data, "synthetic", guarded)
    x = engine.Simulator("synthetic").run(job(model="ridge"))
    assert len(x["training"]) == 15
    assert set(f["cutoff"] for f in x["training"]) == set(x["window"])
    assert all(f["last_label"]*1000 < f["cutoff"] for f in x["training"])
    assert x["training_ok"]
    assert sum(f["accepted"] for f in x["fits"]) <= sum(f["predictions"] for f in x["fits"])
    assert x["edge"]["fits_ok"] == 15 and x["edge"]["fits_failed"] == 0


def test_daily_without_history_must_fail_early():
    x = engine.Simulator("synthetic").run(job(step=1440, model="ridge"))
    assert not x["training_ok"] and not x["eligible"] and "entrenamiento inviable" in x["reasons"]
    assert x["edge"]["fits_failed"] > 0 and "I" in x["edge"]["causes"]


def test_frozen_model_does_not_refit_on_second_half():
    x = engine.Simulator("synthetic", True).run(job(model="tree"))
    assert len(x["training"]) == 5
    assert all(f["cutoff"]==x["window"][0] for f in x["training"])
    assert x["edge"]["fits_ok"] == 5


def test_passive_reference_is_long_only_and_charges_multiday_funding():
    proposal = job(variant="passive")
    x = engine.Simulator("synthetic").run(proposal)
    assert x["base"]["count"] > 0
    assert all(t["side"]=="long" and t["reason"] not in ("stop","objetivo") for t in x["trades"])
    assert any(len(t["payments"]) > 3 for t in x["trades"])


def test_scaling_risk_preserves_signal_and_never_increases_entry_risk(monkeypatch):
    from quant_terminal.discovery.lab.indicators import Panel
    original = Panel.regimes
    monkeypatch.setattr(Panel, "regimes", lambda p: original(p).assign(volatility="high"))
    s = engine.Simulator("synthetic")
    a = job()
    b = a | {"profile":a["profile"] | {"volatility":True}}
    fixed, variable = s.run(a), s.run(b)
    assert fixed["signals"] == variable["signals"]
    assert any(t["risk_scale"] == "0.5" for t in variable["trades"])
    assert all(D(t["risk_scale"])==D(".5") for t in variable["trades"])
    assert abs(D(variable["trades"][0]["qty"])) < abs(D(fixed["trades"][0]["qty"]))


def test_score_uses_rates_drawdown_concentration_complexity_and_half_dispersion():
    good = dict(count=40, rate=.04, gross=500, expectancy=10, without_best=.03, exposure=.1, blocks=46,
                drawdown=.02, liquidation=0, halves=[dict(count=22,net=.03), dict(count=18,net=.01)],
                fees=45, funding=-5, slippage=30, spread=20, penalty=0, positive=600, negative=200,
                wins=30, losses=10, profit_factor=3, net=400)
    result = analytics.evaluate(good, good|dict(rate=.035), job(), False, [], [], True)
    assert result["eligible"]
    assert result["edge"]["complexity"] == 4
    assert result["edge"]["payoff"] == pytest.approx(1)
    assert result["score"] == pytest.approx(.035-.25*.02-.5*.02-.5*.01-.00005*4)
    assert not analytics.evaluate(good|dict(blocks=6), good, job(), False, [], [], True)["eligible"]


def test_daily_portfolio_uses_twenty_returns_known_before_the_cut():
    from quant_terminal.discovery.lab.portfolio import allocate
    proposal = job(step=1440)
    proposal["profile"]["allocation"] = "inverse"
    result = engine.Simulator("synthetic").run(proposal)
    frames = {a:data.synthetic(a,1440)[0] for a in ASSETS}
    amounts = allocate(frames, "inverse", result["window"][0])
    expected = {a:1/f.iloc[39:60].close.pct_change().dropna().std(ddof=0) for a,f in frames.items()}
    assert float(amounts["BTC"]) == pytest.approx(10000*expected["BTC"]/sum(expected.values()))
    assert result["base"]["portfolio"]["accounts"]["BTC"]["initial"] == str(amounts["BTC"])


def test_partial_prediction_failure_blocks_entire_policy(monkeypatch):
    from sklearn.linear_model import Ridge
    predict = Ridge.predict
    calls = 0
    def fail_once(model, x):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("privado")
        return predict(model,x)
    original = data.synthetic
    def split(asset,step,outer):
        frame, fees = original(asset,step,outer)
        return frame.drop(frame.index[80*24]),fees
    monkeypatch.setattr(data,"synthetic",split)
    monkeypatch.setattr(Ridge,"predict",fail_once)
    proposal = job(model="ridge")
    proposal["rule"]["assets"]=["BTC"]
    result = engine.Simulator("synthetic").run(proposal)
    assert [f["predictions"]>0 for f in result["fits"]]==[False,True,True]
    assert "fallo" in result["fits"][0]["reason"]
    assert not result["training_ok"] and "I" in result["edge"]["causes"] and not result["eligible"]


def test_open_and_forced_close_at_same_clock_are_reconciled_once():
    from quant_terminal.discovery.lab.portfolio import Portfolio
    proposal = job()
    portfolio = Portfolio(proposal["rule"],proposal["profile"],"base",{a:D(2000) for a in ASSETS})
    cell = portfolio.cells["BTC"]
    cell.trades.append(dict(asset="BTC",entry=42,exit=42,mm="1",margin="40",nominal="40",risk="1",net="-1"))
    cell.cash -= 1
    stats = portfolio.reconcile()
    assert portfolio.cash==D(9999) and stats["peak_positions"]==1
    assert D(portfolio.trades[0]["portfolio_capital"])==portfolio.cash
