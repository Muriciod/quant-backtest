from datetime import timedelta
import pytest
from quant_backtest.binance_vision import Archive
from test_historical import day, FakeVision, series
from quant_backtest.regimes import classify, attribute
from quant_backtest.engine import run_backtest
from quant_backtest.strategies import BuyAndHold
from quant_backtest.execution import ExecutionCosts
from test_library import market
from quant_backtest.regimes import daily_labels


def test_current_day_cannot_influence_label_or_rewrite_past():
    first = [100+i//24 for i in range(22*24)]
    changed = first[:-24] + [2]*24 + [300]*24
    assert daily_labels(market(first)) == daily_labels(market(changed))[:22]


def test_rejects_partial_days_gaps_and_holdout():
    from dataclasses import replace
    from datetime import UTC, datetime
    m = market([10]*24)
    with pytest.raises(ValueError):
        daily_labels(market([10]*23))
    with pytest.raises(ValueError):
        daily_labels(market([10]*48, datetime(2024, 12, 31, tzinfo=UTC)))
    with pytest.raises(ValueError):
        daily_labels(replace(m, candles=m.candles[:-1]+(m.candles[0],)))


def test_realized_trades_belong_to_exit_day_and_pnl_is_marked_daily():
    from quant_backtest.strategies import Signal

    class Timed:
        def on_close(self, candle, account):
            hour = (candle.timestamp.day-1)*24+candle.timestamp.hour
            return {0: Signal.ENTER, 23: Signal.EXIT, 24: Signal.ENTER, 40: Signal.EXIT}.get(hour, Signal.HOLD)

    result = run_backtest(market([100]*2 + [110]*22 + [120, 100] + [90]*22), Timed(),
                          initial_cash=1000, order_notional=500)
    rows, _ = attribute(result, [("bull","low","other"), ("bear","high","other")])
    trend = {r["regime"]: r for r in rows if r["axis"]=="trend"}
    assert trend["bull"]["trades"] == 0 and trend["bull"]["pnl"] == 50
    assert trend["bear"]["trades"] == 2 and trend["bear"]["pnl"] == 0
    assert trend["bear"]["profit_factor"] == 2


def test_archive_grid_quarantines_shifted_sequence(tmp_path, monkeypatch):
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/"research"))
    from catalog_041 import inspect_grid
    a = Archive("BTCUSDT", "1d", day("2018-02-01"), "monthly")
    api = FakeVision()
    rows = series("2018-02-01", "2018-03-01", units=1000)
    t, tail = rows[1].split(",",1)
    rows[1] = f"{int(t)+1},{tail}"
    api.add(a, rows)
    issues = list(inspect_grid(a,api(a.url)))
    assert [r[0] for r in issues] == ["misaligned_open", "missing_open"]
    assert issues[1][1].startswith("2018-02-02")
    assert issues[1][2].startswith("2018-02-03")


@pytest.mark.parametrize("price,trend", [(111, "bull"), (110, "sideways"), (90, "sideways"), (89, "bear")])
def test_no_leakage_and_boundary(price, trend):
    prices = [100]*20 + [price]
    labels = classify(prices+[10, 500])
    assert labels[:21] == [("warmup",)*3]*21
    assert labels[21][0] == trend
    assert labels[:22] == classify(prices+[900])


def test_long_bull_and_volatility_are_not_backdated():
    labels = classify([100+i for i in range(34)])
    assert labels[29] == ("bull", "low", "other")
    assert labels[30] == ("bull", "low", "long_bull")
    assert classify([100, 140]*11)[-1][1] == "high"


def test_accounting_across_regimes_and_no_artificial_drawdown():
    m = market([x for p in [100,80,90,70] for x in [p]*24])
    result = run_backtest(m, BuyAndHold(), initial_cash=1000, order_notional=500,
                          costs=ExecutionCosts(10,12,5))
    labels = [(k, "low", "other") for k in ["bull","bear","bull","bear"]]
    rows, episodes = attribute(result, labels)
    trend = [r for r in rows if r["axis"]=="trend"]
    assert sum(r["net_return"] for r in trend) == pytest.approx(float(result.equity[-1].equity/1000-1))
    assert sum(r["costs"] for r in trend) == pytest.approx(float(result.orders[0].fill.slippage)+.5)
    assert len([e for e in episodes if e["axis"]=="trend"]) == 4
    assert next(r for r in trend if r["regime"]=="bear")["max_drawdown"] < .12
    with pytest.raises(ValueError):
        attribute(result, labels[1:])


def test_corrupt_open_rejected_only_inside_slice():
    a = Archive("BTCUSDT", "1h", day("2018-02-01"), "monthly")
    api = FakeVision()
    rows = series("2018-02-01", "2018-02-03", units=1000, step=timedelta(hours=1))
    a0, tail = rows[0].split(",", 1)
    rows[0] = f"{int(a0)+10},{tail}"
    api.add(a, rows)
    assert len(list(a.rows(api(a.url), day("2018-02-02"), day("2018-02-03")))) == 24
    with pytest.raises(ValueError, match="desalineada"):
        list(a.rows(api(a.url), day("2018-02-01"), day("2018-02-02")))
