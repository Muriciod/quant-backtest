"""Controles causales. Nunca consultan archivos de mercado."""
from decimal import Decimal as D, localcontext

import numpy as np
import pytest

from quant_terminal.discovery.diagnosis import engine
from quant_terminal.discovery.diagnosis.panels import generate
from quant_terminal.discovery.multi import composer, features, margin


def reflected(prices):
    p = np.tile(prices[:, None], (1, 5))
    o = np.vstack((p[:1], p[:-1]))
    v = np.full_like(p, 100.)
    return dict(open=o, high=np.maximum(o,p)+.25, low=np.minimum(o,p)-.25, close=p,
                mark_close=p, volume=v, quote=p*v, buy=v/2)


def test_linear_reflection_of_ohlc_swaps_high_and_low_and_mirrors_setups():
    t = np.arange(760)
    p = 100+np.sin(t*.15)*4 + np.sin(t*.42)*2
    bull, bear = reflected(p), reflected(200-p)
    np.testing.assert_allclose(bear["high"], 200-bull["low"])
    a, b = features.features(bull, 60), features.features(bear, 60)
    np.testing.assert_allclose(b["rsi"][20:], 100-a["rsi"][20:], atol=1e-10)
    np.testing.assert_allclose(b["vwap"][20:], 200-a["vwap"][20:])
    for key in ("cross", "bos", "choch", "sweep", "block", "reversion", "donchian"):
        np.testing.assert_array_equal(a[key], -b[key])
    flat = features.Panel({60: reflected(np.full(760, 100.))})
    for name in ("ema", "rsi", "vwap", "block", "fvg", "sweep", "breakout"):
        rule = composer.compose(composer.baseline(), family=name)
        assert not composer.signals(flat, rule, 360, 720)[0].any()


def test_future_changes_across_three_clocks_leave_earlier_decisions_unchanged():
    frames, _ = generate("both", 3200002, "verification", quarters=True)
    prefix = 840
    altered = {s: {k:x.copy() for k,x in f.items()} for s,f in frames.items()}
    for step, frame in altered.items():
        for name in ("open", "high", "low", "close", "mark_open", "mark_high", "mark_low", "mark_close", "quote"):
            frame[name][prefix*60//step:] *= 1.5
    before, after = [composer.Panel(x) for x in (frames, altered)]
    for step in (15, 60, 240):
        left, right, split = [h*60//step for h in (600, 1008, prefix)]
        for k, x in before.x[step].items():
            np.testing.assert_array_equal(x[:split], after.x[step][k][:split])
        for family in ("sweep", "breakout", "block", "fvg", "flow", "vwap"):
            rule = composer.compose(composer.baseline(step=step), family=family, context="market")
            a, b = [composer.signals(panel, rule, left, right)[0] for panel in (before, after)]
            np.testing.assert_array_equal(a[:split-left], b[:split-left])
    del altered[60]["mark_low"]
    with pytest.raises(ValueError):
        engine.validate(altered, 1512)


def flat(n=24):
    f = {k: np.full((n, 5), 100.) for k in
         "open high low close mark_open mark_high mark_low mark_close".split()}
    for k, v in dict(quote=9000000, atr=.01, funding=0, funding_mark=0, funding_delay_ms=0).items():
        f[k] = np.full((n, 5), float(v))
    return f, np.zeros((n, 5))


@pytest.mark.parametrize("sign", [1, -1])
def test_i_plus_two_target_from_open_and_pessimistic_fill(sign):
    frame, pred = flat()
    rule = composer.compose(composer.baseline(), exit="tight")
    pred[0, 0] = sign
    frame["atr"][:, 0] = 2
    frame["high" if sign > 0 else "low"][2, 0] = 100+sign*4
    frame["open"][3, 0] = frame["high" if sign > 0 else "low"][3, 0] = 100+sign
    result = margin.simulate(frame, 0, len(pred), pred, rule, "free", True)
    t, = result["trades"]
    assert (t["signal"], t["entry"], t["exit"]) == (3600, 7200, 10800)
    assert D(t["stop"]) == 100-D("1.5")*sign and D(t["target"]) == 100+sign*3
    assert t["reason"] == "objetivo" and D(t["exit_ref"]) == 100+sign
    assert D(t["net"]) == abs(D(t["qty"]))
    assert abs(D(t["qty"])) == D("13.29787234")  # 25 / (1,50 + 0,38).
    with localcontext(margin.ACCOUNTING_CONTEXT):
        earlier = margin.Book(frame, rule, "free", False, 0)
        earlier.delay = 1
        earlier.run(0, len(pred), pred)
    assert earlier.count == 1 and earlier.trajectory.hexdigest() != result["trajectory"]


def test_noise_can_be_a_false_winner_in_an_interior_only():
    from quant_terminal.discovery.multi import search
    scenario = dict(net=.03, drawdown=.01, drawdown_capital=.01, risk=False, indeterminate=0,
                    insolvent=False, liquidations=0, concentration=.3, count=18, days=7)
    w = dict(base=scenario, adverse=scenario | dict(net=.015), info=dict(opportunities=18))
    winner = search.score([w]*3, 1) | dict(rule=composer.baseline(), ordinal=0)
    assert search.selected([winner]) == winner
    bad = w | dict(base=scenario | dict(net=-.01))
    rows = [search.score([bad], 0, True) | dict(rule=winner["rule"], fold=i) for i in range(3)]
    assert not search.decision(rows)["candidate"]


def test_matched_clocks_have_equal_economic_horizon_and_two_cost_schedules():
    from qa.cal_development import clocks
    sample = clocks()
    assert list(sample) == ["15", "60", "240"]
    for row in sample.values():
        assert row["signals"] == row["count"] == 60
        assert row["hours"] == 720 and row["days"] == 12
    assert sample["60"]["net"] == sample["240"]["net"]
    assert sample["15"]["net"] < sample["60"]["net"]


def test_risk_and_exposure_are_independent_of_nominal_multiplier():
    from qa.cal_development import leverage
    rows = leverage()
    assert len({r["gross"] for k,r in rows.items() if k.startswith("flat")}) == 1
    assert rows["flat1"]["margin"] == pytest.approx(rows["flat10"]["margin"]*10)
    assert rows["cross10"]["exposure"] > rows["cross3"]["exposure"] > rows["flat3"]["exposure"]
    assert all(r["risk"] <= 100 for r in rows.values())
    assert all(r["exposure"] <= 3 for r in rows.values())


def test_liquidity_changes_exposure_at_each_multiplier_without_raising_risk():
    from qa.cal_development import leverage
    deep, thin = leverage(), leverage(quote=800_000)
    # 10 pb de 800.000 a 100,02 por unidad, truncados a ocho decimales.
    size = D("7.99840031")
    expected = 5*size*(D("100.9798")-D("100.02")-D(".0005")*D("200.9998"))
    for name, row in thin.items():
        assert D(row["net"]) == expected
        assert 0.399 < row["exposure"] < 0.401 < deep[name]["exposure"]
        assert 0 < row["risk"] < deep[name]["risk"] <= 100


def test_matched_generalist_and_specialist_keep_same_signal_horizon_and_count_positions():
    from qa.cal_development import cohorts
    rows = cohorts()
    assert len(rows) == 12
    for a in ("both", "localized"):
        by_asset = [r for r in rows if r["case"] == a]
        general, *individual = by_asset
        assert sum(r["opportunities"] for r in individual) == general["opportunities"]
        assert all(r["hours"] == 4*r["count"] for r in by_asset)
        assert general["trials"] == 1 and len(individual) == 5
        if a == "localized":
            target = next(r for r in individual if r["target"])
            assert target["eligible"] and target["count"] < general["count"]
            assert target["stress_bp"] > general["stress_bp"]


def test_cache_keys_ignore_post_fit_sides_but_never_fold_estimator_or_horizon():
    frames, truth = generate("both",3200003,"development")
    panel = composer.Panel(frames)
    for model in ("boost", "ridge", "hist"):
        for h in (2,4):
            r = composer.compose(truth.rule, model=model, horizon=h)
            for start in (744,936):
                pred, _, info = composer.signals(panel, r, start, start+192)
                assert info["fits"] == 1
                assert info["trained_until"] <= start-36+1+h
                subsets = []
                for side in ("short","long"):
                    only = composer.compose(r, side=side)
                    part, _, reuse = composer.signals(panel, only, start, start+192)
                    assert reuse["hits"] == 1
                    subsets.append(part)
                np.testing.assert_array_equal(pred, subsets[0]+subsets[1])
    assert len(panel.cache) == 12
