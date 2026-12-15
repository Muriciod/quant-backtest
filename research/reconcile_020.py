"""Reconciliación a partir de CSV y aritmética racional exacta de Python."""

import csv
from datetime import datetime, timedelta
from fractions import Fraction as F
import json
from pathlib import Path


FILLS = {1: "buy", 4: "sell", 7: "buy"}
CAPITAL = 10_000
NOTIONAL = 5_000
ENTRY_BPS, EXIT_BPS, SLIP_BPS = 10, 12, 5


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def reconcile(ohlcv: Path, report: Path, hours: int) -> dict:
    bars = _rows(ohlcv)
    orders = iter(_rows(report / "orders.csv"))
    closed, = _rows(report / "trades.csv")
    equity_rows = iter(_rows(report / "equity.csv"))
    drawdowns = iter(_rows(report / "drawdown.csv"))
    metrics = json.loads((report / "metrics.json").read_bytes())
    max_ledger_error = F(0)
    max_curve_error = F(0)

    def exact(label: str, observed: str, expected: str) -> None:
        if observed != expected:
            raise ValueError(f"{label}: observado {observed}, esperado {expected}")

    def close(label: str, observed, expected, tolerance=F("1e-23")) -> F:
        error = abs(F(str(observed)) - expected)
        if error > tolerance:
            raise ValueError(f"{label}: observado {observed}, esperado {float(expected):.15g}, error {float(error):.2e}")
        return error

    cash = peak = F(CAPITAL)
    units = entry_cost = realized = fees = slippage = maximum = F(0)
    entry_open = F(0)

    def check_equity(timestamp: str, equity: F, unrealized: F) -> None:
        nonlocal max_ledger_error, max_curve_error, peak, maximum
        row = next(equity_rows)
        exact("equity timestamp", row["timestamp"], timestamp)
        for name, expected in (("cash", cash), ("quantity", units), ("equity", equity),
                               ("realized_pnl", realized), ("unrealized_pnl", unrealized)):
            max_ledger_error = max(max_ledger_error, close(f"{timestamp} {name}", row[name], expected))
        peak = max(peak, equity)
        expected_drawdown = (peak - equity) / peak
        maximum = max(maximum, expected_drawdown)
        dd = next(drawdowns)
        exact("drawdown timestamp", dd["timestamp"], timestamp)
        max_curve_error = max(max_curve_error, close("drawdown", dd["drawdown"], expected_drawdown, F("1e-14")))

    check_equity(bars[0]["Timestamp"], cash, F(0))
    for index, bar in enumerate(bars):
        side = FILLS.get(index)
        if side:
            fill = next(orders)
            exact("status", fill["status"], "filled")
            exact("side", fill["side"], side)
            exact("signal bar", fill["signal_bar"], bars[index - 1]["Timestamp"])
            exact("fill time", fill["executed_at"], bar["Timestamp"])
            reference = F(bar["Open"])
            if side == "buy":
                price = reference * F(10_000 + SLIP_BPS, 10_000)
                units = NOTIONAL / price
                value = NOTIONAL
                fee = value * F(ENTRY_BPS, 10_000)
                entry_cost = value + fee
                entry_open = reference
                cash -= entry_cost
            else:
                price = reference * F(10_000 - SLIP_BPS, 10_000)
                value = units * price
                fee = value * F(EXIT_BPS, 10_000)
                cash += value - fee
                realized = value - fee - entry_cost
                close("trade gross PnL", closed["gross_pnl"], (reference - entry_open) * units)
                close("trade net PnL", closed["net_pnl"], realized)
            slip = abs(units * (price - reference))
            for name, expected in (("reference_price", reference), ("fill_price", price), ("quantity", units),
                                   ("notional", value), ("fee", fee), ("slippage", slip)):
                max_ledger_error = max(max_ledger_error, close(f"{side} {name}", fill[name], expected))
            fees += fee
            slippage += slip
            if side == "sell":
                units = entry_cost = F(0)

        marked = units * F(bar["Close"])
        unrealized = marked - entry_cost
        equity = cash + marked
        close_time = datetime.fromisoformat(bar["Timestamp"]) + timedelta(hours=hours)
        check_equity(close_time.isoformat(), equity, unrealized)

    if any(next(rows, None) is not None for rows in (orders, equity_rows, drawdowns)):
        raise ValueError("filas adicionales en la reconciliación")
    for name, expected in (("capital_final", equity), ("cash_final", cash), ("net_pnl", equity - CAPITAL),
                           ("gross_pnl", equity - CAPITAL + fees + slippage), ("realized_pnl", realized),
                           ("unrealized_pnl", unrealized), ("total_fees", fees), ("total_slippage", slippage),
                           ("max_drawdown", maximum)):
        close(name, metrics[name], expected, F("1e-10"))
    return {
        "bars": len(bars), "fills": len(FILLS), "closed_trades": 1, "open_positions": int(units > 0),
        "final_cash": float(cash), "final_equity": float(equity), "realized_pnl": float(realized),
        "unrealized_pnl": float(unrealized), "max_drawdown": float(maximum),
        "max_exact_ledger_error": float(max_ledger_error), "max_drawdown_curve_error": float(max_curve_error),
    }
