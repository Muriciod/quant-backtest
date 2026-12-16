"""Pruebas causales sin red, archivos de mercado ni estrategias históricas."""
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from quant_backtest.data import Candle
from quant_terminal.agent.market import (
    ASSETS, MINUTE, START, FeatureEngine, MarketDataProvider, MarketScanner, Quote, observe,
)
from quant_terminal.agent.models import Breakout, Logistic, fit_model
from quant_terminal.monitor import Monitor, _summary


def quote(index, close="100", *, high="101", low="99", volume="2"):
    ts = START + MINUTE * index
    bar = Candle(ts, D(100), D(high), D(low), D(close), D(volume))
    return Quote("BTC", bar, D(2), D(5000), ts + MINUTE)


@pytest.mark.parametrize("case", ["bull", "bear", "range", "volatile", "mixed", "quiet"])
def test_provider_has_five_reproducible_markets(case):
    a, b = MarketDataProvider(61, case), MarketDataProvider(61, case)
    scanner = MarketScanner()
    for i in range(25):
        batch = a.next()
        assert batch == b.next() and tuple(batch) == ASSETS
        assert scanner.update(batch, START + MINUTE * (i+1))["LINK"].quality == "ok"
    assert batch["BTC"].bar.timestamp == START + 24 * MINUTE
    assert batch["ETH"].bar.close != batch["BTC"].bar.close


def test_same_seed_separate_scenario_and_stream():
    assert MarketDataProvider(26, "bull").next() != MarketDataProvider(26, "bear").next()
    assert MarketDataProvider(26, "mixed").next() != MarketDataProvider(27, "mixed").next()


@pytest.mark.parametrize("issue", ["future", "late", "missing", "nan", "ohlc", "asset", "source",
                                  "volume", "depth", "spread", "year", "incomplete", "timezone"])
def test_bad_batch_rejected_atomically(issue):
    scanner = MarketScanner()
    rows = MarketDataProvider(1, "mixed").next()
    last = rows["LINK"]
    valid = rows.copy()
    end = START + MINUTE
    if issue == "missing":
        rows.pop("LINK")
    elif issue == "year":
        end = datetime(2025, 2, 1, tzinfo=UTC)
        rows = {s: replace(q, bar=replace(q.bar, timestamp=end-MINUTE), available=end)
                for s, q in rows.items()}
    else:
        changes = {"future": {"available": end + MINUTE}, "late": {"available": end - MINUTE},
                   "nan": {"bar": replace(last.bar, low=D("NaN"))},
                   "ohlc": {"bar": replace(last.bar, high=D(0))},
                   "asset": {"asset": "BTC"}, "source": {"source": "public"},
                   "volume": {"bar": replace(last.bar, volume=D(-1))}, "depth": {"liquidity": None},
                   "spread": {"spread": D(-1)}, "incomplete": {"bar": replace(last.bar, close=None)},
                   "timezone": {"bar": replace(last.bar, timestamp=START.replace(tzinfo=None))}}
        rows["LINK"] = replace(last, **changes[issue])
    with pytest.raises(ValueError):
        scanner.update(rows, end)
    assert scanner.update(valid, START+MINUTE)["BTC"].values["ema"] is None
    with pytest.raises(ValueError):
        scanner.update(valid, START+MINUTE)


def test_utc_frames_confirm_only_at_close_and_preserve_prefix():
    engine = FeatureEngine()
    for i in range(4):
        prior = engine.update(quote(i))
    assert prior.frames["5m"]["confirmed"] is None
    assert prior.frames["5m"]["pending"] == 4
    fifth = engine.update(quote(4, "101"))
    assert fifth.frames["5m"]["confirmed"]["c"] == 101
    assert fifth.frames["5m"]["confirmed"]["v"] == 10
    later = engine.update(quote(5, "130", high="131"))
    assert later.frames["5m"]["confirmed"] == fifth.frames["5m"]["confirmed"]
    assert prior.frames["5m"]["confirmed"] is None
    for i in range(6, 1440):
        ctx = engine.update(quote(i))
    assert all(f["pending"] == 0 for f in ctx.frames.values())
    assert ctx.frames["1d"]["confirmed"]["h"] == 131
    assert ctx.frames["1d"]["confirmed"]["v"] == 2880
    assert ctx.values["ema"] and ctx.values["atr"] == 2 and ctx.values["relative"] == 1


def test_descriptive_observations_carry_source_units_and_missing_values():
    ctx = FeatureEngine().update(quote(0))
    data = ctx.describe()
    for key, item in data.items():
        assert item["source"] and item["unit"] and item["time"] <= item["available"]
        assert item["valid"] == (ctx.values[key] is not None)
        assert item["quality"] == ("ok" if item["valid"] else "missing")
    assert data["vwap"]["value"] == 100
    assert data["delta"]["value"] is None and data["oi"]["value"] is None


@pytest.mark.parametrize(("last", "expected"), [("103", "ENTER_LONG"), ("97", "ENTER_SHORT"), ("100", "WAIT")])
def test_rule_uses_previous_channel_excluding_current_high_low(last, expected):
    engine, model = FeatureEngine(), Breakout()
    for i in range(20):
        assert model.decide(engine.update(quote(i))).action in ("WAIT", "WATCH")
    ctx = engine.update(quote(20, last, high="105", low="95"))
    proposal = model.decide(ctx)
    assert proposal.action == expected and proposal.prediction is None
    assert ctx.values["upper"] == 101 and ctx.values["lower"] == 99


def test_frozen_logistic_model_identifies_event_inputs_and_independent_assessment():
    model = Logistic()
    fit = fit_model()
    assert len(set(fit["streams"])) == 3
    assert 0 < fit["brier"] < 1 and sum(b["n"] for b in fit["bins"]) == fit["evaluated"]
    e = FeatureEngine()
    for i in range(22):
        ctx = e.update(quote(i, "101" if i % 2 else "100"))
    before = model.decide(ctx)
    pred = before.prediction
    assert pred["model"] == model.name and pred["version"] == model.version
    assert pred["scope"] == "synthetic" and pred["event"] == "close[t+1] > close[t]"
    assert 0 < pred["probability"] < 1 and set(pred["inputs"]) == {"change", "momentum"}
    model.decide(e.update(quote(22, "85", low="83")))
    assert model.decide(ctx) == before
    with pytest.raises(ValueError):
        model.decide(replace(ctx, source="public"))
    with pytest.raises(ValueError):
        Breakout().decide(replace(ctx, quality="stale"))


def public_snapshot():
    us = int(datetime(2026, 12, 1, tzinfo=UTC).timestamp()*1_000_000)
    status = {"updated_us": us, "clock": {"received_us": us-100, "ok": True},
              "assets": {"BTCUSDT": {"synchronized": True, "routes": ["public", "market"],
                                       "latest": {"snapshot": us-500, "depthUpdate": us-5,
                                                  "openInterest": us-200, "markPriceUpdate": us-50}}}}
    row = dict(cut=us, oi=15, cvd=8, buy=4, sell=1, prints=[[100, 3, 1], [101, 1, 0]],
               mark=100.2, rate=.0001, mark_us=us-50,
               book=dict(local=us-5, exchange=us-105, bid=99.99, ask=100.01, spread=2,
                         obi=.5, depth=[[3, 1]]*3, peaks=[[99.99, 3, .01, 4], None]))
    return dict(_summary(status, {"BTCUSDT": row}), state="running")


def test_observer_keeps_l2_and_trades_distinct_and_never_fills_uncovered_symbols():
    snapshot = public_snapshot()
    rows = observe(snapshot)
    assert list(rows) == list(ASSETS)
    assert rows["BTC"]["quality"] == "ok" and rows["ETH"]["quality"] != "ok"
    data = rows["BTC"]["features"]
    assert data["price"]["value"] == 100 and data["poc"]["value"] == 100
    assert data["delta"]["value"] == 3 and data["obi"]["value"] == .5
    assert data["oi"]["value"] == 15 and data["mark"]["value"] == 100.2
    assert data["funding"]["value"] == .0001
    assert all(rows[s]["quality"] == "unsupported" for s in ("NEAR", "AVAX", "LINK"))
    assert all("account" not in row for row in rows.values())


@pytest.mark.parametrize("issue", ["stale", "offline", "clock", "desync", "year", "crossed"])
def test_observer_fails_closed(issue):
    s = public_snapshot()
    btc = s["assets"][0]
    if issue == "stale":
        s["stale"] = True
    elif issue == "offline":
        s["state"] = "stopped"
    elif issue == "year":
        btc["cut"] = int(datetime(2025, 3, 1, tzinfo=UTC).timestamp()*1_000_000)
    elif issue == "clock":
        s["clock_ok"] = None
    elif issue == "desync":
        btc["synced"] = False
    else:
        btc["ask"] = 80
    row = observe(s)["BTC"]
    assert row["quality"] != "ok"
    assert row["features"]["price"]["value"] is None


def test_direct_feature_engine_refuses_foreign_or_open_candle():
    engine = FeatureEngine()
    with pytest.raises(ValueError):
        engine.update(replace(quote(0), source="public"))
    with pytest.raises(ValueError):
        engine.update(replace(quote(0), available=START))
    assert engine.update(quote(0)).values["price"] == 100


def test_future_or_reserved_public_times_do_not_cross_clock_boundary():
    s = public_snapshot()
    btc = s["assets"][0]
    btc.update(exchange_us=btc["cut"]+1)
    assert observe(s)["BTC"]["features"]["price"]["value"] is None
    s = public_snapshot()
    s["assets"][0]["mark_exchange_us"] = int(datetime(2025, 7, 1, tzinfo=UTC).timestamp()*1_000_000)
    assert observe(s)["BTC"]["features"]["mark"]["value"] is None


@pytest.mark.parametrize("age", [2_000_001, 8_000_000])
def test_fresh_local_receipt_does_not_rescue_a_delayed_exchange_book(age):
    snapshot = public_snapshot()
    btc = snapshot["assets"][0]
    btc.update(local_us=btc["cut"]-500, exchange_us=btc["cut"]-age)
    row = observe(snapshot)["BTC"]
    assert row["quality"] == "stale" and not row["prints"]
    assert all(not v["valid"] and v["value"] is None for v in row["features"].values())


def test_monitor_expires_exchange_time_even_while_local_updates_are_recent(monkeypatch):
    monitor = Monitor()
    snapshot = public_snapshot()
    at = snapshot["updated_us"]
    btc = snapshot["assets"][0]
    btc["exchange_us"] = at-2_000_000
    monitor._status.update(snapshot)
    monitor._started = 0
    monkeypatch.setattr("quant_terminal.monitor.live.now", lambda: at)
    assert observe(monitor.status())["BTC"]["features"]["price"]["valid"]
    monkeypatch.setattr("quant_terminal.monitor.live.now", lambda: at+1)
    status = monitor.status()
    btc = status["assets"][0]
    assert not btc["synced"] and not btc["bilateral"]
    assert btc["bid"] is None and btc["ask"] is None and btc["depth"] is None
    assert observe(status)["BTC"]["quality"] == "stale"


def test_observer_ages_indicative_rate_and_oi_at_display_not_at_last_collection():
    snapshot = public_snapshot()
    at = snapshot["updated_us"]
    btc = snapshot["assets"][0]
    btc.update(mark_us=at-100_000, mark_exchange_us=at-1_900_000)
    btc["latest"]["openInterest"] = at-89_900_000
    snapshot["checked_us"] = at+100_000
    data = observe(snapshot)["BTC"]["features"]
    assert all(data[key]["valid"] for key in ("price", "mark", "funding", "oi"))
    snapshot["checked_us"] += 1
    data = observe(snapshot)["BTC"]["features"]
    assert data["price"]["valid"]
    assert all(not data[key]["valid"] for key in ("mark", "funding", "oi"))


def test_clock_rollback_between_publication_and_display_invalidates_the_cut(monkeypatch):
    monitor = Monitor()
    snapshot = public_snapshot()
    monitor._status.update(snapshot)
    monitor._started = 0
    monkeypatch.setattr("quant_terminal.monitor.live.now", lambda: snapshot["updated_us"]-1)
    status = monitor.status()
    row = observe(status)["BTC"]
    assert status["clock_ok"] is not True and row["quality"] != "ok"
    assert not row["prints"] and not any(v["valid"] for v in row["features"].values())


def test_altering_the_next_bar_does_not_rewrite_the_decision_or_frames():
    engine = FeatureEngine()
    for i in range(20):
        engine.update(quote(i))
    ctx = engine.update(quote(20, "104", high="105"))
    proposal = Breakout().decide(ctx)
    engine.update(quote(21, "50", low="49"))
    assert Breakout().decide(ctx) == proposal and proposal.action == "ENTER_LONG"
    assert ctx.frames["1m"]["confirmed"]["c"] == 104


@pytest.mark.parametrize("change", [
    dict(depth=[]), dict(depth=[None]), dict(depth=[[1, 1], [None, 3]]),
    dict(depth=[[1, 1], [2, -7]]), dict(obi=1.2), dict(spread=-4),
])
def test_observer_refuses_malformed_book_even_when_flagged_as_bilateral(change):
    snapshot = public_snapshot()
    snapshot["assets"][0].update(change)
    row = observe(snapshot)["BTC"]
    assert row["quality"] == "incomplete"
    assert not row["features"]["price"]["valid"] and not row["prints"]


def test_future_mark_and_inconsistent_execution_flow_are_not_presented_as_valid():
    snapshot = public_snapshot()
    btc = snapshot["assets"][0]
    btc["mark_exchange_us"] = btc["mark_us"]+5
    btc["prints"] = [[100, 3, 1]]
    data = observe(snapshot)["BTC"]
    for key in ("mark", "funding", "poc", "delta", "pressure"):
        assert not data["features"][key]["valid"]
    assert data["features"]["price"]["valid"]
    assert not data["prints"]
