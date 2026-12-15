"""Reproduce las matrices locales y registra los diagnósticos de 0.4.0."""

import argparse
from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal, localcontext
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.config import load_config
from quant_backtest.datasets import Catalog, DatasetKey, load_dataset
from quant_backtest.diagnostics import audit_account, event_counts, trade_sensitivity
from quant_backtest.engine import RESEARCH_END, run_backtest
from quant_backtest.execution import ACCOUNTING_CONTEXT, ExecutionCosts
from quant_backtest.lab import _identifier, _offline, _summarize, read_plan
from quant_backtest.reporting import ORDER_FIELDS, _order_row, _write_json
from quant_backtest.sizing import Sizing
from quant_backtest.strategies import BuyAndHold, Signal, create_strategy
from quant_backtest.walk_forward import warm_indicators


ARCHIVE = Path("results/lab-0.3.0")
HISTORY = Path("results/historical-0.2.0")
PERTURBED = {"ema_crossover": {"slow": 60}, "donchian": {"entry": 24}, "bollinger": {"period": 24},
             "rsi": {"period": 17}, "macd": {"slow": 31}, "momentum": {"period": 29}}
SIZES = [Sizing()] + [Sizing(model, Decimal(fraction)) for model, fraction in
                      product(("equity", "budget"), ("0.25", "0.50"))]


class ConsecutiveFilter:
    """Control de auditoría. Suprime únicamente las entradas consecutivas del mismo episodio."""
    def __init__(self, strategy):
        self.strategy = strategy
        self.previous = Signal.HOLD

    def on_close(self, candle, account):
        current = self.strategy.on_close(candle, account)
        repeated = current == self.previous == Signal.ENTER
        self.previous = current
        return Signal.HOLD if repeated else current


def load_checked(catalog, key):
    if key.end > RESEARCH_END.date():
        raise ValueError("reserva temporal de 2025")
    snapshot = catalog.verify(key.path(catalog.root))
    if snapshot.key != key:
        raise ValueError("el rango archivado no coincide")
    return load_dataset(snapshot)


def compare_prior(row, record):
    keys = ("capital_initial", "capital_final", "cash_final", "net_pnl", "gross_pnl", "realized_pnl",
            "unrealized_pnl", "total_costs", "total_fees", "total_slippage", "max_drawdown", "sharpe",
            "sortino", "calmar", "profit_factor", "expectancy", "total_trades", "win_rate", "net_return",
            "market_exposure", "mean_weight", "rejected_orders", "average_win", "average_loss",
            "longest_win_streak", "longest_loss_streak", "top3_share", "insufficient_sample", "open_position")
    for key in keys:
        if key not in record:
            continue
        expected = record[key]
        if expected is None or expected == "":
            if row[key] is None:
                continue
        elif row[key] is not None and float(expected) == row[key]:
            continue
        raise ValueError(f"resultado histórico alterado: {key} {row[key]} vs {expected}")


def daily_returns(curve):
    equity = np.array(curve, dtype=float)
    return np.diff(equity) / equity[:-1]


def benchmark(market, fraction, costs, capital, nominal):
    result = run_backtest(market, BuyAndHold(), initial_cash=capital, order_notional=nominal,
                          sizing=Sizing("budget", fraction), costs=costs)
    if len(result.orders) != 1 or not result.orders[0].fill:
        raise ValueError("falló la referencia pasiva")
    daily = [p.equity for p in result.equity[::int(86400 / market.interval.total_seconds())]]
    return daily_returns(daily), float(daily[-1] / capital - 1)


def as_strings(order):
    return [str(v) if v is not None else "" for v in _order_row(order)[:14]]


def replay(output):
    plan = read_plan(ARCHIVE / "plan.toml")
    catalog = Catalog(Path("market-data"), fetch=_offline)
    archive = json.loads((ARCHIVE / "results.json").read_bytes())
    if archive["environment"]["plan_sha256"] != sha256((ARCHIVE / "plan.toml").read_bytes()).hexdigest():
        raise ValueError("cambió el plan archivado")
    old_orders = defaultdict(list)
    with (ARCHIVE / "orders.csv").open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        next(rows)
        for identifier, *order in rows:
            old_orders[identifier].append(order)
    prior = archive["experiments"]
    if len(prior) != 288 or len({r["id"] for r in prior}) != 288:
        raise ValueError("archivo 0.3.0 incompleto")
    stress = {(r["dataset_sha256"], r["strategy"]): r["net_return"] for r in prior if r["scenario"] == "stress"}
    for r in prior:
        if (r["stress_return"] != stress[r["dataset_sha256"], r["strategy"]]
                or r["excess_matched"] != r["net_return"] - r["matched"]["net_return"]
                or abs(r["mean_weight"] - r["matched"]["mean_weight"]) > 1e-10):
            raise ValueError("comparación histórica inconsistente")
    with (HISTORY / "backtests.csv").open(encoding="utf-8", newline="") as file:
        historical = list(csv.DictReader(file))
    if len(historical) != 24:
        raise ValueError("archivo 0.2.0 incompleto")

    output.mkdir(parents=True, exist_ok=False)
    capital, nominal = plan["initial_cash"], plan["order_notional"]
    returns = {}
    records = []
    original_ids = {}
    previous = {}
    with (output / "experiments.jsonl").open("w", encoding="utf-8", newline="\n") as journal, (
        output / "orders.csv"
    ).open("w", newline="", encoding="utf-8") as orders_file, (
        output / "trades.csv"
    ).open("w", newline="", encoding="utf-8") as trades_file:
        orders = csv.writer(orders_file, lineterminator="\n")
        orders.writerow(("experiment_id", *ORDER_FIELDS))
        trades = csv.writer(trades_file, lineterminator="\n")
        trades.writerow(("experiment_id", "entry", "exit", "net_pnl", "gross_pnl"))

        def evaluate(source, variant, sizing, params, train=None):
            fraction = sizing.fraction or Decimal("0.50")
            rates = plan["costs"][source["scenario"]]
            costs = ExecutionCosts(**rates)
            if variant == "original" and any(Decimal(source[k]) != v for k, v in rates.items()):
                raise ValueError("costos distintos del registro histórico")
            name = source["strategy"]
            settings = {k: source[k] for k in ("symbol", "interval", "scenario", "start", "end", "phase", "strategy")}
            settings.update(version=__version__, variant=variant, origin_id=source["id"], parameters=params,
                            dataset_sha256=market.sha256, bars=len(market.candles), initial_cash=str(capital),
                            order_notional=str(nominal), model=sizing.model, fraction=str(sizing.fraction or ""),
                            benchmark_fraction=str(fraction), **{k: str(v) for k, v in rates.items()})
            strategy = create_strategy(name, params)
            if train is not None:
                warm_indicators(strategy, train, market, 250, capital)
                settings.update(train_start=train.candles[0].timestamp.date().isoformat(), train_end=source["start"],
                                train_sha256=train.sha256, warmup_bars=250,
                                train_id=original_ids[train.sha256, name, source["scenario"]])
            identifier = _identifier(settings)
            result = run_backtest(market, strategy, initial_cash=capital, order_notional=nominal, sizing=sizing, costs=costs)
            metrics, curve = _summarize(result)
            ref_key = (source["scenario"], fraction)
            if ref_key not in references:
                references[ref_key] = benchmark(market, fraction, costs, capital, nominal)
            ref_returns, ref_total = references[ref_key]
            row = {"id": identifier, **settings, **metrics, **event_counts(result), **trade_sensitivity(result),
                   "benchmark_return": ref_total, "excess_return": metrics["net_return"] - ref_total,
                   "ledger_error": audit_account(market, result, sizing, costs, nominal)}
            if row["fills_after_rejection"] or len(result.orders) != row["entry_signals"] + row["exit_signals"]:
                raise ValueError("secuencia de órdenes inesperada")
            if variant in ("original", "legacy"):
                compare_prior(row, source)
            if variant == "original":
                if [as_strings(order) for order in result.orders] != old_orders.pop(source["id"], []):
                    raise ValueError(f"órdenes históricas alteradas: {identifier}")
                original_ids[market.sha256, name, source["scenario"]] = identifier
                row.update(excess_matched=source["excess_matched"], sustained_uptrend=source["sustained_uptrend"],
                           stress_return=source["stress_return"])
                if row["rejections"]:
                    reduced = run_backtest(market, ConsecutiveFilter(create_strategy(name, params)),
                                           initial_cash=capital, order_notional=nominal, costs=costs)
                    if reduced.equity != result.equity:
                        raise ValueError("suprimir repeticiones cambió el equity")
                    row["filtered_rejections"] = event_counts(reduced)["rejections"]
                    row["filtered_return_delta"] = 0
            if identifier in returns:
                raise ValueError("identificador repetido")
            returns[identifier] = np.column_stack((daily_returns(curve[0]), ref_returns))
            for order in result.orders:
                orders.writerow((identifier, *_order_row(order)))
            for trade in result.trades:
                trades.writerow((identifier, trade.entry.executed_at, trade.exit.executed_at, trade.net_pnl, trade.gross_pnl))
            journal.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            records.append(row)

        for period in plan["periods"]:
            for symbol, interval in product(plan["symbols"], plan["intervals"]):
                key = DatasetKey(symbol, interval, period["start"], period["end"])
                market = load_checked(catalog, key)
                references = {}
                selected = [r for r in prior if r["symbol"] == symbol and r["interval"] == interval
                            and r["start"] == key.start.isoformat() and r["end"] == key.end.isoformat()]
                if len(selected) != 18:
                    raise ValueError("faltan experimentos históricos")
                for source in selected:
                    if market.sha256 != source["dataset_sha256"] or source["parameters"] != plan["strategies"][source["strategy"]]:
                        raise ValueError("cambiaron los datos o parámetros originales")
                    parameters = source["parameters"]
                    for size in SIZES:
                        evaluate(source, "original" if size.model == "fixed" else "sizing", size, parameters)
                    if source["scenario"] == "base":
                        evaluate(source, "perturbation", Sizing(), parameters | PERTURBED[source["strategy"]])
                    if period["phase"] == "validation":
                        evaluate(source, "walk_forward", Sizing(), parameters, previous[symbol, interval])
                previous[symbol, interval] = market
                print(key.start, symbol, interval, len(records), flush=True)

        if old_orders:
            raise ValueError("órdenes huérfanas")
        for symbol, interval in product(plan["symbols"], plan["intervals"]):
            references = {}
            key = DatasetKey(symbol, interval, date(2023, 3, 25), RESEARCH_END.date())
            market = load_checked(catalog, key)
            for old in historical:
                if old["symbol"] != symbol or old["interval"] != interval:
                    continue
                slug = f'{symbol.replace("/", "")}-{interval}-{old["strategy"]}-{old["scenario"]}'
                config = load_config(HISTORY / "configs" / f"{slug}.toml")
                if config.dataset.key != key or old["data_sha256"] != market.sha256:
                    raise ValueError("los datos históricos de 0.2.0 cambiaron")
                scenario = {"sin_costos": "zero", "base": "base", "estres": "stress"}[old["scenario"]]
                if (config.costs != ExecutionCosts(**plan["costs"][scenario]) or config.initial_cash != capital
                        or config.order_notional != nominal):
                    raise ValueError("cambiaron las hipótesis de 0.2.0")
                source = {**old, "start": old["start_utc"], "end": old["end_utc_exclusive"],
                          "id": slug, "phase": "legacy", "scenario": scenario}
                evaluate(source, "legacy", Sizing(), config.parameters)
    if len(returns) != 1704:
        raise ValueError("matriz incompleta")
    np.savez(output / "daily.npz", **returns)
    _write_json(output / "environment.json", {"version": __version__, "python": platform.python_version(),
                "numpy": np.__version__, "pandas": pd.__version__, "experiments": len(records),
                "inputs": {str(p): sha256(p.read_bytes()).hexdigest() for p in (
                    ARCHIVE / "results.json", ARCHIVE / "orders.csv", ARCHIVE / "plan.toml", HISTORY / "backtests.csv",
                    Path("docs/protocolo-0.4.0.md"))}})
    print("Conciliación completa", len(records), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with localcontext(ACCOUNTING_CONTEXT):
        replay(args.output)
