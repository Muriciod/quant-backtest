"""Auditoría de decisiones, sensibilidad de PnL y conciliación paralela."""

from decimal import Decimal, localcontext
from itertools import groupby

import numpy as np

from .engine import BacktestResult
from .execution import Side
from .strategies import Signal


def event_counts(result: BacktestResult) -> dict:
    signals = result.signals
    submitted = [order for order in result.orders if order.attempted_at is not None]
    rejected = [order for order in submitted if order.status == "rejected"]
    first = rejected[0] if rejected else None
    repeat = sum(a.intent_id == b.intent_id and b.intent_id is not None
                 and b.signal_bar == a.signal_bar + result.interval for a, b in zip(rejected, rejected[1:]))
    start = result.equity[0].timestamp
    index = (first.attempted_at - start) // result.interval if first else None
    return {
        "decisions": len(signals), "hold_signals": signals.count(Signal.HOLD),
        "entry_signals": signals.count(Signal.ENTER), "exit_signals": signals.count(Signal.EXIT),
        "entry_intents": len({o.intent_id for o in result.orders if o.intent_id is not None}),
        "submitted": len(submitted), "submitted_buys": sum(o.side == Side.BUY for o in submitted),
        "fills": sum(o.status == "filled" for o in submitted), "expired": len(result.orders) - len(submitted),
        "rejections": len(rejected), "repeat_rejections": repeat,
        "first_rejection_utc": first.attempted_at.isoformat() if first else None,
        "first_rejection_cash": float(result.equity[index].cash) if first else None,
        "blocked_bars": len(signals) - index if first else 0,
        "fills_after_rejection": sum(o.fill is not None and o.id > first.id for o in submitted) if first else 0,
    }


def trade_sensitivity(result: BacktestResult) -> dict:
    pnl = [trade.net_pnl for trade in result.trades]
    gains = sorted((p for p in pnl if p > 0), reverse=True)
    losses = [p for p in pnl if p < 0]
    initial = result.equity[0].equity
    final = result.equity[-1].equity
    worst = min((sum(group) for negative, group in groupby(pnl, lambda p: p < 0) if negative), default=0)
    stats = {"wins": len(gains), "losses": len(losses), "flat_trades": len(pnl) - len(gains) - len(losses),
             "worst_loss_run": float(worst), "return_repeat_worst_run": float((final + worst) / initial - 1)}
    for k in (1, 3, 5, 10):
        removed = sum(gains[:k])
        stats[f"top{k}_share"] = float(removed / sum(gains)) if gains else None
        stats[f"return_without_top{k}"] = float((final - removed) / initial - 1)
    for pct in (5, 25, 50, 75, 95):
        stats[f"trade_p{pct}"] = float(np.percentile(np.asarray(pnl, dtype=float), pct)) if pnl else None

    peak = initial
    peak_index = longest = 0
    for i, point in enumerate(result.equity[1:], 1):
        if point.equity >= peak:
            if i > peak_index + 1:
                longest = max(longest, i - peak_index)
            peak_index = i
            peak = point.equity
    hours = result.interval.total_seconds() / 3600
    stats["max_recovery_hours"] = longest * hours if longest else None
    stats["unrecovered_hours"] = (len(result.equity) - 1 - peak_index) * hours
    return stats


def audit_account(market, result, sizing, costs, nominal):
    """Reconstruye flujos con 55 dígitos, sin usar las funciones financieras del simulador."""
    with localcontext() as arithmetic:
        arithmetic.prec = 55
        cash = initial = result.equity[0].cash
        position = basis = realized = Decimal(0)
        maximum = Decimal(0)

        def check(actual, expected):
            nonlocal maximum
            maximum = max(maximum, abs(actual - expected))
            if maximum > Decimal("1e-20"):
                raise ValueError(f"falló la conciliación: {actual} frente a {expected}")

        attempts = {o.attempted_at: o for o in result.orders if o.attempted_at is not None}
        if len(attempts) != sum(o.attempted_at is not None for o in result.orders):
            raise ValueError("más de una orden por apertura")
        for candle, point in zip(market.candles, result.equity[1:], strict=True):
            order = attempts.get(candle.timestamp)
            if order:
                if order.signal_bar + market.interval != candle.timestamp:
                    raise ValueError("ejecución temporal incorrecta")
                buying = order.side == Side.BUY
                slip = candle.open * costs.slippage_bps / 10000
                price = candle.open + slip if buying else candle.open - slip
                accepted = True
                if buying:
                    amount = nominal if sizing.model == "fixed" else cash * sizing.fraction
                    if sizing.model == "budget":
                        amount /= 1 + costs.entry_fee_bps / 10000
                    check(order.requested_notional, amount)
                    quantity = amount / price
                    fee = amount * costs.entry_fee_bps / 10000
                    if amount + fee > cash + Decimal("1e-20"):
                        accepted = False
                        if order.reason != "insufficient_cash" or order.fill is not None:
                            raise ValueError("rechazo por saldo inconsistente")
                    else:
                        if position:
                            raise ValueError("entrada con posición abierta")
                        position, basis = quantity, amount + fee
                        cash -= basis
                else:
                    quantity = position
                    amount = quantity * price
                    fee = amount * costs.exit_fee_bps / 10000
                    cash += amount - fee
                    realized += amount - fee - basis
                    position = basis = Decimal(0)
                if (order.fill is not None) != accepted or order.status != ("filled" if accepted else "rejected"):
                    raise ValueError("estado de ejecución inconsistente")
                if order.fill is not None:
                    for actual, expected in ((order.fill.reference_price, candle.open), (order.fill.notional, amount),
                                             (order.fill.price, price), (order.fill.quantity, quantity),
                                             (order.fill.fee, fee), (order.fill.slippage, quantity * slip)):
                        check(actual, expected)
            check(point.cash, cash)
            check(point.quantity, position)
            check(point.equity, cash + position * candle.close)
            check(point.realized_pnl, realized)
            check(point.unrealized_pnl, position * candle.close - basis)
        check(result.equity[-1].equity - initial, realized + position * candle.close - basis)
        return float(maximum)
