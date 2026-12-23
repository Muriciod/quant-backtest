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
    from .portfolio import Portfolio
    allocation = account.reconcile() if isinstance(account, Portfolio) else None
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
    active = sum((t["exit"]-t["entry"])*(float(allocation["accounts"][t["asset"]]["initial"])/capital
                  if allocation else 1) for t in trades)
    exposures = [float(t["exposure"]) for t in trades]
    curve = np.cumsum(amounts)
    underwater = curve < np.maximum.accumulate(np.maximum(0, curve))
    return dict(initial=capital, final=float(account.cash), **totals, pnl=totals["net"], rate=net,
        portfolio=allocation, positive=positive, negative=negative, wins=int((profits>0).sum()),
        losses=int((profits<0).sum()),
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


def overlap(a, b):
    first, second = int(a, 16), int(b, 16)
    union = (first | second).bit_count()
    return (first & second).bit_count()/union if union else None


def exclusion(row, chosen):
    for other in chosen:
        if row["signature"] == other["signature"] or (row.get("signals") and row["signals"] == other["signals"]):
            return f"Señales o trayectoria compartidas con #{other['ordinal']}"
        if row.get("family") and row["family"] == other["family"]:
            return f"Misma familia que #{other['ordinal']}"
        if (overlap(row.get("active_days","0"), other.get("active_days","0")) or 0) >= .8:
            return f"Solapamiento de entradas con #{other['ordinal']}"
    return "Cupo cubierto" if len(chosen) >= 3 else ""


def freeze(rows):
    selected = []
    for row in sorted(rows, key=lambda r: (-r["score"], r["ordinal"])):
        if (row.get("phase", "inner") == "inner" and row["eligible"]
                and row.get("candidate", not row.get("control")) and not exclusion(row, selected)):
            selected.append(row)
            if len(selected) == 3:
                break
    return [r["ordinal"] for r in selected]


CAUSES = {
    "A":"Pérdida anterior a costos", "B":"El bruto no cubre los costos",
    "C":"Dependencia de una operación", "D":"Resultado localizado en el tiempo",
    "E":"Muestra insuficiente", "F":"Sensibilidad a parámetros",
    "G":"Deterioro bajo estrés", "H":"Riesgo excesivo",
    "I":"Fallo de entrenamiento", "J":"Datos de ejecución insuficientes",
}


def _terms(node):
    if not node:
        return 0
    if "args" in node:
        return sum(map(_terms, node["args"]))
    if "arg" in node:
        return _terms(node["arg"])
    if "then" in node:
        return _terms(node["first"])+_terms(node["then"])
    return 1


def evaluate(base, adverse, job, outer, training, fits, training_ok):
    """Score de ASD-07. Comparaciones de sensibilidad y modelo en la barrera interior."""
    original = judge(base, adverse, outer)
    reasons = original["reasons"]
    rule = job["rule"]
    terms = max(sum(map(_terms,rule[s].values())) for s in ("long","short") if rule["direction"] in ("both",s))
    complexity = terms + int(job["regime"]!="any") + 2*int(job["model"] not in ("rule","simple"))
    left, right = base["halves"]
    dispersion = abs(left["net"]-right["net"])
    best = max(0., base["rate"]-base["without_best"])
    score = original["score"]-.5*dispersion-.5*best-.00005*complexity
    if not training_ok:
        reasons.append("entrenamiento inviable")
    if base["blocks"] < 8:
        reasons.append("bloques insuficientes")
    if not base["exposure"]:
        reasons.append("sin exposición")
    if not base["expectancy"] or base["expectancy"] < 0:
        reasons.append("expectativa no positiva")
    if score <= 0:
        reasons.append("puntuación no positiva")
    if any(a.get("portfolio") and not a["portfolio"]["solvent"] for a in (base,adverse)):
        reasons.append("insolvencia")
    count = base["count"]
    causes = dict(A=base["gross"]<0, B=base["gross"]>0 and base["rate"]<=0,
        C=base["rate"]>0 and base["without_best"]<=0,
        D=base["rate"]>0 and min(left["net"],right["net"])<=0,
        E="muestra insuficiente" in reasons or base["blocks"]<8,
        G=base["rate"]>0 and adverse["rate"]<=0, H="riesgo" in reasons or "insolvencia" in reasons,
        I=not training_ok, J="ejecución indeterminada" in reasons or not base["blocks"])
    cost = sum(base[k] for k in ("fees","slippage","spread","penalty"))-base["funding"]
    payoff = ((base["positive"]/base["wins"])/(base["negative"]/base["losses"])
              if base["wins"] and base["losses"] else None)
    edge = dict(complexity=complexity, dispersion=dispersion, best=best, baseline=original["score"],
        gross_expectancy=base["gross"]/count if count else None, payoff=payoff,
        cost_share=cost/abs(base["gross"]) if base["gross"] else None, total_cost=cost,
        causes=[code for code, active in causes.items() if active],
        **{k:sum(x[k] for x in training) for k in ("fits_ok","fits_failed")},
        **{k:sum(x[k] for x in fits) for k in ("predictions","abstentions","accepted","opportunities")})
    return dict(score=score, reasons=reasons, eligible=not reasons, edge=edge)
