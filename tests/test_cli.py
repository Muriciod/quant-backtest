import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree

import pytest

from quant_backtest.cli import main
from quant_backtest.config import load_config


def cli(config, output, cwd):
    source = Path(__file__).resolve().parents[1] / "src"
    return subprocess.run(
        [sys.executable, "-m", "quant_backtest", str(config), "--output", str(output)],
        cwd=cwd, capture_output=True, encoding="utf-8",
        env={**os.environ, "PYTHONPATH": str(source), "PYTHONIOENCODING": "utf-8"},
        timeout=30,
    )


def test_cli_from_another_directory_produces_identical_reports(example_config, tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    for output in (first, second):
        process = cli(example_config, output, tmp_path)
        assert process.returncode == 0, process.stderr
        assert "Capital final" in process.stdout

    expected = {"equity.csv", "drawdown.csv", "equity.svg", "drawdown.svg", "orders.csv", "trades.csv", "metrics.json", "experiment.json"}
    assert {path.name for path in first.iterdir()} == expected
    for name in expected:
        assert (first / name).read_bytes() == (second / name).read_bytes()

    metrics = json.loads((first / "metrics.json").read_text(encoding="utf-8"))
    metadata = json.loads((first / "experiment.json").read_text(encoding="utf-8"))
    assert metrics["total_trades"] == 0
    assert metrics["profit_factor"] is None
    assert metrics["net_pnl"] == pytest.approx(metrics["gross_pnl"] - metrics["total_costs"])
    assert metrics["total_costs"] > 0
    assert len(metadata["data_sha256"]) == 64
    assert metadata["symbol"] == "BTC/USDT"
    with (first / "orders.csv").open(newline="", encoding="utf-8") as handle:
        order, = csv.DictReader(handle)
    assert order["status"] == "filled"
    for name in ("equity.svg", "drawdown.svg"):
        assert ElementTree.parse(first / name).getroot().tag == "{http://www.w3.org/2000/svg}svg"

    assert cli(example_config, first, tmp_path).returncode == 2
    assert (first / "metrics.json").read_bytes() == (second / "metrics.json").read_bytes()


def test_cli_bad_data_does_not_publish_reports(example_config, tmp_path):
    config = tmp_path / "bad_data.toml"
    config.write_bytes(example_config.read_bytes())
    output = tmp_path / "output"
    assert main([str(config), "--output", str(output)]) == 2
    assert not output.exists()


def test_ema_toml_exports_a_reconcilable_closed_trade(example_config, tmp_path):
    config = example_config.with_name("ema_crossover.toml")
    output = tmp_path / "eth"
    assert main([str(config), "--output", str(output)]) == 0
    with (output / "trades.csv").open(newline="", encoding="utf-8") as handle:
        trade, = csv.DictReader(handle)
    with (output / "orders.csv").open(newline="", encoding="utf-8") as handle:
        buy, sell = csv.DictReader(handle)
    assert (trade["entry_order_id"], trade["exit_order_id"]) == (buy["id"], sell["id"])
    assert (trade["entry_at"], trade["exit_at"]) == (buy["executed_at"], sell["executed_at"])
    assert (buy["reference_price"], sell["reference_price"]) == ("2952", "2747")
    metrics = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["total_trades"] == 1
    assert metrics["net_pnl"] == pytest.approx(-362.450427564)
    assert float(trade["net_pnl"]) == pytest.approx(metrics["net_pnl"])
    assert metrics["realized_pnl"] == pytest.approx(metrics["net_pnl"])
    assert metrics["unrealized_pnl"] == 0


def test_existing_output_is_left_intact(example_config, tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    report = output / "metrics.json"
    report.write_text("existing", encoding="utf-8")
    assert main([str(example_config), "--output", str(output)]) == 2
    assert report.read_text(encoding="utf-8") == "existing"


@pytest.mark.parametrize(("old", "new", "message"), [
    ('symbol = "BTC/USDT"', 'symbl = "BTC/USDT"', "symbl"),
    ('name = "buy_and_hold"', 'name = "random"', "estrategia"),
    ('name = "buy_and_hold"', 'name = "buy_and_hold"\nfast = 3', "fast"),
    ('initial_cash = 10000', 'initial_cash = true', "initial_cash"),
    ('initial_cash = 10000', 'initial_cash = nan', "initial_cash"),
    ('order_notional = 5000', 'order_notional = 0', "order_notional"),
    ('slippage_bps = 5', 'slippage_bps = 10000', "slippage_bps"),
])
def test_invalid_config_fails_explicitly(example_config, tmp_path, old, new, message):
    config = tmp_path / "invalid.toml"
    source = example_config.read_text(encoding="utf-8")
    assert old in source
    config.write_text(source.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_config(config)
