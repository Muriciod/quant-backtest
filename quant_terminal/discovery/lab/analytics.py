"""Métricas descriptivas. Los bloques nunca cruzan un corte ni un hueco."""
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal as D
from itertools import groupby
from math import sqrt

import numpy as np

from ..config import digest
from ..multi.margin import CAPITAL
from .data import DAY

FLOWS = ("gross", "net", "fees", "slippage", "spread", "penalty", "funding")


def uncertainty(parts):
    blocks = [x[:len(x)//7*7].reshape(-1, 7).sum(axis=1) for x in parts if len(x) >= 7]
    n = sum(map(len, blocks))
    if n < 8 or not any(np.any(x != x[0]) for x in blocks):
        return dict(blocks=n, interval=None, p=None)
    rng = np.random.default_rng(3306)
    simulated = sum(rng.choice(x, (999, len(x))).sum(axis=1) for x in blocks)
    if simulated.max() == simulated.min():
        return dict(blocks=n, interval=None, p=None)
    observed = sum(x.sum() for x in blocks)
    return dict(blocks=n, interval=(np.quantile(simulated, [.025, .975])/float(CAPITAL)).tolist(),
                p=float((1+np.count_nonzero(simulated-observed >= observed))/1000))


def longest(values, sign):
    return max((sum(1 for _ in g) for win, g in groupby(values, key=lambda x: x*sign > 0) if win), default=0)


def stats(account, spans, start, mid, end):
    trades = account.trades
    totals = {k: float(sum((D(t[k]) for t in trades), D(0))) for k in FLOWS}
    if abs(totals["net"]-float(account.cash-CAPITAL)) > 1e-8:
        raise ArithmeticError("La suma de operaciones no concilia.")
    profits = np.array([float(t["net"]) for t in trades])
    count = len(trades)
    daily, monthly, annual, groups = Counter(), Counter(), Counter(), {}
    first = 0
    for t, pnl in zip(trades, profits):
        at = datetime.fromtimestamp(t["exit"]/1000, UTC)
        daily[t["exit"]//DAY] += float(pnl)
        monthly[at.strftime("%Y-%m")] += float(pnl)
        annual[str(at.year)] += float(pnl)
        first += t["exit"] < mid
        for key in ("asset", "side", "regime", "volatility"):
            groups.setdefault(key, Counter())[t[key]] += float(pnl)
    days = (end-start)//DAY
    amounts = np.array([daily[d] for d in range(start//DAY, end//DAY)])
    capital = float(CAPITAL)
    positive = float(profits[profits > 0].sum())
    negative = float(-profits[profits < 0].sum())
    net = totals["net"]/capital
    drawdown = float(account.drawdown)
    def group(bars):
        return dict(count=int(len(bars)), net=float(bars.sum()/capital))
    pieces = [amounts[(a-start+DAY-1)//DAY:(b-start)//DAY] for a, b in spans]
    robust = uncertainty(pieces)
    daily_return = amounts/capital
    vol = float(daily_return.std(ddof=1)) if days >= 2 else 0
    downside = float(np.sqrt(np.mean(np.minimum(0, daily_return)**2)))
    annualized = (1+net)**(365/days)-1 if days >= 365 and net > -1 else None
    active = sum(t["exit"]-t["entry"] for t in trades)
    exposures = [float(t["exposure"]) for t in trades]
    curve = np.cumsum(amounts)
    underwater = curve < np.maximum.accumulate(np.maximum(0, curve))
    return dict(initial=capital, final=float(account.cash), **totals, pnl=totals["net"], rate=net,
        gross_rate=totals["gross"]/capital, count=count, win_rate=float(np.mean(profits > 0)) if count else None,
        break_even=int(np.sum(profits == 0)), profit_factor=positive/negative if negative else None,
        expectancy=totals["net"]/count if count else None, annualized=annualized, drawdown=drawdown,
        drawdown_days=longest(underwater, 1), win_streak=longest(profits, 1), loss_streak=longest(profits, -1),
        sharpe=float(daily_return.mean()/vol*sqrt(365)) if vol and days >= 30 else None,
        sortino=float(daily_return.mean()/downside*sqrt(365)) if downside and days >= 30 else None,
        calmar=annualized/drawdown if annualized is not None and drawdown else None,
        per_day=count/days, exposure=active/(end-start), months=dict(monthly), years=dict(annual),
        effective_exposure=sum(exposures)/count if count else None, max_exposure=max(exposures, default=None),
        binding_caps=dict(Counter(t["binding_cap"] for t in trades)),
        indeterminate=sum(len(t["indeterminate"]) for t in trades),
        groups=groups, liquidation=sum(t["reason"] == "liquidación" for t in trades),
        ambiguous=sum(t["ambiguous"] for t in trades), payments=sum(len(t["payments"]) for t in trades),
        concentration=float(profits.max()/positive) if positive else None,
        without_best=float((profits.sum()-profits.max())/capital) if count else 0,
        halves=[group(profits[:first]), group(profits[first:])], veto=dict(account.veto),
        signature=digest([[t[k] for k in ("asset","side","entry","exit")] for t in trades]),
        **robust, **{k: sum(float(t[k]) for t in trades)/count if count else None for k in ("r","mfe","mae")})


def judge(base, adverse, outer=False):
    reasons = []
    if base.get("indeterminate") or adverse.get("indeterminate"):
        reasons.append("ejecución indeterminada")
    if base["count"] < 30 or (not outer and any(h["count"] < 10 for h in base["halves"])):
        reasons.append("muestra insuficiente")
    if max(base["drawdown"], adverse["drawdown"]) > .15 or base["liquidation"] or adverse["liquidation"]:
        reasons.append("riesgo")
    if base["rate"] <= 0:
        reasons.append("costos" if base["gross"] > 0 else "neto no positivo")
    if adverse["rate"] <= 0:
        reasons.append("costos adversos")
    if any(h["net"] <= 0 for h in base["halves"]):
        reasons.append("inestabilidad")
    if base["without_best"] <= 0:
        reasons.append("concentración")
    score = min(base["rate"], adverse["rate"])-.25*max(base["drawdown"], adverse["drawdown"])
    return dict(reasons=reasons, eligible=not reasons, score=score)


def freeze(rows):
    selected = []
    signatures = set()
    for row in sorted(rows, key=lambda r: (-r["score"], r["ordinal"])):
        if (row.get("phase", "inner") == "inner" and row["eligible"]
                and row.get("candidate", not row.get("control")) and row["signature"] not in signatures):
            selected.append(row["ordinal"])
            signatures.add(row["signature"])
            if len(selected) == 3:
                break
    return selected
