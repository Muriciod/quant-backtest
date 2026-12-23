"""Mecanismos de ASD-07 con calendarios y precios inventados."""
from itertools import product

import numpy as np
import pandas as pd
import pytest

from quant_terminal.discovery.config import ASSETS
from quant_terminal.discovery.lab import data, mechanisms as m, plan, rules
from quant_terminal.discovery.lab.indicators import Panel


@pytest.mark.parametrize("family,step", list(product(("persistence", "residual", "recovery"), (15, 60, 240, 1440))))
def test_hypotheses_contract_and_controls(family, step):
    c = plan.configure({})
    style = "swing" if step >= 60 else "day"
    job = m.anchor(c, family, style, step)
    rule = job["rule"]
    assert rules.validate(rule) == rule and rule["hypothesis"] and rule["refutation"]
    assert not ("BTC" in rule["assets"] and family == "residual")
    controls = list(m.controls(job))
    assert len(controls) >= 4
    assert all(ctrl["control"] and ctrl["parent"] == plan.key(job) for ctrl in controls)
    assert all(plan.key(ctrl) != plan.key(job) for ctrl in controls)
    for ctrl in controls:
        rules.validate(ctrl["rule"])
    if family == "residual":
        assert {x["control"] for x in controls} >= {"reversión absoluta", "movimiento BTC", "mercado sin el activo"}
    if family == "recovery":
        assert any(x["control"] == "sin recuperación estructural" for x in controls)


def panels(step=60, n=190):
    frames = {a:data.synthetic(a, step)[0].iloc[:n].copy() for a in ASSETS}
    return m.panels(frames, step)


def test_residual_uses_previous_regression_and_contemporaneous_factor():
    group = panels()
    x = group["BTC"].get("close").pct_change().to_numpy()
    y = group["ETH"].get("close").pct_change().to_numpy()
    residual = group["ETH"].get("residual")
    assert residual.iloc[:61].isna().all()
    for i in (61, 88, 139):
        factor, target = x[i-60:i], y[i-60:i]
        beta, alpha = np.polyfit(factor, target, 1)
        sigma = np.std(target-alpha-beta*factor)
        assert residual.iloc[i] == pytest.approx((y[i]-alpha-beta*x[i])/sigma, abs=1e-10)
    reference = np.mean([p.get("close").pct_change().to_numpy() for a,p in group.items() if a!="ETH"], axis=0)
    assert group["ETH"].get("market_move").iloc[80] == pytest.approx(
        (reference[80]-np.mean(reference[20:80]))/np.std(reference[20:80]))


def test_residual_is_undefined_without_factor_or_with_zero_variance():
    p = panels()
    assert Panel(p["ETH"].frames[60], 60).get("residual").isna().all()
    assert p["BTC"].get("residual").isna().all()
    f = p["BTC"].frames[60].copy()
    for k in ("open", "high", "low", "close"):
        f[k] = f["mark_"+k] = 100.
    f["quote"] = f.volume*100
    z = m.panels({a:f for a in ASSETS}, 60)
    assert z["ETH"].get("residual").isna().all()


def test_daily_disjoint_legs_and_completed_higher_clock():
    p = panels(60, 720)["LINK"]
    last = p.get("close").to_numpy()
    x = p.get("leg4@1440")
    assert x.iloc[:191].isna().all()
    assert x.iloc[191] == pytest.approx(last[119]/last[23]-1)
    assert x.iloc[213] == x.iloc[191]
    assert p.get("roc:3@1440").iloc[191] == pytest.approx(last[191]/last[119]-1)


@pytest.mark.parametrize("family", ("persistence", "residual", "recovery"))
def test_future_does_not_change_entry_or_exits(family):
    spec = m.anchor(plan.configure({}), family, "swing", 60)["rule"]
    group = panels(60, 1100)
    short = m.panels({k:p.frames[60].iloc[:870] for k,p in group.items()}, 60)
    for member in spec["assets"]:
        expected = rules.signals(spec, short[member], include_levels=False)
        actual = rules.signals(spec, group[member], include_levels=False)
        pd.testing.assert_frame_equal(expected, actual.iloc[:870], check_freq=False)


def test_regime_gate_never_uses_a_close_from_the_current_day():
    p = panels(60, 1500)["AVAX"]
    transition = m.transition(p.regimes())
    assert not transition.iloc[:21*24].any()
    assert transition.groupby(transition.index.normalize()).nunique().max() == 1


def test_accepted_control_has_no_implicit_role_in_selection():
    job = m.anchor(plan.configure({}), "persistence", "swing", 60)
    modified = job | {"model":"hist", "regime":"aligned"}
    refs = {r["control"]:r for r in m.controls(modified)}
    assert refs["sin modelo"]["model"] == "rule"
    assert refs["sin régimen"]["regime"] == "any"
    assert refs["predicción simple"]["model"] == "simple"
