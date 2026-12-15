"""Etiquetado al abrir cada día y atribución posterior de resultados."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from itertools import groupby

import numpy as np

from .engine import RESEARCH_END

DAY = timedelta(days=1)
AXES = ("trend", "volatility", "persistence")


def classify(closes):
    """Una etiqueta por día. El cierre del día i solo interviene desde i+1."""
    labels = []
    run = 0
    for i in range(len(closes)):
        if i < 21:
            labels.append(("warmup",) * 3)
            continue
        past = closes[i-21:i]
        first, last = past[0], past[-1]
        trend = "bull" if last*10 > first*11 else "bear" if last*10 < first*9 else "sideways"
        prices = np.asarray(past, dtype=float)
        if not np.isfinite(prices).all() or prices.min() <= 0:
            raise ValueError("cierre inválido")
        vol = np.std(np.diff(prices) / prices[:-1], ddof=1) * np.sqrt(365)
        run = run+1 if trend == "bull" else 0
        labels.append((trend, "high" if vol >= .70 else "low", "long_bull" if run >= 10 else "other"))
    return labels


def _check_grid(start, step, count):
    if (step <= timedelta(0) or DAY % step or start.utcoffset() != timedelta(0)
            or start.time() != RESEARCH_END.time() or count % (DAY // step)
            or start + step * count > RESEARCH_END):
        raise ValueError("se requieren días UTC completos anteriores a 2025")
    return DAY // step


def daily_labels(market):
    first = market.candles[0].timestamp
    stride = _check_grid(first, market.interval, len(market.candles))
    if any(c.timestamp != first + i * market.interval for i, c in enumerate(market.candles)):
        raise ValueError("discontinuidad temporal")
    return classify([c.close for c in market.candles[stride-1::stride]])


def attribute(result, labels):
    start = result.equity[0].timestamp
    stride = _check_grid(start, result.interval, len(result.equity)-1)
    if len(labels)*stride != len(result.equity)-1:
        raise ValueError("etiquetas sin alinear")
    equity = np.array([float(p.equity) for p in result.equity])
    exposed = np.array([bool(p.quantity) for p in result.equity[1:]])
    returns = np.diff(equity[::stride])/equity[::stride][:-1]
    costs = [Decimal(0)] * len(labels)
    pnl = defaultdict(list)
    for order in result.orders:
        if order.fill:
            costs[(order.executed_at-start)//DAY] += order.fill.slippage + order.fill.fee
    for trade in result.trades:
        pnl[(trade.exit.executed_at-start)//DAY].append(trade.net_pnl)
    episodes, rows = [], []
    for index, axis in enumerate(AXES):
        groups = defaultdict(list)
        for key, consecutive in groupby(range(len(labels)), lambda day: labels[day][index]):
            days = list(consecutive)
            a, b = days[0], days[-1]+1
            curve = equity[a*stride:b*stride+1]
            loss = (1-curve/np.maximum.accumulate(curve)).max()
            episodes.append(dict(axis=axis, regime=key, first=(start+a*DAY).date(),
                                 stop=(start+b*DAY).date(), days=b-a,
                                 net_return=curve[-1]/curve[0]-1, max_drawdown=loss))
            groups[key].extend(days)
        for key, days in groups.items():
            r = returns[days]
            sd = r.std(ddof=1) if len(r)>1 else 0
            outcomes = [value for d in days for value in pnl[d]]
            wins = sum(x for x in outcomes if x>0)
            losses = -sum(x for x in outcomes if x<0)
            change = sum(result.equity[(d+1)*stride].equity - result.equity[d*stride].equity for d in days)
            rows.append(dict(axis=axis, regime=key, days=len(days), pnl=float(change),
                             net_return=float(change/result.equity[0].equity), mean_daily=r.mean(),
                             sharpe=r.mean()*np.sqrt(365)/sd if sd else None,
                             profit_factor=float(wins/losses) if losses else None,
                             max_drawdown=max(e["max_drawdown"] for e in episodes if e["axis"]==axis and e["regime"]==key),
                             trades=len(outcomes), gains=float(wins), losses=float(losses),
                             exposure=exposed.reshape(-1, stride)[days].mean(),
                             costs=float(sum(costs[d] for d in days))))
    return rows, episodes
