"""Repite el inventario, la reconciliación y la matriz histórica de la versión 0.2.0."""

import argparse
from datetime import date
from decimal import Decimal
from itertools import product
import json
from os.path import relpath
from pathlib import Path

from catalog_020 import prepare, write_csv
from reconcile_020 import CAPITAL, ENTRY_BPS, EXIT_BPS, FILLS, NOTIONAL, SLIP_BPS, reconcile

from quant_backtest.binance_vision import SYMBOLS
from quant_backtest.cli import main as backtest_cli
from quant_backtest.config import Experiment
from quant_backtest.datasets import Catalog, DatasetKey, DEFAULT_ROOT, Snapshot, load_dataset
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.reporting import write_reports
from quant_backtest.strategies import Signal


SCENARIOS = {"sin_costos": (0, 0, 0), "base": (10, 12, 5), "estres": (25, 25, 20)}
STRATEGIES = ("buy_and_hold", "ema_crossover")
INTERVALS = ("1h", "4h")


class ScheduledSignals:
    def __init__(self) -> None:
        self.bars_seen = 0

    def on_close(self, candle, account) -> Signal:
        self.bars_seen += 1
        return {"buy": Signal.ENTER, "sell": Signal.EXIT}.get(FILLS.get(self.bars_seen), Signal.HOLD)


def _reconcile_market(catalog: Catalog, output: Path, symbol: str, interval: str) -> dict:
    key = DatasetKey(symbol, interval, date(2024, 6, 1), date(2024, 6, 3))
    snapshot = catalog.download(key)
    market = load_dataset(snapshot)
    costs = ExecutionCosts(ENTRY_BPS, EXIT_BPS, SLIP_BPS)
    account = {"initial_cash": Decimal(CAPITAL), "order_notional": Decimal(NOTIONAL), "costs": costs}
    config = Experiment(symbol, interval, snapshot.csv_path.as_posix(), snapshot.csv_path,
                        **account, strategy="reconciliation_schedule", dataset=snapshot)
    result = run_backtest(market, ScheduledSignals(), **account)
    write_reports(output, config, market, result)
    comparison = reconcile(snapshot.csv_path, output, int(interval.removesuffix("h")))
    return {"symbol": symbol, "interval": interval, "data_sha256": snapshot.sha256, **comparison}


def _write_config(path: Path, snapshot: Snapshot, strategy: str, scenario: str) -> None:
    csv_dir = Path(relpath(snapshot.path, path.parent)).as_posix()
    entry, exit_, slip = SCENARIOS[scenario]
    path.write_text(
        f'[data]\nsymbol = "{snapshot.key.symbol}"\ninterval = "{snapshot.key.interval}"\n'
        f'dataset = {json.dumps(csv_dir, ensure_ascii=False)}\n\n'
        f'[account]\ninitial_cash = {CAPITAL}\norder_notional = {NOTIONAL}\n\n'
        f'[costs]\nentry_fee_bps = {entry}\nexit_fee_bps = {exit_}\nslippage_bps = {slip}\n\n'
        f'[strategy]\nname = "{strategy}"\n',
        encoding="utf-8", newline="\n",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=DEFAULT_ROOT, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    configs = args.output / "configs"
    configs.mkdir()
    catalog = Catalog(args.root)
    first, end = prepare(catalog, args.output)
    print(f"Ventana común de investigación [{first}, {end}) UTC", flush=True)
    matrix = []
    comparisons = []
    for (symbol, pair), interval in product(SYMBOLS.items(), INTERVALS):
        slug = f"{pair}-{interval}"
        comparisons.append(_reconcile_market(catalog, args.output / "reconciliation" / slug, symbol, interval))
        snapshot = catalog.download(DatasetKey(symbol, interval, first, end))
        for strategy, scenario in product(STRATEGIES, SCENARIOS):
            name = f"{slug}-{strategy}-{scenario}"
            config = configs / f"{name}.toml"
            report = args.output / "runs" / name
            _write_config(config, snapshot, strategy, scenario)
            if backtest_cli(["backtest", str(config), "--output", str(report)]):
                raise SystemExit(f"Falló el backtest {name}")
            metrics = json.loads((report / "metrics.json").read_bytes())
            matrix.append({"symbol": symbol, "interval": interval, "strategy": strategy, "scenario": scenario,
                           "start_utc": first, "end_utc_exclusive": end, "bars": snapshot.bars,
                           "data_sha256": snapshot.sha256, **metrics})
    write_csv(args.output / "backtests.csv", matrix)
    write_csv(args.output / "reconciliation.csv", comparisons)


if __name__ == "__main__":
    main()
