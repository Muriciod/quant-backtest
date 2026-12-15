from dataclasses import dataclass, replace
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal, localcontext

from .data import Candle, MarketData
from .economics import evaluate_entry
from .execution import ACCOUNTING_CONTEXT, ExecutionCosts, Side, positive_amount
from .exit_management import ExitUpdate, StopUpdate
from .portfolio import AccountSnapshot, Order, Portfolio, Trade
from .risk import rejection_reason
from .sizing import Protection, Sizing
from .strategies import Signal, Strategy


RESEARCH_END = datetime(2025, 1, 1, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class BacktestResult:
    symbol: str
    interval: timedelta
    equity: tuple[AccountSnapshot, ...]
    orders: tuple[Order, ...]
    trades: tuple[Trade, ...]
    signals: tuple[Signal, ...] = ()
    stop_updates: tuple[StopUpdate, ...] = ()


def _attempt(order, candle, portfolio, costs):
    order = replace(order, attempted_at=candle.timestamp)
    plan = order.protection
    if plan:
        if portfolio.quantity:
            return replace(order, status="rejected", reason="position_already_open")
        if candle.open <= plan.stop:
            return replace(order, status="rejected", reason="invalid_stop")
        amount, loss, target = plan.size(candle.open, portfolio.cash, costs)
        order = replace(order, requested_notional=amount, target=target)
    fill = costs.fill(order.side, candle.open, order.requested_notional or Decimal(0), portfolio.quantity)
    reason = rejection_reason(fill, portfolio.cash, portfolio.quantity)
    if plan and not reason:
        estimate = evaluate_entry(fill, plan.stop, target, loss, costs)
        order = replace(order, economics=estimate)
        if plan.max_cost_r is not None and estimate.cost_r > plan.max_cost_r:
            reason = "cost_limit"
        elif plan.min_net_rr is not None and estimate.net_rr < plan.min_net_rr:
            reason = "reward_limit"
    if reason:
        return replace(order, status="rejected", reason=reason)
    return replace(order, status="filled", fill=fill, risk=order.economics.risk if plan else None)


def _trigger(entry: Order, bar: Candle, interval: timedelta, stop, close_requested):
    plan = entry.protection
    dynamic = stop != plan.stop
    if bar.open <= stop:
        return ("profit_gap" if dynamic else "stop_gap"), bar.open, False, False
    if bar.open >= entry.target:
        return "target_gap", entry.target, False, False
    if close_requested:
        return "structure_exit", bar.open, False, False
    if (bar.timestamp - entry.executed_at) // interval >= plan.bars:
        return "time", bar.open, False, False
    if bar.low <= stop:
        return ("profit_stop" if dynamic else "stop"), stop, True, bar.high >= entry.target
    if bar.high >= entry.target:
        return "target", entry.target, True, False
    return None


def run_backtest(
    market: MarketData,
    strategy: Strategy,
    *,
    initial_cash: Decimal,
    order_notional: Decimal | None = None,
    costs: ExecutionCosts = ExecutionCosts(),
    sizing: Sizing = Sizing(),
    manage_exit: Callable[[Candle, Order, ExecutionCosts], ExitUpdate | None] | None = None,
) -> BacktestResult:
    if not market.candles:
        raise ValueError("el backtest requiere al menos una vela validada")
    if market.interval <= timedelta(0):
        raise ValueError("el intervalo debe ser positivo")
    if any(bar.timestamp.utcoffset() != timedelta(0) or bar.timestamp + market.interval > RESEARCH_END
           for bar in market.candles):
        raise ValueError("se requieren velas UTC completas anteriores a la reserva de 2025")
    with localcontext(ACCOUNTING_CONTEXT):
        portfolio = Portfolio(positive_amount(initial_cash, "initial_cash"))
        notional = positive_amount(order_notional, "order_notional") if order_notional is not None else None
        first = market.candles[0]
        equity = [portfolio.snapshot(first.timestamp, first.open)]
        orders: list[Order] = []
        pending: Order | None = None
        signals = []
        intent_id = 0
        stop = None
        close_requested = False
        stop_updates = []

        for candle in market.candles:
            if candle.timestamp.utcoffset() != timedelta(0) or candle.timestamp != equity[-1].timestamp:
                raise ValueError("el motor requiere orden cronológico, continuidad y timestamps UTC")
            if pending is not None:
                order = _attempt(pending, candle, portfolio, costs)
                if order.fill:
                    portfolio.apply_fill(order)
                    stop = order.protection.stop if order.protection else None
                    close_requested = False
                orders.append(order)
                pending = None

            entry = portfolio.entry
            if entry and entry.protection:
                trigger = _trigger(entry, candle, market.interval, stop, close_requested)
                if trigger:
                    reason, price, intrabar, ambiguous = trigger
                    fill = costs.fill(Side.SELL, price, Decimal(0), portfolio.quantity)
                    signal_at = candle.timestamp if reason == "structure_exit" else entry.signal_at
                    bar_at = signal_at-market.interval if reason == "structure_exit" else entry.signal_bar
                    order = Order(len(orders)+1, Side.SELL, bar_at, signal_at,
                                  "filled", candle.timestamp, reason, fill,
                                  intrabar=intrabar, ambiguous=ambiguous)
                    portfolio.apply_fill(order)
                    orders.append(order)

            close_time = candle.timestamp + market.interval
            entry = portfolio.entry
            if manage_exit and entry and entry.protection:
                update = manage_exit(candle, entry, costs)
                if update:
                    close_requested = update.close
                    if update.stop is not None:
                        level = positive_amount(update.stop, "stop dinámico")
                        if level >= candle.close:
                            raise ValueError("el stop dinámico debe quedar debajo del cierre")
                        if level > stop:
                            stop = level
                            stop_updates.append(StopUpdate(entry.id, close_time, stop))
            account = portfolio.snapshot(close_time, candle.close)
            equity.append(account)
            signal = strategy.on_close(candle, account)
            plan = signal if isinstance(signal, Protection) else None
            if plan:
                signal = Signal.ENTER
            if not isinstance(signal, Signal):
                raise ValueError("la estrategia debe devolver un Signal")
            if signal is not Signal.HOLD:
                side = Side.BUY if signal is Signal.ENTER else Side.SELL
                requested = None
                if signal is Signal.ENTER:
                    if not signals or signals[-1] is not Signal.ENTER:
                        intent_id += 1
                    if not plan:
                        if notional is None:
                            raise ValueError("ENTER sin protección requiere order_notional")
                        requested = sizing.amount(notional, account.equity, costs)
                pending = Order(len(orders) + 1, side, candle.timestamp, close_time, "pending",
                                intent_id=intent_id if side == Side.BUY else None,
                                requested_notional=requested, protection=plan)
            signals.append(signal)

        if pending is not None:
            orders.append(replace(pending, status="expired", reason="end_of_data"))
        return BacktestResult(market.symbol, market.interval, tuple(equity), tuple(orders),
                              tuple(portfolio.trades), tuple(signals), tuple(stop_updates))
