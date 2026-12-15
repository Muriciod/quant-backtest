import json
from pathlib import Path

import pytest

from quant_backtest.strategies import LIBRARY
from quant_terminal import demo

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = dict(dataset="ETH", strategy="ema_crossover", capital="10000", position="5000",
               entry="10", exit="12", slippage="5", params={})


def test_two_examples_match_engine_and_reconcile():
    result = demo.simulate(ROOT, **DEFAULT)
    assert result["metrics"]["net_pnl"] == pytest.approx(-362.4504, abs=0.001)
    assert result["metrics"]["total_trades"] == len(result["trades"]) == 1
    assert result["trades"][0]["net"] == result["metrics"]["net_pnl"]
    assert len(result["curve"]) == 106
    assert result["curve"][-1]["equity"] == result["metrics"]["capital_final"]
    assert max(x["drawdown"] for x in result["curve"]) == result["metrics"]["max_drawdown"]
    assert result["metrics"]["total_costs"] > 0
    assert not result["open"]
    assert json.dumps(result, allow_nan=False)
    btc = demo.simulate(ROOT, **(DEFAULT | dict(dataset="BTC", strategy="buy_and_hold")))
    assert btc["metrics"]["net_pnl"] == pytest.approx(276.31, abs=0.01)
    assert btc["open"] and not btc["trades"]
    for metric in ("win_rate", "expectancy", "profit_factor"):
        assert btc["metrics"][metric] is None
        assert btc["reasons"][metric]


@pytest.mark.parametrize("key", list(LIBRARY))
def test_strategy_allowlist_and_original_defaults(key):
    assert key in demo.strategies()
    result = demo.simulate(ROOT, **(DEFAULT | dict(strategy=key)))
    assert set(result["reasons"]) == {k for k, v in result["metrics"].items() if v is None}
    assert result["curve"][0]["equity"] == 10000


@pytest.mark.parametrize("change", [
    dict(dataset="2025"), dict(dataset="../historical.csv"), dict(dataset="LINK"),
    dict(strategy="unknown"), dict(params={"name": "macd"}), dict(params={"fast": True}),
    dict(params={"slow": 9999999}), dict(params={"fast": 60}), dict(capital="Infinity"),
    dict(entry=1e300), dict(entry=10000), dict(exit=-1), dict(slippage=None), dict(position="0"),
    dict(capital="1e100000000"), dict(position="20000"), dict(capital=False),
])
def test_cannot_select_real_data_arbitrary_parameters_or_dangerous_numbers(change):
    with pytest.raises(ValueError):
        demo.simulate(ROOT, **(DEFAULT | change))


def test_synthetic_chart_keeps_original_bars_and_causal_cut():
    item = demo.read(ROOT, "ETH", "1h", "2024-01-02", causal=True)
    assert len(item["bars"]) == 25
    assert item["index"] == 24
    assert item["bars"][0]["c"] == 3000
    assert item["bars"][-1]["t"] == 1704153600000
    assert item["next_ms"] == 1704157200000
    assert demo.read(ROOT, "ETH", "1h", "2024-01-02")["bars"][:25] == item["bars"]
    for date in ("2025-01-01", "2023-12-31", "oops"):
        with pytest.raises(ValueError):
            demo.read(ROOT, "BTC", "1d", date)
    with pytest.raises(ValueError):
        demo.read(ROOT, "ETH", "1d", "2024-01-01")
    with pytest.raises(ValueError):
        demo.read(ROOT, "ETH", "1h", "2024-01-01", timestamp_ms=1735689600000)


def test_tampered_example_never_reaches_engine(tmp_path):
    (tmp_path / "examples").mkdir()
    path = "examples/eth_usdt_sintetico.csv"
    (tmp_path / path).write_bytes((ROOT / path).read_bytes().replace(b"2024-", b"2025-"))
    with pytest.raises(ValueError, match="huella"):
        demo.simulate(tmp_path, **DEFAULT)
    assert not demo.inventory(tmp_path)[0]["available"]
    assert all(d["available"] for d in demo.inventory(ROOT))
