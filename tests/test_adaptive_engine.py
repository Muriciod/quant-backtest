"""Casos inventados. Las fechas históricas solo se usan para aritmética del calendario."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from types import SimpleNamespace

import numpy as np
import pytest

from quant_backtest.data import Candle, MarketData
from quant_terminal.discovery.adaptive import contract as c, panel
from quant_terminal.discovery.futures.panel import Payment

T = datetime(2000, 1, 1, tzinfo=UTC)
H = timedelta(hours=1)


def test_calendar_and_strict_maturity_in_all_clocks():
    assert c.windows("history", 0) == [(6600, 7320), (7320, 8040), (8040, 8760), (8760, 11640)]
    assert c.windows("history", 2)[-1] == (14592, 17520)
    assert list(panel.origins(96, 128, 1)) == [96, 97, 98, 99, 100, 101]
    assert list(panel.origins(96, 128, 4)) == [99]
    assert list(panel.origins(96, 125, 4)) == []
    with pytest.raises(ValueError):
        c.windows("history", True)


@pytest.mark.parametrize("params", [
    {"source":"asd03", "scenario":"common"}, {"source":"asd03", "seed":False},
    {"source":"asd03", "assets":["BTC"]}, {"source":"asd03", "fees":0},
    {"source":"asd03", "design":"mirror"}, {"source":"fictitious", "design":"history"},
    {"source":"fictitious", "seed":True}, {"source":"fictitious","scenario":"future"},
    {"source":"oi"}, {"source":"fictitious", "end":"2025-01-01"}
])
def test_recipe_cannot_be_extended(params):
    with pytest.raises(ValueError):
        c.experiment(params)


def test_invented_prices_cannot_be_treated_as_history():
    with pytest.raises(ValueError):
        list(panel.synthetic(c.experiment({"source":"asd03"})))


@pytest.fixture(scope="module")
def series():
    return list(panel.synthetic(c.experiment({"source":"fictitious", "seed":28980})))


def test_complete_four_hours_and_causal_vwap(series):
    market, marks, _ = series[0]
    bars = market.candles
    frame = panel.bars(market, marks, 4)
    assert frame["open"][0] == float(bars[0].open)
    assert frame["high"][0] == float(max(t.high for t in bars[:4]))
    assert frame["low"][0] == float(min(t.low for t in bars[:4]))
    assert frame["close"][0] == float(bars[3].close)
    assert frame["mark"][0] == float(marks[3].close)
    with pytest.raises(ValueError):
        panel.bars(replace(market, candles=bars[:-1]), marks[:-1], 4)
    data = panel.assemble(c.experiment({"source":"fictitious", "seed":28980}), series)
    q = sum(t.quote_asset_volume for t in bars[76:100])
    v = sum(t.volume for t in bars[76:100])
    expected = 10000*(bars[99].close*v/q-1)
    assert data.x[1,24]["vwap"][99,0] == pytest.approx(float(expected), abs=1e-9)
    slow_q = sum(t.quote_asset_volume for t in bars[4:100])
    slow_v = sum(t.volume for t in bars[4:100])
    expected_slow = 10000*(bars[99].close*slow_v/slow_q-1)
    assert data.x[4,24]["vwap"][24,0] == pytest.approx(float(expected_slow), abs=1e-9)
    assert data.x[1,12]["context"][98,0] == pytest.approx(10000*np.log(float(bars[95].close/bars[71].close)))
    assert data.x[1,12]["context"][99,0] == pytest.approx(10000*np.log(float(bars[99].close/bars[75].close)))


@pytest.mark.parametrize("problem", ["hole","duplicate","other_year","zero_volume","no_flow","taker_over","mark","payment"])
def test_missing_mixed_or_defective_blocks_stop_before_features(series,problem):
    market, marks, payments = series[0]
    bars = list(market.candles)
    if problem == "hole":
        del bars[4]
    elif problem == "duplicate":
        bars[4] = bars[3]
    elif problem == "other_year":
        bars[4] = replace(bars[4], timestamp=datetime(2025,1,1,tzinfo=UTC))
    elif problem == "zero_volume":
        bars[4] = replace(bars[4], volume=D(0))
    elif problem == "no_flow":
        bars[4] = replace(bars[4], taker_buy_base_asset_volume=None)
    elif problem == "taker_over":
        bars[4] = replace(bars[4], taker_buy_base_asset_volume=bars[4].volume+1)
    elif problem == "mark":
        marks = marks[1:]
    else:
        payments = {i:p for i,p in payments.items() if i}
    bad = [(replace(market, candles=tuple(bars)), marks, payments), *series[1:]]
    with pytest.raises(ValueError):
        panel.assemble(c.experiment({"source":"fictitious", "seed":28980}), bad)


def test_changed_future_preserves_every_feature_and_mature_label(series):
    config = c.experiment({"source":"fictitious", "seed":28980})
    a = panel.assemble(config, series)
    market, marks, payments = series[0]
    future = tuple(replace(b, high=b.high*2, close=b.close*2, open=b.open*2) for b in market.candles[504:])
    b = panel.assemble(config, [(replace(market,candles=market.candles[:504]+future),marks,payments),*series[1:]])
    for (step,w), data in a.x.items():
        for k,v in data.items():
            np.testing.assert_array_equal(v[:504//step], b.x[step,w][k][:504//step])
    early = a.prefix(504)
    assert len(early.markets[0].candles) == len(early.marks[0]) == len(early.opens) == 504
    assert max(early.funding[0]) == 496
    assert len(early.x[4,12]["log1"]) == 126
    for step,horizon in [(1,2),(1,4),(1,8),(4,12),(4,24)]:
        idx = panel.origins(96,504,step)
        np.testing.assert_array_equal(panel.labels(early,idx,horizon), panel.labels(b,idx,horizon))
        assert panel.labels(a,idx,horizon)[0,0] == pytest.approx(10000*(
            float(market.candles[idx[0]+2+horizon].open / market.candles[idx[0]+2].open)-1))
    assert a.x[1,24]["trend"][504,0] != b.x[1,24]["trend"][504,0]


def fixture(names=("BTC",), payment_ms=0, atr=20):
    bars = tuple(Candle(T+i*H,*[D(100)]*4,D(30000),D(3000000)) for i in range(144))
    due = Payment(T+104*H+timedelta(milliseconds=payment_ms),D(".0001"),None)
    markets = tuple(MarketData(a+"USDT",H,bars,"fake") for a in names)
    return SimpleNamespace(markets=markets, marks=tuple(bars for _ in names),
                           funding=tuple({104:due} for _ in names),
                           x={(1,24):{"atr":np.full((144,len(names)),float(atr))}})


def predicted(p, values):
    pred = np.zeros((22,len(p.markets)))
    for i, row in values.items():
        pred[i-96] = row
    return pred


BASE = dict(step=1, horizon=4, lookback=24, threshold=0, risk_bp=10, gross_bp=5000, exit="time")


@pytest.mark.parametrize("sign,quantity,fee,funding,net", [
    (1, "7.69076953", ".7690769530", "-.0769076953", "-1.1536154295"),
    (-1, "-7.69230769", ".7692307690", ".0769230769", "-.9999999997")
])
def test_decimal_cash_and_single_payment_at_expiry(sign,quantity,fee,funding,net):
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture()
    r = simulate(p,96,144,predicted(p,{98:sign*40}),BASE,"base")
    t, = r["trades"]
    assert t["entry"] == (T+100*H).timestamp() and t["exit"] == (T+104*H).timestamp()
    assert D(t["qty"]) == D(quantity)
    assert D(t["fees"]) == D(fee) and D(t["funding"]) == D(funding)
    assert D(t["net"]) == D(net) == D(r["metrics"]["net_usdt"])
    assert D(r["path"][-1][4]) == D(10000)+D(net)
    assert D(t["risk_usdt"]) <= 10 and abs(D(t["qty"])) == D(t["authorized"])
    assert r["metrics"]["proxy_count"] == 1 and r["metrics"]["profit_factor"] == 0
    assert r["metrics"]["long"] == int(sign>0)


def test_payment_just_after_fill_is_not_charged_on_expiration():
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture(payment_ms=5)
    first, second = simulate(p,96,144,predicted(p,{98:40,102:-40}),BASE,"base")["trades"]
    assert not first["payments"] and D(second["funding"]) == -D(second["qty"])*D(".01")


@pytest.mark.parametrize("sign,low,high,gap,reason,price,ambiguous",[
    (1,98,103,100,"stop",99,True), (-1,97,102,100,"stop",101,True),
    (1,99,100,94,"stop",94,False), (-1,100,101,106,"stop",106,False),
    (1,100,103,107,"objetivo",102,False), (-1,97,100,93,"objetivo",98,False),
    (1,100,100,92,"gap",92,False), (-1,100,100,108,"gap",108,False),
])
def test_barriers_are_armed_before_touch_and_do_not_fill_at_best_price(sign,low,high,gap,reason,price,ambiguous):
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture()
    bars = list(p.markets[0].candles)
    bars[98] = replace(bars[98],low=D(low),high=D(high))
    bars[99] = replace(bars[99],open=D(gap),high=D(max(gap,100)),low=D(min(gap,100)))
    p.markets = (replace(p.markets[0],candles=tuple(bars)),)
    r = simulate(p,96,144,predicted(p,{96:sign*30}),BASE|{"exit":"atr"},"base")
    t, = r["trades"]
    assert t["reason"] == reason and D(t["exit_ref"]) == price
    assert t["ambiguous"] is ambiguous and t["exit"] == (T+99*H).timestamp()
    assert r["metrics"]["ambiguities"] == int(ambiguous)


@pytest.mark.parametrize("atr,reason", [(0,"volatilidad"), (20,"margen")])
def test_no_free_entry_or_zero_distance(atr, reason):
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture(atr=atr)
    r = simulate(p,96,144,predicted(p,{96:16 if atr else 40}),BASE,"base")
    assert not r["trades"] and r["decisions"][0] == reason


def test_opposite_signals_keep_joint_limit_and_order_invariance():
    from quant_terminal.discovery.adaptive.economy import simulate
    names = ("BTC","ETH","AVAX","NEAR","LINK")
    signals = [40,-40,40,-40,40]
    for atr in (20,260):
        results = []
        for reverse in (1,-1):
            p = fixture(names[::reverse],atr=atr)
            data = simulate(p,96,144,predicted(p,{96:signals[::reverse]}),BASE|{"risk_bp":25},"base")
            assert len(data["trades"]) == 5
            assert sum(abs(D(t["qty"]))*100 for t in data["trades"]) <= 5000
            assert sum(D(t["risk_usdt"]) for t in data["trades"]) <= 100
            assert data["metrics"]["max_exposure"] <= .5
            results.append([(t["asset"],t["qty"],t["net"]) for t in data["trades"]])
        assert results[0] == results[1]


def test_later_mark_jump_forces_exit_only_after_observation():
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture(("A","B","C","D","E"))
    p.marks = tuple(b[:99]+(replace(b[99],high=D(160),close=D(160)),)+b[100:] for b in p.marks)
    r = simulate(p,96,144,predicted(p,{96:-45,99:45}),BASE|{"risk_bp":25,"gross_bp":7500},"base")
    assert r["breaches"][0]["reason"] == "exposición"
    assert all(t["exit"] == (T+100*H).timestamp() and t["reason"]=="riesgo" for t in r["trades"])
    assert r["veto"]["riesgo"] == 5
    p.marks = tuple(b[:99]+(replace(b[99],high=D(500),close=D(500)),)+b[100:] for b in p.marks)
    with pytest.raises(ArithmeticError,match="insolvente"):
        simulate(p,96,144,predicted(p,{96:-45}),BASE|{"risk_bp":25,"gross_bp":7500},"base")


@pytest.mark.parametrize("field", ["qty","gross","entry_fill","fees","funding","net","risk_usdt","exit_ref","authorized","exit"])
def test_independent_reconciliation_detects_alteration(field):
    from quant_terminal.discovery.adaptive.economy import simulate
    from quant_terminal.discovery.adaptive.audit import reconcile
    p = fixture()
    pred = predicted(p,{98:40})
    r = simulate(p,96,144,pred,BASE,"base")
    r["trades"][0][field] = 5
    with pytest.raises(ArithmeticError):
        reconcile(p,96,144,pred,BASE,"base",r)


@pytest.mark.parametrize("change",[{"step":2},{"step":4,"horizon":4},{"risk_bp":100},
                                  {"gross_bp":9800},{"exit":"future"},{"threshold":-1}])
def test_no_unregistered_execution(change):
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture()
    with pytest.raises(ValueError):
        simulate(p,96,144,predicted(p,{96:35}),BASE|change,"base")


def test_future_extreme_cannot_change_prior_orders_or_funding():
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture()
    pred = predicted(p,{96:30,100:-40,104:30})
    baseline = simulate(p,96,144,pred,BASE,"base")
    m = p.markets[0]
    bars = m.candles[:107]+tuple(replace(b,open=D(61),low=D(61)) for b in m.candles[107:])
    p.markets = (replace(m,candles=bars),)
    changed = simulate(p,96,144,pred,BASE,"base")
    assert baseline["trades"][:2] == changed["trades"][:2]
    assert baseline["decisions"][:10] == changed["decisions"][:10]
    assert baseline["curve"][:12] == changed["curve"][:12]
    assert baseline["trades"][2]["net"] != changed["trades"][2]["net"]


def test_price_and_mark_need_not_match_or_predict_current_liquidity():
    from quant_terminal.discovery.adaptive.economy import simulate
    p = fixture()
    bars = list(p.markets[0].candles)
    bars[96] = replace(bars[96],quote_asset_volume=D("1999999"))
    bars[99] = replace(bars[99],quote_asset_volume=D(1))
    p.markets = (replace(p.markets[0], candles=tuple(bars)),)
    p.marks = (tuple(replace(b,open=D(101),high=D(101),close=D(101)) for b in p.marks[0]),)
    r = simulate(p,96,144,predicted(p,{96:40,97:40}),BASE,"base")
    assert r["decisions"][0] == "liquidez"
    t, = r["trades"]
    assert D(t["qty"]) == D("7.61614623")
    assert D(t["entry_ref"]) == 100 and r["curve"][4][1] > 10000


def test_4h_last_label_and_late_fill_must_remain_inside(series):
    from quant_terminal.discovery.adaptive.economy import simulate
    p = panel.assemble(c.experiment({"source":"fictitious", "seed":28980}),series)
    rule = BASE|{"step":4,"horizon":24}
    pred = np.full((2,5),50.)
    normal = simulate(p,96,130,pred,rule,"base")
    late = simulate(p,96,130,pred,rule,"delay")
    assert len(normal["decisions"]) == 10
    assert len(late["decisions"]) == 5
    assert all(t["entry"] == (T+101*H).timestamp() for t in normal["trades"])
    assert all(t["entry"] == (T+102*H).timestamp() for t in late["trades"])
    with pytest.raises(ValueError):
        simulate(p,96,130,pred,rule,"maker")
