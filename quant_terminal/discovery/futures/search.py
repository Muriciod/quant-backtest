"""ASD-02. Selección íntegra en interiores y evaluación del procedimiento ya elegido."""
from functools import lru_cache
from math import isfinite
from statistics import fmean, pstdev

import numpy as np

from quant_backtest.bootstrap import block_starts, resample
from ..data import WARM
from ..evaluation import COSTS, DATA, EVALUATED, RISK, UNSTABLE
from ..models import fit, predictive
from .account import CAPITAL, ESTIMATE, simulate
from .contract import COLUMNS, RECIPE, grid, windows
from .funded import diagnose

CRITERIA = RECIPE["selection"]
RULES = grid({"source": "perpetual"})


def intervals(curve, reference, fold):
    design = RECIPE["bootstrap"]
    t = [row[0] for row in curve]
    if (not t or t[0] % 86400 or (len(t)-1) % 24 or t != list(range(t[0], t[-1]+1, 3600))
            or t != [row[0] for row in reference]):
        raise ValueError("El remuestreo exige días UTC completos y alineados.")

    def changes(path):
        return np.diff([v[1] for v in path[::24]])[:, None]/float(CAPITAL)

    length = design["days"]
    starts = block_starts((len(t)-1)//24, length, design["draws"], design["seed"]+fold)
    draws, _ = resample(changes(curve), changes(reference), starts, length)
    return {k: np.percentile(draws[field], [5, 95]).tolist() for k, field in
            (("net", "mean"), ("excess", "excess"))}


def utility(m):
    c = CRITERIA
    return (10000*(c["net"]*m["net"] + c["stress"]*m["adverse"] - c["reference"]*m["reference"]
                   - c["dd"]*m["drawdown"]) - c["turnover_bp"]*m["turnover"])


def failures(m, outside):
    missed = []
    if m["risk"]:
        missed.append([RISK, "risk"])
    if m["count"] < CRITERIA["min_trades"]:
        missed.append([DATA, "count"])
    if m["days"] < CRITERIA["min_days"]:
        missed.append([DATA, "days"])
    if (m["concentration"] or 0) > CRITERIA["max_gain_share"]:
        missed.append([UNSTABLE, "concentration"])
    if outside and m["net"] <= 0:
        missed.append([COSTS if m["gross"] > 0 else UNSTABLE, "net"])
    if outside and m["excess"] <= 0:
        missed.append([UNSTABLE, "excess"])
    return missed


def _compact(data, keep_curve=False):
    return {k: v for k, v in data.items() if k != "path" and (k != "curve" or keep_curve)}


@lru_cache(maxsize=4)
def _benchmarks(panel, start, stop):
    reference = panel.x[start:stop-6, :, 0]
    passive = np.full_like(reference, 100.)
    return {k: {s: _compact(simulate(panel, start, stop, p, 0, s, passive=k == "passive"), s == "base")
                for s in ("base", "adverse")} for k, p in (("reference", reference), ("passive", passive))}


def _inputs(panel, start, stop):
    # Una sola copia por período para reconstruir todas las decisiones del diario.
    markets = panel.markets
    return dict(symbols=[m.symbol for m in markets], columns=COLUMNS, estimate_bp=ESTIMATE,
                features=panel.x[start:stop-6].reshape(-1, len(COLUMNS)).tolist(),
                open=[[str(c.open) for c in m.candles[start:stop]] for m in markets],
                close=[[str(c.close) for c in m.candles[start-WARM:stop]] for m in markets],
                quote=[[str(c.quote_asset_volume) for c in m.candles[start:stop-6]] for m in markets])


def _evaluate(panel, fold, bounds, rule, outside):
    start, stop = bounds
    pred = info = prediction = None
    if rule:
        pred, info = fit(panel, rule, start, stop)
        prediction = predictive(panel, pred, info, start, stop)
    threshold = rule["threshold"] if rule else 0

    def run(scenario):
        return simulate(panel, start, stop, pred, threshold, scenario)

    base = run("base")
    stress = run("adverse")
    controls = _benchmarks(panel, start, stop)
    m = base["metrics"]
    reference = controls["reference"]
    net = reference["base"]["metrics"]["net"]
    adverse = stress["metrics"]
    m.update(adverse=adverse["net"], reference=net, excess=m["net"]-net, base_risk=m["risk"],
             adverse_excess=adverse["net"]-reference["adverse"]["metrics"]["net"],
             passive=controls["passive"]["base"]["metrics"]["net"], adverse_risk=adverse["risk"],
             risk=m["risk"] or adverse["risk"])
    data = dict(bounds=list(bounds), fit=info, prediction=prediction, stress=_compact(stress),
                forecast=pred.ravel().tolist() if pred is not None else None, **base)
    if outside or rule["number"] == 1:
        data.update(inputs=_inputs(panel, start, stop), benchmarks=controls)
    else:
        data["shared"] = f"i{fold}-1"
    if outside:
        data.update(free=_compact(run("free")), delay=_compact(run("delay")), funded=diagnose(base["path"]),
                    intervals=intervals(base["curve"], reference["base"]["curve"], fold))
    else:
        del data["path"]
    return data


def _result(fold, stage, rule, periods):
    metrics = [w["metrics"] for w in periods]
    outside = stage == "external"
    missed = [[i, state, why] for i, m in enumerate(metrics) for state, why in failures(m, outside)]
    aggregate = {k: fmean(m[k] for m in metrics) for k in
                 ("net", "gross", "costs", "excess", "reference", "passive", "adverse", "adverse_excess",
                  "exposure", "turnover")}
    aggregate.update(count=sum(m["count"] for m in metrics), drawdown=max(m["drawdown"] for m in metrics),
                     stability=fmean(m["net"] > 0 for m in metrics),
                     sharpe=(fmean(m["sharpe"] for m in metrics)
                             if all(m["sharpe"] is not None for m in metrics) else None))
    score = None
    if outside:
        aggregate.update(metrics[0])
    else:
        u = [utility(m) for m in metrics]
        score = fmean(u)-CRITERIA["dispersion"]*pstdev(u)-CRITERIA["complexity_bp"]*rule["complexity"]
        if score <= CRITERIA["minimum_score"]:
            missed.append([None, UNSTABLE, "score"])
    state = next((s for s in (RISK, DATA, COSTS, UNSTABLE) if any(r[1] == s for r in missed)), EVALUATED)
    return dict(fold=fold, stage=stage, rule=rule, windows=periods, metrics=aggregate,
                eligible=not missed, score=score, reasons=missed, state=state, passes=not missed)


def internal(panel, fold, rule):
    if rule not in RULES:
        raise ValueError("Configuración fuera del registro ASD-02.")
    bounds = windows(panel.config["design"], fold)[:2]
    return _result(fold, "internal", rule, [_evaluate(panel, fold, b, rule, False) for b in bounds])


def select(rows):
    if (len(rows) != len(RULES) or len({r["fold"] for r in rows}) != 1 or rows[0]["fold"] not in range(3)
            or any(r["stage"] != "internal" or not isfinite(r["score"]) for r in rows)
            or sorted((r["rule"] for r in rows), key=lambda r: r["number"]) != RULES):
        raise ValueError("Se exige una grilla interior completa y sin duplicados.")
    choices = [r for r in rows if r["eligible"] and r["score"] > CRITERIA["minimum_score"]]
    if not choices:
        return None
    return min(choices, key=lambda r: (-r["score"], r["rule"]["complexity"], r["rule"]["number"]))["rule"]


def external(panel, fold, rule):
    if rule is not None and rule not in RULES:
        raise ValueError("Elección exterior desconocida.")
    bounds = windows(panel.config["design"], fold)[-1]
    return _result(fold, "external", rule, [_evaluate(panel, fold, bounds, rule, True)])


def decision(rows):
    if (any(r["stage"] != "external" or r["fold"] not in range(3) for r in rows)
            or len({r["fold"] for r in rows}) != len(rows)):
        raise ValueError("Se necesitan los exteriores disjuntos de la campaña.")
    if len(rows) < 3:
        return dict(outcome="incomplete", candidate=False)
    failed = [[r["fold"], state, why] for r in rows for state, why in failures(r["metrics"], True)]
    mean = {k: fmean(r["metrics"][k] for r in rows) for k in ("net", "gross", "adverse", "reference", "excess")}
    if mean["adverse"] <= 0:
        failed.append([None, COSTS, "adverse"])
    if all(r["rule"] is None for r in rows):
        outcome = "cash"
    elif not failed:
        outcome = "candidate"
    elif mean["net"] > 0:
        outcome = "insufficient"
    else:
        outcome = "loss" if mean["net"] < 0 else "flat"
    return dict(outcome=outcome, candidate=outcome == "candidate", failed=failed, mean=mean)
