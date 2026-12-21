"""Referencias independientes sobre precios ficticios y relojes de ASD-05."""
from collections import Counter
import json

import numpy as np
import pytest

from quant_terminal.discovery.multi import composer as c, features as f
from quant_terminal.discovery.multi import contract, search


def candles(prices):
    values = np.repeat(np.asarray(prices, float)[:, None], 5, axis=1)
    v = np.ones_like(values)
    return dict(open=values.copy(), high=values+1, low=values-1, close=values.copy(),
                mark_close=values.copy(), quote=values.copy(), volume=v, buy=v/2)


def frames():
    t = np.arange(720)
    return {60:candles(100+np.sin(t*.2)), 240:candles(100+np.sin(t[3::4]*.2))}


def test_indicators():
    frame = candles(range(101,201))
    x = f.features(frame, 60)
    assert x["sma20"][19,0] == 110.5
    assert x["atr"][13,0] == 2
    assert x["rsi"][14,0] == 100
    assert x["vwap"][19,0] == 110.5 and x["session"][24,0] == 125
    assert x["upper"][19,0] == pytest.approx(110.5 + 2*(399/12)**.5)
    assert x["lower"][19,0] == pytest.approx(110.5 - 2*(399/12)**.5)
    assert np.isnan(x["rsi"][13,0]) and np.isnan(x["macd"][24,0])

    def ema(w):
        y = 101
        for p in range(102,127):
            y += 2*(p-y)/(w+1)
        return y

    assert x["ema8"][25,0] == pytest.approx(ema(8))
    assert x["macd"][25,0] == pytest.approx(ema(12)-ema(26))
    frame["volume"][0] = 0
    frame["quote"][0] = frame["buy"][0] = 0
    assert np.isnan(f.features(frame,60)["session"][0]).all()
    frame["close"][3,0] = np.nan
    with pytest.raises(ValueError):
        f.Panel({60:frame})


def test_structures():
    frame = candles([10,11,14,12,11,10,11,12,11,9,11,10,7,9,10,9,16,13])
    frame["close"][9] = 11
    frame["open"][15] = 10
    frame["open"][16] = 11
    x = f.features(frame,60)
    assert np.isnan(x["swing_high"][3,0]) and x["swing_high"][4,0] == 15
    assert x["sweep"][9,0] == 1
    assert x["bos"][12,0] == -1
    assert x["choch"][16,0] == x["block"][16,0] == 1
    assert np.isnan(x["block_lo"][15,0]) and x["block_lo"][16,0] == 8


def test_gap_and_retest():
    frame = candles([99,100,102,102,106])
    frame["open"][1] = 99
    frame["low"][3] = 100.5
    x = f.features(frame,60)
    assert x["fvg"][:,0].tolist()[:4] == [0,0,1,0]
    assert (x["fvg_lo"][2,0], x["fvg_hi"][2,0]) == (100,101)
    assert x["fvg_retest"][:,0].tolist() == [0,0,0,1,0]
    frame["low"][3] = 99
    assert not f.features(frame,60)["fvg_retest"].any()


def test_zone_expires_and_short_mirrors_long():
    frame = candles([99,100,102,103,104,105,106,107,108,102])
    frame["open"][1] = 99
    frame["low"][9] = 100.5
    mirror = candles(200-frame["close"][:,0])
    mirror.update(open=200-frame["open"],low=200-frame["high"],high=200-frame["low"])
    for sign, data in ((1,frame),(-1,mirror)):
        x = f.features(data,60)
        assert x["fvg"][2,0] == sign
        assert np.isfinite(x["fvg_lo"][8]).all()
        assert np.isnan(x["fvg_lo"][9]).all()
        assert not x["fvg_retest"].any()


def test_grammar():
    rules = [c.propose(11,0,k,[60,240]) for k in range(100)]
    assert [r["asset"] for r in rules[:6]] == c.GRAMMAR["assets"]
    assert len({r["family"] for r in rules[6:18]}) == 12
    assert {r["profile"] for r in rules} == set(c.GRAMMAR["profiles"])
    for k, rule in enumerate(rules):
        c.validate_rule(rule)
        for control in c.controls(rule).values():
            c.validate_rule(control)
        c.validate_rule(c.propose(11,0,k+50,[60,240],rule))
        assert c.describe(rule) and c.propose(11,0,k,[60,240]) == rule
    with pytest.raises(ValueError):
        c.validate_rule(rules[0] | dict(confirm=["volume","volume"]))
    with pytest.raises(ValueError):
        c.validate_rule(rules[0] | dict(step=True))
    assert c.compose(rules[0],confirm=["volume","rsi"]) == c.compose(rules[0],confirm=["rsi","volume"])


@pytest.mark.parametrize("steps", [[5,15,60,240],[15,60,240],[60,240]])
def test_fresh_even_ordinals_cover_all_specialists_and_frequencies(steps):
    fresh = [c.propose(11,0,k,steps) for k in range(38,2000,2)]
    strata = {(r["family"],r["asset"],r["side"],r["step"]) for r in fresh}
    assert len(strata) == 12*6*3*len(steps)


@pytest.mark.parametrize("step,slow", [(5,15),(15,60),(60,240)])
def test_context_at_the_last_closed_bar(step,slow):
    hours = 480
    n = hours*60//step
    m = hours*60//slow
    frame = candles(100+np.arange(n)*.002)
    close = 100+np.arange(m)*.005
    t = m-10
    close[t:] = 50
    data = {step:frame,slow:candles(close)}
    panel = f.Panel(data)
    border = (t+1)*slow//step-1
    side = np.ones((2,5))
    ctx = c._context(panel,step,border-1,border+1,"market",side)
    assert ctx[0].all() and not ctx[1].any()
    with pytest.raises(ValueError):
        f.Panel(data | {slow:candles(close[:-1])})


def test_opportunities_and_net_versus_controls():
    data = {60:candles(100+np.arange(720)*.2)}
    panel = f.Panel(data)
    rule = c.baseline("ETH")
    a,atr,info = c.signals(panel,rule,360,600)
    assert a[0,1] == pytest.approx(2*10000*atr[0,1]/172-15)
    assert not a[:,0].any()
    assert info["opportunities"] == 204 == info["funnel"]["selected"]
    assert not c.signals(panel,c.compose(rule,side="short"),360,600)[0].any()
    general = c.signals(panel,c.controls(rule)["generalist"],360,600)[0]
    np.testing.assert_array_equal(general[:,0],a[:,1])
    assert not c.signals(panel,c.compose(rule,confirm=["volume"]),360,600)[0].any()
    a,b = np.array([1,2,-5,0]),np.array([-2,1,-6,1])
    assert c._combine(a,b).tolist() == [0,2,-6,1]


@pytest.mark.parametrize("model", ["rule","ridge","boost","hist"])
def test_signals_purged(model):
    data = frames()
    panel = f.Panel(data)
    rule = c.compose(c.baseline(), model=model, context="trend")
    first,_,info = c.signals(panel,rule,360,600)
    assert first.shape == (240,5) and not first[-36:].any()
    json.dumps(info, allow_nan=False)
    if model != "rule":
        assert info["fits"] == 1 and info["trained_until"] < 360
        assert c.signals(panel,rule,360,600)[2]["hits"] == 1
    for step in data:
        for field in ("open","high","low","close","mark_close","quote"):
            data[step][field][443*60//step+1:] *= 2
    other = f.Panel(data)
    after,_,new = c.signals(other,rule,360,600)
    assert not new["hits"]
    np.testing.assert_array_equal(first[:84], after[:84])
    assert panel.detail(60,443,0) == other.detail(60,443,0)


def test_future_cannot_change_orders_or_choice():
    spec = contract.experiment(dict(source="synthetic"),"test")
    end = contract.windows("demo",0)[-1][0]

    def run(sign):
        t = np.arange(end+72)
        frame = candles(100+t*.3+np.where(t>=end,50*sign,0))
        for name in ("open","high","low"):
            frame["mark_"+name] = frame[name]
        for name in ("funding","funding_mark","funding_delay_ms"):
            frame[name] = np.zeros_like(frame["close"])
        frame["quote"] *= 100000
        frame["volume"] *= 100000
        panel = f.Panel({60:frame})
        rows = [search.internal(panel,spec,0,c.baseline(asset),Counter(),detail=True)|dict(ordinal=i)
                for i,asset in enumerate(("ETH","NEAR"))]
        return rows, search.selected(rows)

    rows,choice = run(1)
    assert choice and choice["periods"][0]["base_detail"]["trades"]
    assert (rows,choice) == run(-1)
