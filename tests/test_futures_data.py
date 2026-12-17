"""El último dato de entrenamiento siempre precede al primer instante de validación."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import numpy as np
import pytest

from quant_terminal.discovery.data import labels
from quant_terminal.discovery.futures.contract import experiment, windows
from quant_terminal.discovery.futures.panel import assemble, features, prepare, synthetic


@pytest.mark.parametrize("option", [
    {"year": 2025}, {"months": ["2024-01"]}, {"assets": ["BTC", "ETH", "OI"]},
    {"source": "real"}, {"phase": "C"}, {"path": "../2025"}, {"scenario": "live"},
    {"seed": True}, {"seed": -1}, {"seed": 2**31}, {"interval": "1m"}, {"assets": ["BTC", "BTC"]},
    {"models": ["logit"]}, {"features": ["funding"]}, {"horizon": 8}, {"trials": 1},
])
def test_closed_synthetic_contract(option):
    with pytest.raises(ValueError):
        experiment({"source": "perpetual"} | option)


@pytest.mark.parametrize("design,starts,stop", [
    ("full", [8760, 11640, 14592], 17520),
    ("short", [4440, 5880, 7320], 8760),
    ("synthetic", [744, 936, 1128], 1320),
])
def test_synchronized_cuts(design, starts, stop):
    cuts = [windows(design, i) for i in range(3)]
    assert [outer[0] for _, _, outer in cuts] == starts
    assert [outer[1] for _, _, outer in cuts] == starts[1:]+[stop]
    for first, second, outer in cuts:
        assert first[1] == second[0] and second[1] == outer[0]
        assert first[1]-first[0] == second[1]-second[0] == (192 if design == "synthetic" else 1080)
    with pytest.raises(ValueError):
        windows(design, 3)


def test_purge_and_variables_survive_future_replacement():
    p = prepare({"source": "perpetual", "seed": 27998}, None)
    bars = p.markets[0].candles
    observed = labels(p, 24, 360)
    assert observed.shape == (330, 2)
    assert observed[-1, 0] == pytest.approx(float(10000*(bars[359].open/bars[355].open-1)))
    assert p.clock[329][-1] < int(bars[360].timestamp.timestamp()) == p.clock[330][-1]
    assert p.clock[0] == [946774800, 946778400, 946792800]
    changed = replace(p.markets[0], candles=bars[:360]+tuple(replace(b, open=b.open*3, close=b.close*2)
                                                           for b in bars[360:]))
    markets = (changed, *p.markets[1:])
    np.testing.assert_array_equal(features(markets, p.marks)[:360], p.x[:360])
    np.testing.assert_array_equal(labels(replace(p, markets=markets), 24, 360), observed)
    x = p.x[24, 0]
    assert x[2] == abs(x[0])
    assert x[3] == pytest.approx(float(10000*(bars[24].high-bars[24].low)/bars[24].close))
    assert x[5] == pytest.approx(float(24*bars[24].quote_asset_volume/sum(b.quote_asset_volume for b in bars[:24])))
    assert p.x[30, 0, 6] == pytest.approx(5, abs=1e-9)


@pytest.mark.parametrize("problem", ["truncated", "hour", "duplicate", "mark", "funding", "rate", "offset", "zero"])
def test_panel_refuses_mixed_or_missing_observations(problem):
    config = experiment({"source": "perpetual"})
    series = list(synthetic(config))
    m, marks, payments = series[0]
    first = m.candles[0]
    if problem == "truncated":
        m = replace(m, candles=m.candles[:-1])
    if problem == "hour":
        m = replace(m, candles=(replace(first, timestamp=datetime(2025, 1, 1, tzinfo=UTC)),)+m.candles[1:])
    if problem == "duplicate":
        m = replace(m, candles=(first,)+m.candles[:-1])
    if problem == "mark":
        marks = marks[1:]
    if problem == "funding":
        del payments[8]
    if problem == "rate":
        payments[8] = replace(payments[8], rate=D("NaN"))
    if problem == "offset":
        payments[8] = replace(payments[8], at=payments[8].at+timedelta(minutes=1))
    if problem == "zero":
        m = replace(m, candles=(replace(first, quote_asset_volume=D(0)),)+m.candles[1:])
    with pytest.raises(ValueError):
        assemble(config, [(m, marks, payments), *series[1:]])


def test_order_of_inputs_is_irrelevant_and_no_duplicates():
    cfg = experiment({"source": "perpetual", "assets": ["LINK", "ETH", "BTC"]})
    series = list(synthetic(cfg))
    a, b = assemble(cfg, series), assemble(cfg, reversed(series))
    assert a.hashes == b.hashes
    np.testing.assert_array_equal(a.x, b.x)
    with pytest.raises(ValueError):
        assemble(cfg, [series[0], series[0], series[2]])
