"""Cuentas independientes, en USDT ficticios, sin lecturas de mercado."""
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D, localcontext

import pytest

from quant_backtest.data import Candle
from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_terminal.agent.execution import (
    Settings, RiskManager, PaperExecutionEngine, VirtualPortfolio, PositionManager,
)
from quant_terminal.agent.market import MINUTE, START, Opening


def opening(asset="BTC", price=100, depth=5000, spread=0, at=START):
    return Opening(asset, at, D(price), D(spread), D(depth))


def settings(**values):
    return Settings.parse(dict(fee=0, slippage=0, spread=0, size=10, stop=100, target=200,
                               risk=1, duration=10) | values)


@pytest.mark.parametrize(("key", "value"), [
    ("capital", 0), ("capital", True), ("capital", "10.5"), ("risk", float("nan")),
    ("exposure", 101), ("size", -1), ("duration", 0), ("positions", 1.5),
    ("correlated", -1), ("daily", 0), ("drawdown", 101), ("concentration", 0),
    ("errors", 0), ("latency", -1), ("slippage", float("inf")), ("fee", -1),
    ("seed", True), ("mode", "paper"), ("model", "GPT"), ("path", "secret.csv"),
])
def test_no_invalid_or_unknown_settings(key, value):
    with pytest.raises(ValueError):
        Settings.parse({key: value})


def test_demo_parameters_are_complete_and_can_be_replayed():
    s = Settings.parse({})
    assert s.capital == 10000
    assert Settings.parse(s.export()) == s


@pytest.mark.parametrize(("side", "stop", "target"), [(1, 99, 102), (-1, 101, 98)])
def test_estimate_uses_signed_exits_and_does_not_predict_expectancy(side, stop, target):
    e = PaperExecutionEngine(settings()).estimate(opening(), side, D(1000))
    assert (e["stop"], e["target"], e["risk"], e["potential"]) == (stop, target, 10, 20)
    assert (e["break_even"], e["net_rr"], e["expected"]) == (100, 2, None)
    assert e["quantity"] == side*10


def test_economic_preview_reconciles_explicit_costs_and_break_even():
    e = PaperExecutionEngine(settings(spread=10, slippage=5, fee=10)).estimate(opening(spread=10), 1, D(1000))
    assert e["entry"] == D("100.10") and e["exit"] == D("101.898")
    assert e["entry_fee"] == D("1.001") and e["exit_fee"] == D("1.01898")
    assert e["risk"] == D("13.98001")
    assert e["potential"] == D("15.96002")
    assert e["break_even"].quantize(D(".0001")) == D("100.4008")
    assert e["spread"] == e["slippage"] == D("1.01")


@pytest.mark.parametrize(("side", "net", "fees"), [(1, "95.8001", "2.0999"), (-1, "-104.2001", "2.1001")])
def test_closed_and_open_pnl_both_sides(side, net, fees):
    with localcontext(ACCOUNTING_CONTEXT):
        cfg = settings(spread=10, slippage=5, fee=10)
        acct = VirtualPortfolio(cfg)
        broker = PaperExecutionEngine(cfg)
        op = opening(spread=10)
        est = broker.estimate(op, side, D(1000))
        trade = broker.enter(op, est, "abc", "Prueba", 2)
        acct.positions["BTC"] = trade
        trade.mark = D(110)
        snap = acct.snapshot()
        assert snap["gross"] == 100*side and snap["realized"] == 0
        assert snap["unrealized"] == 100*side - 1 - est["entry_fee"]
        assert snap["equity"] == 10000 + snap["unrealized"]
        closed = acct.exit("BTC", START+MINUTE, D(110), "stop")
        assert closed["fees"] == D(fees) and closed["net"] == D(net)
        assert closed["spread"] == closed["slippage"] == D("1.05")
        assert closed["entry_reason"] == "Prueba" and closed["signal"] == 2
        final = acct.snapshot()
        assert final["closed"] == 1 and not acct.positions
        assert final["equity"] == 10000+D(net) == final["available"]
        assert final["gross"]-final["costs"] == final["realized"] == D(net)
        assert final["unrealized"] == 0


def position(side=1, cfg=None, op=None):
    broker = PaperExecutionEngine(cfg or settings())
    op = op or opening()
    return broker.enter(op, broker.estimate(op, side, D(1000)), "abc", "Prueba", 1)


@pytest.mark.parametrize(("side", "o", "h", "l", "price", "reason"), [
    (1, 100, 101, 98, 99, "stop"), (1, 100, 103, 100, 102, "target"),
    (1, 96, 105, 94, 96, "gap"), (1, 104, 105, 98, 102, "target_gap"),
    (1, 100, 104, 98, 99, "ambiguous"), (-1, 100, 104, 96, 101, "ambiguous"),
    (-1, 100, 102, 99, 101, "stop"), (-1, 100, 100, 97, 98, "target"),
    (-1, 105, 106, 96, 105, "gap"), (-1, 95, 105, 94, 98, "target_gap"),
])
def test_market_triggers_adverse_when_ambiguous(side, o, h, l, price, reason):
    b = Candle(START, D(o), D(h), D(l), D(100), D(10))
    assert PositionManager.trigger(position(side), b) == (D(price), reason)


def test_funding_and_expiry_reconciled_at_same_boundary():
    op = opening(at=START+timedelta(hours=7, minutes=59))
    cfg = settings(duration=1)
    acct = VirtualPortfolio(cfg)
    p = position(1, cfg, op)
    assert p.estimate["funding"] == D("-.1") and p.estimate["risk"] == D("10.1")
    acct.positions["BTC"] = p
    at = op.time + MINUTE
    assert p.fund(at) == D("-.1")
    closed = acct.exit("BTC", at, D(100), "time")
    assert closed["duration"] == 1 and closed["net"] == D("-.1")
    assert acct.snapshot()["funding"] == D("-.1") and acct.snapshot()["costs"] == D(".1")


@pytest.mark.parametrize(("changes", "code"), [
    ({"risk": .05}, "risk"), ({"exposure": 5}, "exposure"), ({"concentration": 5}, "concentration"),
    ({"correlated": 5}, "correlated"), ({"daily": .05}, "daily"), ({"drawdown": .05}, "drawdown"),
    ({"fee": 100}, "costs"),
])
def test_risk_is_mandatory_and_independent(changes, code):
    cfg = settings(**changes)
    acct = VirtualPortfolio(cfg)
    broker = PaperExecutionEngine(cfg)
    est = broker.estimate(opening(), 1, D(1000))
    assert RiskManager(cfg).reject(acct, opening(), est) == code


def test_block_insufficient_liquidity_averaging_and_excess_positions():
    cfg = settings(positions=1)
    risk, broker, account = RiskManager(cfg), PaperExecutionEngine(cfg), VirtualPortfolio(cfg)
    est = broker.estimate(opening(), 1, D(1000))
    assert risk.reject(account, opening(depth=100), est) == "liquidity"
    assert risk.reject(account, opening(), est) is None
    account.positions["BTC"] = position()
    assert risk.reject(account, opening(), est) == "duplicate"
    assert risk.reject(account, opening("ETH"), est) == "positions"


def test_correlation_counts_existing_exposure_in_the_same_direction():
    cfg = settings(correlated=16)
    acct = VirtualPortfolio(cfg)
    acct.positions["BTC"] = position()
    broker = PaperExecutionEngine(cfg)
    risk = RiskManager(cfg)
    for side, outcome in [(1, "correlated"), (-1, None)]:
        op = opening("ETH")
        assert risk.reject(acct, op, broker.estimate(op, side, D(1000))) == outcome


def test_short_fill_cannot_borrow_the_spread_from_the_remaining_balance():
    cfg = settings(size=49.98, exposure=100, correlated=100, concentration=100, slippage=5, spread=10)
    risk, broker, account = RiskManager(cfg), PaperExecutionEngine(cfg), VirtualPortfolio(cfg)
    btc, eth = (opening(a, spread=10, depth=8000) for a in ("BTC", "ETH"))
    first = broker.estimate(btc, -1, D(4998))
    assert risk.reject(account, btc, first) is None
    account.positions["BTC"] = broker.enter(btc, first, "BTC-1", "Prueba", 1)
    before = account.snapshot()
    second = broker.estimate(eth, -1, before["equity"]*cfg.size/100)
    assert before["available"] == D("4997.002") > second["amount"]
    assert before["available"]-second["amount"]*D("1.001") == D("-3.4955015996")
    assert risk.reject(account, eth, second) == "exposure"
    assert risk.reject(account, eth, broker.estimate(eth, -1, D(4990))) is None
    assert before == account.snapshot()


@pytest.mark.parametrize("limit", ["concentration", "exposure", "correlated"])
@pytest.mark.parametrize("side", [1, -1])
def test_limit_at_entry_uses_equity_after_commission_on_either_side(limit, side):
    for fee, outcome in [(0, None), (10, limit)]:
        cfg = settings(fee=fee, **{limit: 10})
        est = PaperExecutionEngine(cfg).estimate(opening(), side, D(1000))
        assert RiskManager(cfg).reject(VirtualPortfolio(cfg), opening(), est) == outcome


def test_daily_loss_counts_open_losses_and_rolls_without_erasing_drawdown():
    acct = VirtualPortfolio(settings(daily=.5))
    acct.positions["BTC"] = position()
    acct.positions["BTC"].mark = D(93)
    acct.record(START + MINUTE)
    assert acct.snapshot()["daily_loss"] == D(".007")
    assert acct.snapshot()["drawdown"] == D(".007")
    acct.record(START+timedelta(days=1))
    assert acct.snapshot()["daily_loss"] == 0 and acct.snapshot()["drawdown"] == D(".007")


@pytest.mark.parametrize("invalid", [0, 2, True, "1", None])
def test_invalid_direction_cannot_become_a_short(invalid):
    with pytest.raises(ValueError):
        PaperExecutionEngine(settings()).estimate(opening(), invalid, D(1000))


def test_no_foreign_or_reserved_execution():
    broker = PaperExecutionEngine(settings())
    for op in (replace(opening(), source="public"), opening(at=START.replace(year=2025))):
        with pytest.raises(ValueError):
            broker.estimate(op, 1, D(1000))
