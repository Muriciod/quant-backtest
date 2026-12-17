"""Ejecución spot mediante el motor original y cuentas segregadas por activo."""
from collections import defaultdict
from decimal import Decimal, localcontext

import numpy as np
import pandas as pd

from quant_backtest.engine import run_backtest
from quant_backtest.execution import ACCOUNTING_CONTEXT, ExecutionCosts, Side, ZERO
from quant_backtest.metrics import equity_risk
from quant_backtest.strategies import Signal
from .data import DELAY

COSTS = {"base": ExecutionCosts(10, 12, 5), "adverse": ExecutionCosts(25, 25, 20)}
CASH = Decimal(5000)
ORDER = Decimal(1000)


class Entries:
    def __init__(self, bars, wanted, horizon):
        self.bars, self.wanted, self.horizon = bars, wanted, horizon
        self.i = -1
        self.sell_at = None
        self.peak = CASH
        self.max_drop = ZERO
        self.risk = False
        self.skipped = 0

    def on_close(self, candle, account):
        self.i += 1
        self.peak = max(self.peak, account.equity)
        self.max_drop = max(self.max_drop, 1 - account.equity/self.peak)
        self.risk = self.max_drop >= Decimal(".08")
        if account.quantity:
            return Signal.EXIT if self.i+1 == self.sell_at else Signal.HOLD
        origin = self.i+1-DELAY
        passive = self.wanted is None
        if self.risk or origin < 0 or self.i+2 >= len(self.bars):
            return Signal.HOLD
        if not passive and (origin >= len(self.wanted) or not self.wanted[origin]):
            return Signal.HOLD
        signal = self.bars[origin]
        quote = signal.quote_asset_volume
        if (quote if quote is not None else signal.volume * signal.close) < 1_000_000:
            self.skipped += 1
            return Signal.HOLD
        self.sell_at = len(self.bars)-1 if passive else self.i+1+self.horizon
        return Signal.ENTER


def stamp(t):
    return int(t.timestamp())


def simulate(markets, wanted, horizon, scenario):
    if scenario not in COSTS:
        raise ValueError("Escenario de costos inválido.")
    with localcontext(ACCOUNTING_CONTEXT):
        return _accounts(markets, wanted, horizon, COSTS[scenario])


def _accounts(markets, wanted, horizon, costs):
    first = markets[0]
    n = len(first.candles)
    if wanted is not None and wanted.shape != (n-DELAY-horizon, len(markets)):
        raise ValueError("Predicciones desalineadas con las aperturas de ejecución.")
    capital = CASH * len(markets)
    equity = [ZERO] * (n+1)
    commissions = defaultdict(Decimal)
    trades, orders, gains = [], [], []
    account_drawdown = {}
    gross = fees = impact = turnover = ZERO
    active = skips = 0
    risk = False
    for j, m in enumerate(markets):
        if (m.interval != first.interval or len(m.candles) != n
                or m.candles[0].timestamp != first.candles[0].timestamp):
            raise ValueError("Las cuentas deben compartir el calendario.")
        plan = Entries(m.candles, None if wanted is None else wanted[:, j], horizon)
        account = run_backtest(m, plan, initial_cash=CASH, order_notional=ORDER, costs=costs)
        if account.equity[-1].quantity:
            raise ValueError("Posición sin cerrar al final del tramo.")
        risk |= plan.risk
        account_drawdown[m.symbol] = float(plan.max_drop)
        skips += plan.skipped
        for i, snap in enumerate(account.equity):
            equity[i] += snap.equity
            active += snap.quantity > 0
        for o in account.orders:
            fill = o.fill
            at = o.attempted_at
            item = dict(asset=m.symbol, id=o.id, side=o.side.value, status=o.status, reason=o.reason,
                        submitted=stamp(o.signal_at), at=stamp(at) if at else None)
            if fill:
                item.update(price=str(fill.price), reference=str(fill.reference_price),
                            quantity=str(fill.quantity), notional=str(fill.notional), fee=str(fill.fee),
                            impact=str(fill.slippage))
                fees += fill.fee
                impact += fill.slippage
                turnover += fill.notional
                commissions[(at - first.candles[0].timestamp)//m.interval] += fill.fee + fill.slippage
            if o.side == Side.BUY:
                item["observed"] = stamp(o.signal_at - (DELAY-1)*m.interval)
            orders.append(item)
        for trade in account.trades:
            buy, sell = trade.entry, trade.exit
            gross += trade.gross_pnl
            if trade.net_pnl > 0:
                gains.append(trade.net_pnl)
            trades.append(dict(asset=m.symbol, buy=buy.id, sell=sell.id,
                               signal=stamp(buy.signal_at-(DELAY-1)*m.interval),
                               entry=stamp(buy.executed_at), exit=stamp(sell.executed_at),
                               gross=float(trade.gross_pnl), net=float(trade.net_pnl),
                               costs=float(trade.gross_pnl-trade.net_pnl)))
    net = equity[-1] - capital
    if abs(gross - fees - impact - net) > Decimal("1e-18"):
        raise ArithmeticError("El resultado no concilia con los costos.")
    drawdown, worst, sharpe, _, _ = equity_risk(pd.Series(equity, dtype=object), first.interval)
    curve = [[stamp(first.candles[0].timestamp + i*first.interval), float(v), float(drawdown[i])]
             for i,v in enumerate(equity)]
    days = []
    per_day = int(86400/first.interval.total_seconds())
    for start in range(0, n, per_day):
        end = min(start+per_day, n)
        paid = sum((commissions.get(i, ZERO) for i in range(start, end)), ZERO)
        days.append(float((equity[end]-equity[start]+paid)/capital))
    metrics = dict(gross=float(gross/capital), net=float(net/capital), costs=float((fees+impact)/capital),
                   fees=float(fees), spread=float(impact/5), slippage=float(impact*4/5), risk=risk,
                   turnover=float(turnover/capital), exposure=active/(n*len(markets)), drawdown=worst,
                   sharpe=sharpe, count=len(trades), liquidity_skips=skips, account_drawdown=account_drawdown,
                   concentration=float(max(gains)/sum(gains)) if gains else None)
    return dict(metrics=metrics, trades=sorted(trades, key=lambda t:t["entry"]), orders=orders,
                curve=curve, gross_days=days)
