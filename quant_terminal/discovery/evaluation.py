"""Una elección por exterior. La selección recibe exclusivamente interiores completos."""
from dataclasses import replace
from functools import lru_cache
from statistics import fmean, pstdev

import numpy as np

from .data import DELAY, windows
from .economy import simulate
from .models import fit, grid, predictive

DATA = "Descartado por datos"
RISK = "Descartado por riesgo"
COSTS = "Descartado por costos"
UNSTABLE = "Descartado por inestabilidad"
OVERFIT = "Descartado por sobreajuste"
EVALUATED = "Evaluado internamente"
CANDIDATE = "Candidato exploratorio"


def utility(m):
    return (10000 * (.7*m["net"] + .3*m["adverse"] - max(0, m["passive"]) - .25*m["drawdown"])
            - m["turnover"] - 10*m["exposure"])


def _markets(panel, start, stop):
    return tuple(replace(m, candles=m.candles[start:stop]) for m in panel.markets)


@lru_cache(maxsize=10)
def _passive(panel, start, stop, scenario):
    return simulate(_markets(panel, start, stop), None, panel.config["horizon"], scenario)


def _evaluate(panel, bounds, rule):
    start, stop = bounds
    horizon = panel.config["horizon"]
    markets = _markets(panel, start, stop)
    size = stop-start-DELAY-horizon
    if rule is None:
        wanted = np.zeros((size, len(markets)), dtype=bool)
        info = prediction = None
    else:
        pred, info = fit(panel, rule, start, stop)
        scale = panel.x[start:start+size, :, 3]
        wanted = (pred >= rule["threshold"]) & (scale >= rule["min_rms"])
        prediction = predictive(panel, pred, info, start, stop)
    base = simulate(markets, wanted, horizon, "base")
    stress = simulate(markets, wanted, horizon, "adverse")
    benchmarks = {cost: _passive(panel, start, stop, cost) for cost in ("base", "adverse")}
    m = base["metrics"]
    passive = benchmarks["base"]["metrics"]["net"]
    adverse = stress["metrics"]["net"]
    m.update(adverse=adverse, passive=passive, excess=m["net"]-passive,
             adverse_excess=adverse-benchmarks["adverse"]["metrics"]["net"],
             risk=m["risk"] or stress["metrics"]["risk"], signals=int(wanted.sum()))
    return dict(bounds=list(bounds), fit=info, prediction=prediction, stress=stress,
                benchmarks=benchmarks, **base)


def reasons(window):
    m, p = window["metrics"], window["prediction"]
    missed = []
    if m["risk"]:
        missed.append([RISK, "drawdown"])
    if m["count"] < 6:
        missed.append([DATA, "count"])
    if m["count"] and m["net"] <= 0:
        missed.append([COSTS if m["gross"] > 0 else UNSTABLE, "net"])
    elif m["count"] and m["adverse"] <= 0:
        missed.append([COSTS, "adverse"])
    if m["net"] < .001 or m["excess"] < .001:
        missed.append([UNSTABLE, "margin"])
    if (m["concentration"] or 0) > .6:
        missed.append([UNSTABLE, "concentration"])
    if p and p["error"] >= p["constant"]:
        missed.append([OVERFIT, "prediction"])
    return missed


def _result(fold, stage, rule, periods):
    metrics = [w["metrics"] for w in periods]
    missed = []
    for i, w in enumerate(periods):
        missed.extend([i, state, why] for state, why in reasons(w))
    eligible = not any(state in (DATA, RISK) for _, state, _ in missed)
    aggregate = {k: fmean(m[k] for m in metrics) for k in
                 ("net", "gross", "costs", "excess", "passive", "adverse", "adverse_excess", "exposure", "turnover")}
    aggregate.update(count=sum(m["count"] for m in metrics), drawdown=max(m["drawdown"] for m in metrics),
                     stability=fmean(m["net"] > 0 for m in metrics),
                     sharpe=(fmean(m["sharpe"] for m in metrics) if all(m["sharpe"] is not None for m in metrics)
                             else None))
    score = None
    if stage == "internal":
        utilities = [utility(m) for m in metrics]
        score = fmean(utilities) - .5*pstdev(utilities) - .1*rule["complexity"]
    state = next((s for s in (RISK, DATA, COSTS, UNSTABLE, OVERFIT)
                  if any(reason[1] == s for reason in missed)), EVALUATED)
    return dict(fold=fold, stage=stage, rule=rule, windows=periods, metrics=aggregate,
                eligible=eligible, score=score, reasons=missed, state=state, passes=not missed)


def internal(panel, fold, rule):
    if rule not in grid(panel.config):
        raise ValueError("Configuración fuera de la grilla autorizada.")
    first, second, _ = windows(panel.config, fold)
    return _result(fold, "internal", rule, [_evaluate(panel, bounds, rule) for bounds in (first, second)])


def select(rows):
    if not rows or len({r["fold"] for r in rows}) != 1 or any(r["stage"] != "internal" for r in rows):
        raise ValueError("Selección limitada a los dos interiores de una ventana.")
    choices = [r for r in rows if r["eligible"]]
    if not choices:
        return None
    return min(choices, key=lambda r: (-r["score"], r["rule"]["complexity"], r["rule"]["number"]))["rule"]


def external(panel, fold, rule):
    if rule is not None and rule not in grid(panel.config):
        raise ValueError("Regla exterior desconocida.")
    return _result(fold, "external", rule, [_evaluate(panel, windows(panel.config, fold)[-1], rule)])


def classify(inside, outside):
    if (inside["stage"] != "internal" or outside["stage"] != "external"
            or inside["fold"] != outside["fold"] or inside["rule"] != outside["rule"]):
        raise ValueError("Resultados sin parentesco.")
    if not inside["passes"]:
        return inside["state"]
    if outside["passes"]:
        return CANDIDATE
    return OVERFIT if outside["state"] == UNSTABLE else outside["state"]
