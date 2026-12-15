from datetime import date
import json
from pathlib import Path
from xml.etree import ElementTree

import pytest

from quant_backtest.cli import main
from quant_backtest.binance_vision import Archive
from quant_backtest.lab import read_plan
from test_historical import FakeVision, series


@pytest.fixture
def plan(tmp_path):
    path = tmp_path / "lab.toml"
    path.write_text("""catalog = "."
symbols = ["BTC/USDT"]
intervals = ["1d"]
initial_cash = 1000
order_notional = 500
[[periods]]
phase = "development"
start = 2024-01-01
end = 2024-01-06
[[periods]]
phase = "validation"
start = 2024-01-06
end = 2024-01-11
[strategies.momentum]
period = 1
[strategies.rsi]
period = 3
[costs.base]
entry_fee_bps = 10
exit_fee_bps = 10
slippage_bps = 5
[costs.stress]
entry_fee_bps = 25
exit_fee_bps = 25
slippage_bps = 20
""", encoding="utf-8")
    return path


def test_reproducible_lab_and_controls(tmp_path, plan):
    api = FakeVision()
    archive = Archive("BTCUSDT", "1d", date(2024, 1, 1), "monthly")
    prices = [100, 105, 104, 95, 96] * 2
    rows = series("2024-01-01", "2024-01-11", units=1000)
    api.add(archive, [row.replace("105.50", str(price)) for row, price in zip(rows, prices)])
    archive.ensure_cached(tmp_path, api)
    first, second = tmp_path / "a", tmp_path / "b"
    for output in (first, second):
        assert main(["lab", str(plan), "--output", str(output)]) == 0
    assert {path.name: path.read_bytes() for path in first.iterdir()} == {
        path.name: path.read_bytes() for path in second.iterdir()
    }
    rows = json.loads((first / "results.json").read_bytes())["experiments"]
    assert len(rows) == len({row["id"] for row in rows}) == 8
    assert any(row["net_return"] < 0 for row in rows)
    for row in rows:
        assert row["insufficient_sample"]
        assert row["matched"]["mean_weight"] == pytest.approx(row["mean_weight"], abs=1e-10)
        assert row["full"]["mean_weight"] == pytest.approx(0.8)
        assert row["full"]["net_return"] < -0.04
        assert row["cash"]["net_return"] == 0
        stress = next(item for item in rows if item["phase"] == row["phase"] and
                      item["strategy"] == row["strategy"] and item["scenario"] == "stress")
        assert row["stress_return"] == stress["net_return"]
    assert len((first / "comparison.csv").read_text().splitlines()) == 9
    assert "rechazos" in (first / "report.md").read_text(encoding="utf-8")
    for name in ("equity.svg", "drawdown.svg"):
        ElementTree.parse(first / name)
    assert main(["lab", str(plan), "--output", str(first)]) == 2


@pytest.mark.parametrize("old,new", [
    ("2024-01-11", "2025-01-02"), ("start = 2024-01-06", "start = 2024-01-04"),
    ('"validation"', '"development"'), ('"development"', '"validation"'),
    ('["1d"]', '["1d", "1d"]'), ("period = 3", "period = 0"),
    ("[costs.stress]", "[costs.other]"), ("slippage_bps = 20", "slippage_bps = 0"),
])
def test_bad_plan_fails_before_any_market_access(plan, old, new):
    plan.write_text(plan.read_text().replace(old, new))
    with pytest.raises(ValueError):
        read_plan(plan)


def test_committed_plan_embargo():
    config = read_plan(Path(__file__).resolve().parents[1] / "examples/lab.toml")
    assert max(p["end"] for p in config["periods"]) == date(2025, 1, 1)
    assert len(config["strategies"]) == 6


def test_single_backtest_stops_before_opening_reserved_dataset(tmp_path, example_config, capsys):
    dataset = tmp_path / "reserved"
    dataset.mkdir()
    (dataset / "manifest.json").write_text(json.dumps({
        "schema": 1, "provider": "binance-spot-vision", "symbol": "BTC/USDT", "interval": "1d",
        "start_utc": "2025-01-01", "end_utc_exclusive": "2025-01-02", "bars": 1,
        "sources": [{}], "sha256": "0" * 64,
    }))
    config = tmp_path / "reserved.toml"
    config.write_text(example_config.read_text().replace('csv = "btc_usdt_sintetico.csv"', 'dataset = "reserved"'))
    assert main([str(config), "--output", str(tmp_path / "blocked")]) == 2
    assert "reserva temporal" in capsys.readouterr().err


def test_failed_batch_preserves_completed_runs(tmp_path, plan):
    api = FakeVision()
    archive = Archive("BTCUSDT", "1d", date(2024, 1, 1), "monthly")
    api.add(archive, series("2024-01-01", "2024-01-06", units=1000))
    archive.ensure_cached(tmp_path, api)
    output = tmp_path / "partial"
    assert main(["lab", str(plan), "--output", str(output)]) == 2
    assert len((output / "experiments.jsonl").read_text().splitlines()) == 4
    assert not (output / "results.json").exists()
