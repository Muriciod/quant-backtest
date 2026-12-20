"""Gramática cerrada, lotes y decisión de ASD-04. Solo consumen interiores del corte."""
from collections import Counter, defaultdict
from decimal import Decimal as D
from functools import lru_cache
from itertools import product
from math import isfinite
from statistics import fmean, pstdev

import numpy as np

from ..adaptive import search as parent
from ..adaptive.contract import GRID as PREVIOUS, RECIPE, RECIPE_SHA, windows
from ..adaptive.economy import CONTROL
from ..adaptive.panel import origins, labels
from ..config import canonical, digest
from ..evaluation import DATA, COSTS, EVALUATED, RISK, UNSTABLE
from ..futures.search import _compact
from . import economy
from .panel import METHODS, METHODS_SHA, cache_stats, forecast, mechanism, predict

SPACE, SEARCH, FILTER = (METHODS[k] for k in ("grid", "search", "selection"))
if METHODS["parent_sha256"] != RECIPE_SHA or SPACE["estimator_seed"] != RECIPE["seed"]:
    raise ValueError("El contrato del predictor no coincide con ASD-04.")


def _grammar():
    clocks = [(int(k),h) for k,values in RECIPE["holding_hours"].items() for h in values]
    models = [(k,v) for k,values in PREVIOUS["models"].items() for v in values]
    combos = product(RECIPE["families"], clocks, PREVIOUS["lookbacks"], models, SPACE["margins_bp"],
                     PREVIOUS["exits"], SPACE["contexts"], SPACE["sides"])
    for n,(family,(step,h),w,(model,level),margin,policy,context,side) in enumerate(combos,1):
        columns = RECIPE["families"][family]
        cost = len(columns) + (0 if model=="rule" else 1 if model=="ridge" else 3*level)
        yield dict(number=n, family=family, step=step, horizon=h, lookback=w, model=model, level=level,
                   threshold=margin, risk_bp=SPACE["risk_bp"], gross_bp=SPACE["gross_bp"], exit=policy,
                   columns=columns, context=context, side=side,
                   complexity=cost+(context!="any")+(side!="both")+(policy=="atr"))


GRID = tuple(_grammar())
SIZE = len(GRID)
if SIZE != SPACE["size"]:
    raise ValueError("El espacio de búsqueda no coincide con el registro.")


def _cell(rule):
    return tuple(rule[k] for k in SEARCH["strata"])


def catalog():
    return dict(Counter("/".join(map(str, _cell(r))) for r in GRID))


def validate_rule(rule):
    if (type(rule) is not dict or type(n:=rule.get("number")) is not int or not 1 <= n <= SIZE
            or type(i:=rule.get("ordinal")) is not int or not 1 <= i <= SEARCH["max_attempts_per_fold"]
            or canonical(rule) != canonical(GRID[n-1]|{"ordinal":i})):
        raise ValueError("Configuración no registrada en ASD-04.")


def _rank(rows, fold):
    seen, ordinals, complete = set(), set(), []
    for row in rows:
        rule = row["rule"]
        validate_rule(rule)
        if (row["stage"] != "internal" or row["fold"] != fold or rule["number"] in seen or
                rule["ordinal"] in ordinals or rule["ordinal"] > len(rows)):
            raise ValueError("Solo se admite un prefijo interior íntegro del mismo corte.")
        seen.add(rule["number"])
        ordinals.add(rule["ordinal"])
        if row["pruned"]:
            if row["eligible"] or row["score"] is not None or row["periods"]!=1:
                raise ValueError("Poda incompatible con el resultado.")
        elif (row["periods"]!=3 or row["score"] is None or not isfinite(row["score"])
              or row["eligible"] and row["score"]<=0):
            raise ValueError("Resultado interior incompleto o inválido.")
        else:
            complete.append(row)
    complete.sort(key=lambda row:(not row["eligible"], -row["score"],
                                  row["rule"]["complexity"], row["rule"]["ordinal"]))
    return seen, complete


@lru_cache(maxsize=1)
def _order(seed, fold):
    rng = np.random.default_rng([seed,fold])
    groups = defaultdict(list)
    for i in rng.permutation(SIZE):
        r = GRID[i]
        groups[_cell(r)].append(r["number"])
    return dict(groups)


def propose(config, fold, rows, size):
    windows(config["design"],fold)
    if type(size) is not int or size<1 or len(rows)+size>min(SIZE,SEARCH["max_attempts_per_fold"]):
        raise ValueError("Se agotó el cupo de configuraciones.")
    seen, ranked = _rank(rows,fold)
    groups = _order(config["seed"],fold)
    pool = {k:[i for i in group if i not in seen] for k,group in groups.items()}
    coverage = {k:len(groups[k])-len(v) for k,v in pool.items()}
    elite, histories, similar = [], set(), set()
    for row in ranked:
        if row["signature"] not in histories and row["similarity"] not in similar:
            elite.append(_cell(row["rule"]))
            histories.add(row["signature"])
            similar.add(row["similarity"])
            if len(elite)==SEARCH["elite"]:
                break
    cells = list(groups)
    rules = []
    guided, exploratory = 0, len(rows)//5
    for i in range(size):
        mode = SEARCH["cycle"][i%len(SEARCH["cycle"])] if rows else "coverage"
        key = None
        if mode=="elite" and elite:
            key = elite[guided%len(elite)]
            guided += 1
        elif mode=="explore":
            key = cells[exploratory%len(cells)]
            exploratory += 1
        if not pool.get(key):
            key = min((k for k,v in pool.items() if v), key=coverage.get)
        coverage[key] += 1
        rules.append(GRID[pool[key].pop()-1]|{"ordinal":len(rows)+i+1})
    return rules


def select(config, fold, rows, total):
    windows(config["design"],fold)
    if type(total) is not int or len(rows)!=total or not 1<=total<=SEARCH["max_attempts_per_fold"]:
        raise ValueError("No se puede seleccionar con cupo incompleto.")
    _, ranked = _rank(rows,fold)
    return next((r["rule"] for r in ranked if r["eligible"]),None)


def _violations(window, i, outside=False):
    c = METHODS["outer"] if outside else FILTER
    reasons = []
    for m in (window["metrics"],window["stress"]["metrics"]):
        if any(not isfinite(m[k]) for k in ("net","drawdown","drawdown_capital","max_exposure")):
            raise ValueError("Métrica económica no finita.")
        if m["risk"] or m["drawdown"] >= float(RECIPE["risk"]["freeze"]) or m["max_exposure"]>1:
            reasons.append([i,RISK,"risk"])
        if m["count"]<c["min_trades"]:
            reasons.append([i,DATA,"count"])
        if m["days"]<c["min_days"]:
            reasons.append([i,DATA,"days"])
    return [r for j,r in enumerate(reasons) if r not in reasons[:j]]


def score(periods, complexity, *, outside=False):
    if not 1<=len(periods)<=(1 if outside else RECIPE["inner_count"]):
        raise ValueError("Número de ventanas inválido.")
    reasons = [r for i,w in enumerate(periods) for r in _violations(w,i,outside)]
    base = [w["metrics"] for w in periods]
    adverse = [w["stress"]["metrics"] for w in periods]
    b = [m["net"]*10000 for m in base]
    a = [m["net"]*10000 for m in adverse]
    dd = max(m["drawdown_capital"] for m in base+adverse)*10000
    profit, days = [], Counter()
    for i,w in enumerate(periods):
        for t in w["trades"]:
            net = D(t["net"])
            if net>0:
                profit.append(net)
                days[i,t["exit"]//86400] += net
    gains = sum(profit)
    top = float(sum(sorted(profit,reverse=True)[:3])/gains) if gains else None
    best_day = float(max(days.values())/gains) if gains else None
    parts, value = {}, None
    pruned = not outside and len(periods)!=3
    if not pruned:
        if top is None or top>FILTER["max_top3"]:
            reasons.append([None,UNSTABLE,"concentration"])
        if best_day is None or best_day>FILTER["max_day"]:
            reasons.append([None,UNSTABLE,"dependency"])
        if fmean(b)<=0:
            reasons.append([None,COSTS,"net"])
        if not outside:
            if fmean(a)<=0:
                reasons.append([None,COSTS,"adverse"])
            if sum(v>0 for v in b)<FILTER["positive_windows"]:
                reasons.append([None,UNSTABLE,"consistency"])
            for field,cutoff in (("count","pooled_trades"), ("days","pooled_days")):
                if any(sum(m[field] for m in group)<FILTER[cutoff] for group in (base,adverse)):
                    reasons.append([None,DATA,"pooled_"+field])
            parts = dict(floor=min(fmean(a),fmean(b)), drawdown=-FILTER["dd"]*dd,
                         dispersion=-FILTER["dispersion"]*pstdev(b),
                         complexity=-FILTER["complexity_bp"]*complexity)
            value = sum(parts.values())
            if value<=FILTER["minimum_score"]:
                reasons.append([None,UNSTABLE,"score"])
    state = next((s for s in (RISK,DATA,COSTS,UNSTABLE) if any(r[1]==s for r in reasons)),EVALUATED)
    return dict(score=value,components=parts,eligible=not reasons and not pruned,pruned=pruned,reasons=reasons,
                state=state,concentration=top,day_share=best_day,worst_dd=dd/10000,
                positive_both=sum(x>0 and y>0 for x,y in zip(b,a)))


def intervals(curve, controls, fold):
    return economy.intervals(curve,controls,fold,METHODS["bootstrap"])


benchmarks = parent.benchmarks


def control_metrics(controls):
    return parent.control_metrics(controls)|dict(passive_curve=controls["passive"]["base"]["curve"])


def _evaluate(panel, fold, bounds, rule, control, outside):
    start,stop = bounds
    fit = prediction = pred = filters = None
    regimes = {}
    if rule:
        pred,fit,regimes,filters,ungated = predict(panel,rule,start,stop)
        idx = origins(start,stop,rule["step"])
        y = labels(panel,idx,rule["horizon"])
        recent = panel.x[rule["step"],rule["lookback"]]["log1"][idx//rule["step"]]
        active = pred!=0
        prediction = dict(observations=int(y.size),mse=float(np.square(pred-y).mean()),
                          zero=float(np.square(y).mean()),recent=float(np.square(recent-y).mean()),
                          flat=int((~active).sum()), direction=(float(np.mean(np.sign(pred[active])==
                          np.sign(y[active]))) if active.any() else None))

    def run(scenario, values=pred):
        return economy.simulate(panel,start,stop,values,rule or CONTROL,scenario)

    base, stress = run("base"),run("adverse")
    m, other = base["metrics"],stress["metrics"]
    m.update(adverse=other["net"],reference=control["reference"],excess=m["net"]-control["reference"],
             passive=control["passive"],adverse_excess=other["net"]-control["adverse_reference"],
             base_risk=m["risk"],adverse_risk=other["risk"],risk=m["risk"] or other["risk"])
    w = dict(bounds=list(bounds),fit=fit,prediction=prediction,regimes=regimes,filters=filters,
             stress=_compact(stress),forecast=pred.ravel().tolist() if pred is not None else None,**base)
    if not outside:
        del w["path"]
        return w
    curves = dict(reference=control["curve"],passive=control["passive_curve"])
    w["simulations"] = 4
    if rule:
        signals = {"selected":pred}
        for k,signal in (("ablation",ungated), ("mechanism",mechanism(panel,rule,start,stop))):
            same = next((key for key,v in signals.items() if np.array_equal(signal,v)),None)
            if same:
                shared = {"base":_compact(base,True),"adverse":w["stress"]} if same=="selected" else w[same]
                w[k] = dict(base=shared["base"],adverse=shared["adverse"],shared=same)
            else:
                w[k] = {s:_compact(run(s,signal),s=="base") for s in ("base","adverse")}
                w["simulations"] += 2
            curves[k] = w[k]["base"]["curve"]
            w[k]["forecast"] = signal.ravel().tolist()
            signals[k] = signal
    bands = intervals(base["curve"],curves,fold)
    w.update(free=_compact(run("free")),delay=_compact(run("delay")),funded=economy.funded(base["path"]),
             blocks=bands,intervals=bands[str(METHODS["bootstrap"]["primary"])])
    return w


def _finish(fold,rule,periods,*,detail,outside=False):
    result = score(periods, rule["complexity"] if rule else 0, outside=outside)
    metrics = [w["metrics"] for w in periods]
    m = metrics[0].copy() if outside else {k:fmean(x[k] for x in metrics) for k in (
        "net","gross","costs","excess","reference","passive","adverse","adverse_excess","exposure","turnover")}
    m.update(count=sum(x["count"] for x in metrics),drawdown=max(x["drawdown"] for x in metrics),
             stability=fmean(x["net"]>0 for x in metrics),
             sharpe=(fmean(x["sharpe"] for x in metrics) if all(x["sharpe"] is not None for x in metrics) else None),
             **{k:result[k] for k in ("concentration","day_share","worst_dd","positive_both")})
    fills = [[(t["asset"],t["signal"],t["entry"],t["qty"],t["entry_fill"],t["exit"],t["exit_fill"],t["reason"])
              for t in w["trades"]] for w in periods]
    coarse = [sorted({(t["asset"],t["entry"]//86400,D(t["qty"])>0) for t in w["trades"]}) for w in periods]
    summaries = [dict(bounds=w["bounds"], metrics=w["metrics"], adverse=w["stress"]["metrics"],
                      prediction=w["prediction"], regimes=w["regimes"], veto=w["veto"],
                      adverse_veto=w["stress"]["veto"]) for w in periods]
    row = dict(fold=fold, stage="external" if outside else "internal",rule=rule,metrics=m,
               periods=len(periods),fits=sum(int(w["fit"]["trained"]) for w in periods if w["fit"]),
               predictions=sum(w["prediction"]["observations"] for w in periods if w["prediction"]),
               simulations=periods[0]["simulations"] if outside else 2*len(periods),passes=result["eligible"],
               exits=rule["exit"] if rule else None, audit="conciliado",signature=digest(fills),
               similarity=digest(coarse),forecast_sha=digest([w["forecast"] for w in periods]),
               summaries=summaries,windows_sha=digest(periods),**result)
    if detail:
        row["windows"] = periods
    return row


def internal(panel,fold,rule,controls,*,detail=False,prune=True):
    validate_rule(rule)
    bounds = windows(panel.config["design"],fold)[:-1]
    if len(panel.opens)!=bounds[-1][1] or len(controls)!=len(bounds):
        raise ValueError("El trabajador interior requiere el prefijo exacto.")
    if not prune and panel.config["design"]=="history":
        raise ValueError("Solo se audita la poda en el laboratorio ficticio.")
    periods = []
    for i,b in enumerate(bounds):
        w = _evaluate(panel,fold,b,rule,controls[i],False)
        periods.append(w)
        if prune and i+1==SEARCH["prune_after"] and _violations(w,i):
            break
    return _finish(fold,rule,periods,detail=detail)


def external(panel,fold,rule,control):
    if rule is not None:
        validate_rule(rule)
    bounds = windows(panel.config["design"],fold)[-1]
    if len(panel.opens)!=bounds[1]:
        raise ValueError("El trabajador exterior requiere el prefijo exacto.")
    w = _evaluate(panel,fold,bounds,rule,control,True)
    return _finish(fold,rule,[w],detail=True,outside=True)


def decision(rows):
    if (any(r["stage"]!="external" or r["fold"] not in range(3) for r in rows)
            or len({r["fold"] for r in rows})!=len(rows)):
        raise ValueError("Se exige un único exterior por corte.")
    if len(rows)!=METHODS["outer"]["required"]:
        return dict(outcome="incomplete",candidate=False)
    failed = [[r["fold"],state,why] for r in rows for _,state,why in r["reasons"]]
    failed += [[r["fold"],DATA,"cash"] for r in rows if r["rule"] is None]
    mean = {k:fmean(r["metrics"][k] for r in rows) for k in ("net","gross","adverse","reference","excess","passive")}
    if mean["adverse"]<=0:
        failed.append([None,COSTS,"adverse"])
    if all(r["rule"] is None for r in rows):
        outcome = "cash"
    elif not failed:
        outcome = "candidate"
    elif mean["net"]>0:
        outcome = "insufficient"
    else:
        outcome = "loss" if mean["net"]<0 else "flat"
    return dict(outcome=outcome,candidate=outcome=="candidate",failed=failed,mean=mean)
