"""Batch local de experimentos de desarrollo y validación interna."""

import csv
from dataclasses import asdict
from datetime import date
from decimal import Decimal, localcontext
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
import tomllib

import numpy as np
import pandas as pd

from . import __version__
from .binance_vision import INTERVALS, SYMBOLS
from .config import _check_keys, parse_sizing
from .datasets import Catalog, DatasetKey, load_dataset
from .diagnostics import event_counts
from .engine import RESEARCH_END, run_backtest
from .execution import ACCOUNTING_CONTEXT, ExecutionCosts, positive_amount
from .lab_report import write_lab_reports
from .metrics import calculate_metrics
from .reporting import ORDER_FIELDS, _order_row
from .sizing import affordable
from .strategies import BuyAndHold, Signal, create_strategy, strategy_spec


class Cash:
    def on_close(self, candle, account):
        return Signal.HOLD


def read_plan(path: Path) -> dict:
    with path.open("rb") as file:
        plan = tomllib.load(file, parse_float=Decimal)
    _check_keys(plan, "lab", {"catalog", "symbols", "intervals", "periods", "strategies",
                              "costs", "initial_cash", "order_notional"}, {"sizing"})
    plan["sizing"] = parse_sizing(plan.get("sizing", {"model": "fixed"}))
    if not isinstance(plan["catalog"], str) or not plan["catalog"].strip():
        raise ValueError("catalog debe ser una ruta")
    for field in ("initial_cash", "order_notional"):
        plan[field] = positive_amount(plan[field], field)
    for field, choices in (("symbols", SYMBOLS), ("intervals", INTERVALS)):
        values = plan[field]
        if (not isinstance(values, list) or not values
                or any(not isinstance(v, str) or v not in choices for v in values)
                or len(values) != len(set(values))):
            raise ValueError(f"{field} necesita valores admitidos y únicos")
    periods = plan["periods"]
    if not isinstance(periods, list) or len(periods) < 2:
        raise ValueError("se requieren desarrollo y validación")
    previous = date.min
    phases = []
    for period in periods:
        _check_keys(period, "periods", {"phase", "start", "end"})
        start, end = period["start"], period["end"]
        if type(start) is not date or type(end) is not date or not previous <= start < end:
            raise ValueError("se requieren fechas TOML ordenadas y períodos disjuntos")
        if end > RESEARCH_END.date():
            raise ValueError("reserva temporal de 2025")
        previous = end
        phases.append(period["phase"])
    if (phases[0] != "development" or phases[-1] != "validation"
            or any(p not in ("development", "validation") for p in phases) or phases != sorted(phases)):
        raise ValueError("development debe preceder a validation")
    if not isinstance(plan["strategies"], dict) or not plan["strategies"]:
        raise ValueError("se requiere al menos una estrategia")
    for name, params in plan["strategies"].items():
        if not isinstance(params, dict) or "name" in params or name == "buy_and_hold":
            raise ValueError(f"estrategia inválida para la matriz: {name}")
        _, plan["strategies"][name] = strategy_spec({"name": name, **params})
    costs = plan["costs"]
    if not isinstance(costs, dict) or not {"base", "stress"} <= costs.keys():
        raise ValueError("se requieren los escenarios base y stress")
    for name, rates in costs.items():
        _check_keys(rates, name, {"entry_fee_bps", "exit_fee_bps", "slippage_bps"})
        costs[name] = asdict(ExecutionCosts(**rates))
    differences = [costs["stress"][k] - value for k, value in costs["base"].items()]
    if min(differences) < 0 or max(differences) == 0:
        raise ValueError("stress debe aumentar al menos un costo sin reducir los demás")
    return plan


def _offline(url):
    raise ValueError(f"falta el original local para {url}. Descargá el rango con data fetch")


def _passive_size(full, cash, target):
    # La mezcla de efectivo y la compra plena tiene peso creciente en la fracción invertida.
    risky = np.array([float(p.equity - p.cash) for p in full.equity[1:]]) / float(cash)
    remaining = np.array([float(p.cash) for p in full.equity[1:]]) / float(cash)
    low, high = 0.0, 1.0
    for _ in range(48):
        weight = (low + high) / 2
        mean = np.mean(weight * risky / (1 - weight + weight * (risky + remaining)))
        if mean < target:
            low = weight
        else:
            high = weight
    return Decimal(str(high))


def _summarize(result):
    metrics, dd = calculate_metrics(result)
    points = result.equity[1:]
    metrics["mean_weight"] = float(np.mean([float((p.equity - p.cash) / p.equity) for p in points]))
    metrics["rejected_orders"] = sum(order.status == "rejected" for order in result.orders)
    metrics["open_position"] = bool(points[-1].quantity)
    profits = sorted((t.net_pnl for t in result.trades if t.net_pnl > 0), reverse=True)
    metrics["top3_share"] = float(sum(profits[:3]) / sum(profits)) if profits else None
    metrics["insufficient_sample"] = len(result.trades) < 30
    bars_per_day = int(86400 / result.interval.total_seconds())
    daily_equity = [float(point.equity) for point in result.equity[::bars_per_day]]
    daily_dd = [0.0, *dd.to_numpy()[1:].reshape(-1, bars_per_day).max(axis=1).tolist()]
    return metrics, (daily_equity, daily_dd)


def _market_context(market):
    months = {}
    for bar in market.candles:
        key = bar.timestamp.strftime("%Y-%m")
        months[key] = (months.get(key, (bar.open,))[0], bar.close)
    positive = sum(last > first for first, last in months.values())
    change = market.candles[-1].close / market.candles[0].open - 1
    return {"underlying_return": float(change), "positive_months": positive, "months": len(months),
            "sustained_uptrend": change >= Decimal("0.20") and 3 * positive >= 2 * len(months)}


def _identifier(settings):
    payload = json.dumps(settings, default=str, sort_keys=True, separators=(",", ":")).encode()
    return sha256(payload).hexdigest()


def _run_group(plan, snapshot, market, phase, scenario, rates, journal, orders, curves):
    capital = plan["initial_cash"]
    nominal = plan["order_notional"]
    costs = ExecutionCosts(**rates)
    context = {
        "symbol": market.symbol, "interval": snapshot.key.interval, "phase": phase,
        "start": snapshot.key.start.isoformat(), "end": snapshot.key.end.isoformat(),
        "dataset_sha256": market.sha256, "manifest_sha256": snapshot.manifest_sha256,
        "bars": len(market.candles), "scenario": scenario, "version": __version__,
        "initial_cash": str(capital), **{k: str(v) for k, v in rates.items()},
    }
    panel = (context["start"], context["end"], phase, market.symbol, snapshot.key.interval)
    full_size = affordable(capital, costs)
    full = run_backtest(market, BuyAndHold(), initial_cash=capital, order_notional=full_size, costs=costs)
    cash = run_backtest(market, Cash(), initial_cash=capital, order_notional=nominal, costs=costs)
    full_metrics, full_curve = _summarize(full)
    cash_metrics, cash_curve = _summarize(cash)
    if full_metrics["rejected_orders"]:
        raise ValueError("el control de exposición plena fue rechazado")
    if scenario == "base":
        curves[panel] = {"cash": cash_curve, "full": full_curve}

    market_stats = _market_context(market)
    for name, params in plan["strategies"].items():
        settings = {**context, "strategy": name, "parameters": params, "order_notional": str(nominal)}
        sizing = plan["sizing"]
        settings.update(sizing_model=sizing.model, fraction=str(sizing.fraction) if sizing.fraction else None)
        identifier = _identifier(settings)
        result = run_backtest(market, create_strategy(name, params), initial_cash=capital,
                              order_notional=nominal, costs=costs, sizing=sizing)
        metrics, curve = _summarize(result)
        weight = metrics["mean_weight"]
        matched = cash_metrics
        size = Decimal(0)
        if weight > 0:
            size = full_size * _passive_size(full, capital, weight)
            passive = run_backtest(market, BuyAndHold(), initial_cash=capital, order_notional=size, costs=costs)
            matched, _ = _summarize(passive)
            if abs(matched["mean_weight"] - weight) > 1e-10:
                raise ValueError("no se pudo igualar el peso medio del control pasivo")
        if scenario == "base":
            curves[panel][name] = curve
        row = {
            "id": identifier, **settings, **market_stats, **metrics, **event_counts(result),
            "full": {**full_metrics, "order_notional": str(full_size)},
            "cash": {**cash_metrics, "order_notional": "0"},
            "matched": {**matched, "order_notional": str(size)},
            "excess_matched": metrics["net_return"] - matched["net_return"],
            "excess_full": metrics["net_return"] - full_metrics["net_return"],
            "excess_cash": metrics["net_return"],
        }
        for order in result.orders:
            orders.writerow((identifier, *_order_row(order)))
        journal.write(json.dumps(row, sort_keys=True, default=str, allow_nan=False) + "\n")
        journal.flush()
        yield row


def run_lab(path: Path, output: Path, catalog_root: Path | None = None):
    plan = read_plan(path)
    catalog = Catalog(catalog_root or path.parent / plan["catalog"], fetch=_offline)
    outputs = []
    curves = {}
    output.mkdir(parents=True, exist_ok=False)
    (output / "plan.toml").write_bytes(path.read_bytes())
    with (output / "experiments.jsonl").open("w", encoding="utf-8", newline="\n") as journal, (
        output / "orders.csv"
    ).open("w", encoding="utf-8", newline="") as log:
        orders = csv.writer(log, lineterminator="\n")
        orders.writerow(("experiment_id", *ORDER_FIELDS))
        for period, symbol, interval in product(plan["periods"], plan["symbols"], plan["intervals"]):
            key = DatasetKey(symbol, interval, period["start"], period["end"])
            snapshot = catalog.download(key)
            catalog.verify(snapshot.path)
            market = load_dataset(snapshot)
            group = []
            with localcontext(ACCOUNTING_CONTEXT):
                for scenario, rates in plan["costs"].items():
                    group.extend(_run_group(plan, snapshot, market, period["phase"], scenario, rates, journal, orders, curves))
            stress = {row["strategy"]: row["net_return"] for row in group if row["scenario"] == "stress"}
            for row in group:
                row["stress_return"] = stress[row["strategy"]]
            outputs.extend(group)
    environment = {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
                   "quant_backtest": __version__, "plan_sha256": sha256((output / "plan.toml").read_bytes()).hexdigest()}
    write_lab_reports(output, outputs, curves, environment)
    return len(outputs)
