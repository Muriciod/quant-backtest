from datetime import UTC, datetime
from decimal import Decimal
import io
import json

import numpy as np
import pytest

from quant_backtest.cli import main
from quant_backtest.strategies import Momentum
from quant_backtest.walk_forward import warm_indicators
from research.inference_040 import analyze_window
from research.summary_040 import evidence
from research.replay_040 import compare_prior, load_checked
from quant_backtest.datasets import DatasetKey
from test_library import market


def test_sizing_and_signal_report_via_cli(example_config, tmp_path):
    config = tmp_path / "strategy.toml"
    config.write_text(example_config.read_text() + '\n[sizing]\nmodel="budget"\nfraction=0.25\n')
    filename = "btc_usdt_sintetico.csv"
    (tmp_path / filename).write_bytes((example_config.parent / filename).read_bytes())
    out = tmp_path / "out"
    assert main([str(config), "--output", str(out)]) == 0
    metrics = json.loads((out / "metrics.json").read_bytes())
    assert metrics["cash_final"] == 7500
    assert metrics["submitted"] == metrics["entry_intents"] == metrics["entry_signals"] == 1
    assert metrics["rejections"] == 0


def test_no_warmup_when_validation_enters_2025():
    train = market([1, 2], datetime(2024, 12, 31, 22, tzinfo=UTC))
    test = market([2, 3], datetime(2025, 1, 1, tzinfo=UTC))
    with pytest.raises(ValueError, match="2025"):
        warm_indicators(Momentum(1), train, test, 2, Decimal(1000))


def test_reserved_market_never_reaches_catalog():
    from datetime import date
    key = DatasetKey("BTC/USDT", "1h", date(2024, 12, 31), date(2025, 1, 2))
    with pytest.raises(ValueError, match="reserva"):
        load_checked(None, key)


def test_historical_audit_stops_on_one_altered_metric():
    row = {"net_return": .001, "average_win": None, "total_fees": 15}
    compare_prior(row, {"net_return": "0.001", "average_win": "", "total_fees": "15"})
    with pytest.raises(ValueError, match="total_fees"):
        compare_prior(row, dict(row, total_fees=14))


def test_walk_forward_fails_before_warmup_on_a_gap_within_test():
    from dataclasses import replace
    train = market([1, 2], datetime(2024, 1, 1, 0, tzinfo=UTC))
    test = market([3, 4, 5], datetime(2024, 1, 1, 2, tzinfo=UTC))
    with pytest.raises(ValueError, match="continuidad"):
        warm_indicators(None, train, replace(test, candles=test.candles[::2]), 2, Decimal(1000))


def test_two_significant_semesters_must_match_symbol_and_frequency():
    import pandas as pd
    data = pd.DataFrame([
        dict(id=ix, start=start, interval="1h", symbol=symbol, block=length,
             p_adjusted=.04, excess=.001, excess_lo=.0001)
        for ix, (start, symbol) in enumerate([("2024-01-01", "BTC/USDT"), ("2024-07-01", "ETH/USDT")])
        for length in (5, 10, 20)
    ])
    assert evidence(data) == 0
    data["symbol"] = "BTC/USDT"
    assert evidence(data) == 1
    data.loc[(data.block == 10) & (data.id == 1), "p_adjusted"] = .06
    assert evidence(data) == 0


def test_joint_max_over_batches_and_simulated_distributions():
    template = dict(variant="original", strategy="ema_crossover", symbol="BTC/USDT", interval="1h",
                    scenario="base", model="fixed", fraction="", start="2024-01-01", end="2024-01-09")
    rows = [dict(template, id=i) for i in range(34)]
    x = np.array([[.01, 0], [-.02, 0], [.01, .01], [.02, .01]] * 2)
    series = {i: x if i < 33 else -x for i in range(34)}
    def run():
        out = io.StringIO()
        result, test = analyze_window(rows, series, 3, 120, 4003, out)
        return result, test, out.getvalue()
    result, test, hist = run()
    assert run() == (result, test, hist)
    assert result[0]["p_raw"] == result[32]["p_raw"]
    assert all(r["p_window_max"] >= r["p_raw"] for r in result)
    assert test["p_global"] == min(r["p_window_max"] for r in result)
    assert all(sum(json.loads(line)["counts"]) == 120 for line in hist.splitlines())
    rows[-1]["start"] = "2023-12-31"
    with pytest.raises(ValueError):
        run()
