from collections.abc import Iterable, Sequence
import csv
from dataclasses import asdict, fields
from datetime import datetime
from decimal import Decimal, localcontext
import json
from pathlib import Path
from platform import python_version
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from . import __version__
from .config import Experiment
from .data import MarketData
from .datasets import PROVIDER
from .engine import BacktestResult
from .execution import ACCOUNTING_CONTEXT
from .diagnostics import event_counts
from .metrics import Metric, calculate_metrics
from .portfolio import AccountSnapshot, Order, Trade


def _write_csv(path: Path, names: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(names)
        writer.writerows(
            [value.isoformat() if isinstance(value, datetime) else value for value in row]
            for row in rows
        )


ORDER_FIELDS = ("id", "side", "signal_bar", "signal_at", "attempted_at", "executed_at", "status", "reason",
                "reference_price", "fill_price", "quantity", "notional", "fee", "slippage",
                "entry_intent_id", "requested_notional")


def _order_row(order: Order) -> tuple:
    fill = order.fill
    amounts = (fill.reference_price, fill.price, fill.quantity, fill.notional, fill.fee, fill.slippage) if fill else (None,) * 6
    return (order.id, order.side, order.signal_bar, order.signal_at, order.attempted_at,
            order.executed_at, order.status, order.reason, *amounts, order.intent_id, order.requested_notional)


def _trade_row(trade: Trade) -> tuple:
    entry, exit_ = trade.entry, trade.exit
    buy, sell = entry.fill, exit_.fill
    assert buy is not None and sell is not None
    return (entry.id, exit_.id, entry.executed_at, exit_.executed_at, buy.quantity,
            buy.price, sell.price, buy.fee, sell.fee, buy.slippage, sell.slippage,
            trade.gross_pnl, trade.net_pnl)


def _write_json(path: Path, values: dict) -> None:
    path.write_text(json.dumps(values, indent=2, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n",
                    encoding="utf-8", newline="\n")


def _write_chart(path: Path, title: str, times: Sequence[datetime], values: Sequence[float]) -> None:
    left, right, top, bottom = 112, 824, 68, 300
    minimum, maximum = min(values), max(values)
    spread = maximum - minimum
    levels = [minimum + spread * i / 4 for i in range(5)] if spread else [minimum]

    def y(value: float) -> float:
        height = (value - minimum) / spread if spread else 0.5
        return bottom - height * (bottom - top)

    points = " ".join(
        f"{left + index * (right - left) / (len(values) - 1):.2f},{y(value):.2f}"
        for index, value in enumerate(values)
    )
    grid = "\n".join(
        f'<line x1="{left}" x2="{right}" y1="{y(level):.2f}" y2="{y(level):.2f}" stroke="#dbe4ee"/>'
        f'<text x="{left - 12}" y="{y(level) + 4:.2f}" text-anchor="end">{level:,.6g}</text>'
        for level in levels
    )
    start, end = (time.isoformat(sep=" ", timespec="seconds").removesuffix("+00:00") for time in (times[0], times[-1]))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 374" width="860" height="374" role="img" aria-labelledby="title">
<title id="title">{title}</title>
<rect width="860" height="374" fill="#f8fafc"/>
<g font-family="system-ui, sans-serif" font-size="13" fill="#263850">
<text x="{left}" y="36" font-size="22" font-weight="600">{title}</text>
{grid}
<polyline points="{points}" fill="none" stroke="#087e74" stroke-width="2.5" stroke-linejoin="round"/>
<text x="{left}" y="330">{start}</text>
<text x="{right}" y="330" text-anchor="end">{end}</text>
<text x="468" y="354" text-anchor="middle">Fecha y hora UTC</text>
</g>
</svg>
'''
    path.write_text(svg, encoding="utf-8", newline="\n")


def write_reports(
    output: Path, config: Experiment, market: MarketData, result: BacktestResult,
) -> dict[str, Metric | str]:
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"el directorio de salida ya existe: {output}")
    metrics, drawdown = calculate_metrics(result)
    metrics.update(event_counts(result))
    with localcontext(ACCOUNTING_CONTEXT):
        metrics["underlying_return"] = float(market.candles[-1].close / market.candles[0].open - 1)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        stage = Path(temporary) / "report"
        stage.mkdir()
        fields_equity = tuple(field.name for field in fields(AccountSnapshot))
        _write_csv(stage / "equity.csv", fields_equity, (tuple(asdict(row).values()) for row in result.equity))
        _write_csv(stage / "drawdown.csv", ("timestamp", "drawdown"), drawdown.items())
        _write_csv(stage / "orders.csv", ORDER_FIELDS, (_order_row(order) for order in result.orders))
        _write_csv(stage / "trades.csv", (
            "entry_order_id", "exit_order_id", "entry_at", "exit_at", "quantity", "entry_price", "exit_price",
            "entry_fee", "exit_fee", "entry_slippage", "exit_slippage", "gross_pnl", "net_pnl",
        ), (_trade_row(trade) for trade in result.trades))
        times = [point.timestamp for point in result.equity]
        _write_chart(stage / "equity.svg", "Equity (moneda cotizada)", times, [float(point.equity) for point in result.equity])
        _write_chart(stage / "drawdown.svg", "Drawdown (%)", times, (drawdown * 100).tolist())
        _write_json(stage / "metrics.json", metrics)
        experiment = {
            "symbol": config.symbol,
            "interval": config.interval,
            "data_csv": config.csv,
            "data_sha256": market.sha256,
            "bars": len(market.candles),
            "first_open_utc": times[0].isoformat(),
            "last_close_utc": times[-1].isoformat(),
            "account": {"initial_cash": str(config.initial_cash), "order_notional": str(config.order_notional)},
            "sizing": {"model": config.sizing.model,
                       "fraction": str(config.sizing.fraction) if config.sizing.fraction else None},
            "costs": {name: str(value) for name, value in asdict(config.costs).items()},
            "strategy": {"name": config.strategy, "fast": config.fast, "slow": config.slow,
                         **{k: str(v) if isinstance(v, Decimal) else v for k, v in (config.parameters or {}).items()}},
            "software": {"quant_backtest": __version__, "python": python_version(),
                         "numpy": np.__version__, "pandas": pd.__version__},
        }
        if config.dataset is not None:
            dataset = config.dataset
            experiment["dataset"] = {
                "provider": PROVIDER, "manifest_sha256": dataset.manifest_sha256,
                "start_utc": dataset.key.start.isoformat(), "end_utc_exclusive": dataset.key.end.isoformat(),
            }
        _write_json(stage / "experiment.json", experiment)
        stage.rename(output)
    return metrics
