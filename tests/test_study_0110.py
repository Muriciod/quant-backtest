from datetime import timedelta
from decimal import Decimal

import pandas as pd

from quant_backtest.data import Candle
from research import study_0110 as study, um


def test_historical_percentile_uses_midrank_and_preserves_flat_history():
    past = [Decimal(1), Decimal(2), Decimal(2), Decimal(3)]
    z, percentile = study.historical_magnitude(past, Decimal(2))
    assert z == 0
    assert percentile == Decimal("0.5")
    assert study.historical_magnitude([Decimal(1)] * 90, Decimal(2)) == (None, Decimal(1))


def test_observations_take_features_before_entry_and_cross_only_known_payment():
    slot = um.START + 24 * um.H
    bars = {}
    for i in range(-24, 26):
        time = slot + i * um.H
        price = Decimal(100 + i)
        bars[time] = Candle(time, price, price, price, price, Decimal(2))
    data = dict(klines=bars, markPriceKlines=bars, indexPriceKlines=bars)
    rate = Decimal("0.0002")
    paid = {slot: (slot, rate, None), slot + 8 * um.H: (slot + 8 * um.H, rate, Decimal(108))}
    observations = study.observe("BTCUSDT", data, paid, [Decimal("0.0001")] * 90, {slot: Decimal(1)})
    row = next(observations)
    assert row["magnitude_bps"] == 2 and row["magnitude_percentile"] == 1
    assert row["relative_volume"] == 1 and row["basis_bps"] == 0
    assert row["payment_mark"] is None and row["next_mark"] == 108
    assert row["entry_open"] == 101 and row["exit_8h_open"] == 109
    altered = slot + um.H
    bars[altered] = Candle(altered, Decimal(102), Decimal(600), Decimal(102), Decimal(600), Decimal(900))
    second = next(study.observe("BTCUSDT", data, paid, [Decimal("0.0001")] * 90, {}))
    for feature in study.VARIABLES[:-1]:
        assert second[feature] == row[feature]
    assert second["return_8h"] != row["return_8h"]


def test_last_origin_keeps_4h_and_excludes_2025_openings():
    slot = um.END - 8 * um.H
    bars = {slot + h * um.H: Candle(slot + h * um.H, *([Decimal(100)] * 5)) for h in (0, 1, 5)}
    data = dict(klines=bars, markPriceKlines=bars, indexPriceKlines=bars)
    row, = study.observe("BTCUSDT", data, {slot: (slot, Decimal(0), None)}, (), {})
    assert row["return_4h"] == 0
    assert row["return_8h"] is row["return_24h"] is None


def test_oos_training_excludes_unfinished_outcome_at_month_boundary():
    boundary = um.START.replace(month=4)
    training = [(float(i), float(2 * i + 3), boundary - timedelta(days=2 + i), 2) for i in range(30)]
    points = training + [(15.0, 10_000.0, boundary - 8 * um.H, 2), (20.0, 43.0, boundary + um.H, 3)]
    frame = pd.DataFrame(points, columns=["x", "y", "entry", "month"]).assign(symbol="ETHUSDT")
    errors = study.prediction_errors(frame, "x", "y", 8).dropna()
    assert errors.index.tolist() == [31]
    assert errors.iloc[0].to_dict() == {"prediction_sq": 0.0, "reference_sq": 121.0}


def test_costs_reconcile_both_sides_including_funding():
    prices = (Decimal(100), Decimal(102), Decimal(".001"), Decimal(101))
    for side, expected in ((1, ("200", "-10.1", "-10.09998", "-4.04", "175.76002")),
                           (-1, ("-200", "10.1", "-10.10002", "-4.04", "-204.04002"))):
        assert study.economics(Decimal(side), *prices) == tuple(map(Decimal, expected))
