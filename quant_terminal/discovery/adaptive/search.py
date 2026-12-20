"""Muestreo finito por lotes. El único estado de selección son los interiores confirmados."""
from itertools import product
from math import isfinite
from statistics import fmean, pstdev

import numpy as np

from ..config import canonical
from ..evaluation import COSTS, UNSTABLE
from ..futures.funded import diagnose
from ..futures.search import _compact, _result, decision, failures, intervals, utility
from .contract import GRID as SPACE, RECIPE, SEARCH, batches, windows
from .economy import CONTROL, simulate
from .panel import labels, origins


def _grammar():
    clocks = [(int(k),h) for k,values in RECIPE["holding_hours"].items() for h in values]
    models = [(k,level) for k,values in SPACE["models"].items() for level in values]
    rules = product(RECIPE["families"],clocks,SPACE["lookbacks"],models,
                    SPACE["margins_bp"],SPACE["risk_bp"],SPACE["gross_bp"],SPACE["exits"])
    for number,(family,(step,h),w,(model,level),threshold,risk,gross,policy) in enumerate(rules,1):
        columns = RECIPE["families"][family]
        complexity = len(columns)+(0 if model=="rule" else 1 if model=="ridge" else 3*level)
        yield dict(number=number, family=family, step=step, horizon=h, lookback=w, model=model,
                   level=level, threshold=threshold, risk_bp=risk, gross_bp=gross, exit=policy,
                   columns=columns, complexity=complexity)


GRID = tuple(_grammar())


def validate_rule(rule):
    if (type(rule) is not dict or type(n := rule.get("number")) is not int or not 1 <= n <= len(GRID)
            or type(rule.get("ordinal")) is not int or not 1 <= rule["ordinal"] <= SEARCH["candidates_per_fold"]
            or canonical(GRID[n-1] | {"ordinal":rule["ordinal"]}) != canonical(rule)):
        raise ValueError("Configuración fuera de la gramática publicada.")


def _ranked(rows, fold):
    seen, ordinals, complete = set(), set(), []
    for r in rows:
        rule = r["rule"]
        validate_rule(rule)
        if (r["stage"] != "internal" or r["fold"] != fold or rule["number"] in seen
                or rule["ordinal"] in ordinals or rule["ordinal"] > len(rows)):
            raise ValueError("Prefijo interior repetido, incompleto o de otro corte.")
        seen.add(rule["number"])
        ordinals.add(rule["ordinal"])
        if r["pruned"]:
            if r["eligible"] or r["periods"] != 1 or r["score"] is not None:
                raise ValueError("Un ensayo podado no compite por puntuación.")
        elif r["periods"] != RECIPE["inner_count"] or r["score"] is None or not isfinite(r["score"]):
            raise ValueError("La evaluación interior no está completa.")
        else:
            complete.append(r)
    complete.sort(key=lambda r:(not r["eligible"],-r["score"],r["rule"]["complexity"],r["rule"]["ordinal"]))
    return seen, complete


def propose(config, fold, rows):
    windows(config["design"],fold)
    sizes = batches(config)
    boundaries = list(np.cumsum([0]+sizes[:-1]))
    if len(rows) not in boundaries:
        raise ValueError("Se exige cerrar el lote anterior.")
    size = sizes[boundaries.index(len(rows))]
    seen, ranked = _ranked(rows,fold)
    order = np.random.default_rng([config["seed"],fold]).permutation(len(GRID))
    pool = {r["number"]:r for k in order if (r:=GRID[k])["number"] not in seen}
    pick = []

    def take(r):
        pick.append(pool.pop(r["number"]) | {"ordinal":len(rows)+len(pick)+1})

    if not rows:
        for family,step in product(RECIPE["families"], (1,4)):
            cell = [r for r in pool.values() if (r["family"],r["step"])==(family,step)]
            models = {}
            for r in cell:
                models.setdefault((r["model"],r["level"]),r)
            width = size//10
            for r in list(models.values())[:width]:
                take(r)
            if width > len(models):
                take(next(r for r in cell if r["number"] in pool))
    else:
        elite = [r["rule"] for r in ranked[:SEARCH["elite"]]]
        for i in range(size):
            default = next(iter(pool.values()))
            if not elite or (i+1)%5 == 0:
                take(default)
                continue
            guide = elite[(i-i//5)%len(elite)]
            def distance(r):
                return (int((r["model"],r["level"]) != (guide["model"],guide["level"]))
                        +sum(r[k]!=guide[k] for k in ("horizon","lookback","threshold","risk_bp","gross_bp","exit")))
            cell = (r for r in pool.values() if (r["family"],r["step"])==(guide["family"],guide["step"]))
            take(min(cell,key=distance,default=default))
    if len(pick)!=size:
        raise ValueError("La gramática no alcanza para el lote.")
    return pick


def select(config,fold,rows):
    if len(rows)!=sum(batches(config)):
        raise ValueError("No se elige con lotes incompletos.")
    _,ranked = _ranked(rows,fold)
    return next((r["rule"] for r in ranked if r["eligible"] and r["score"]>0),None)


def _rule(family,x):
    if family == "continuation":
        return np.where((x["relative"]>=1)&(x["trend"]*x["log6"]>0), x["log6"], 0)
    if family == "reversion":
        return np.where(abs(x["context"])<=3*x["rms"],-x["vwap"],0)
    if family == "expansion":
        rupture = ((x["position"]>1)&(x["log1"]>0))|((x["position"]<0)&(x["log1"]<0))
        return np.where(rupture&(x["compression"]<1)&(x["relative"]>=1),x["log1"],0)
    if family == "basis":
        return np.where(x["flow"]*x["log1"]>0,x["log1"]-x["basis"],0)
    if family == "context":
        return x["trend"]
    raise ValueError("Familia desconocida.")


def _fit(rule,train,y,test,info):
    from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler
    level = rule["level"]
    model = rule["model"]
    params = dict(max_depth=SPACE["depth"], min_samples_leaf=SPACE["min_leaf"],
                  learning_rate=SPACE["learning_rate"],random_state=RECIPE["seed"],loss="squared_error")
    if model=="ridge":
        estimator = Ridge(alpha=level,solver="cholesky")
    elif model=="boost":
        estimator = GradientBoostingRegressor(n_estimators=level,**params)
    elif model=="hist":
        estimator = HistGradientBoostingRegressor(max_iter=level,max_bins=SPACE["bins"],
                                                   early_stopping=False,**params)
    else:
        raise ValueError("Estimador no autorizado.")
    scale = StandardScaler()
    estimator.fit(scale.fit_transform(train),y)
    info.update(mean=scale.mean_.tolist(),scale=scale.scale_.tolist(),baseline=float(y.mean()))
    if model=="ridge":
        info.update(weights=estimator.coef_.tolist(),intercept=float(estimator.intercept_))
    if model=="boost":
        info["importance"] = estimator.feature_importances_.tolist()
    return estimator.predict(scale.transform(test))


def forecast(panel,rule,start,stop):
    step, h = rule["step"],rule["horizon"]
    x = panel.x[step,rule["lookback"]]
    train = origins(RECIPE["warmup_hours"],start,step)
    test = origins(start,stop,step)
    if not len(train) or not len(test) or stop>len(panel.opens):
        raise ValueError("Prefijo insuficiente para el ajuste.")
    names = rule["columns"]
    info = dict(samples=int(len(train)*len(panel.markets)), last_exit=int(train[-1])+2+h,
                first_origin=int(train[0]),last_origin=int(train[-1]),trained=rule["model"]!="rule")
    inputs = {name:x[name][test//step] for name in names}
    if rule["model"]=="rule":
        pred = _rule(rule["family"],inputs)
    else:
        def matrix(idx):
            return np.column_stack([x[name][idx//step].ravel() for name in names])
        pred = _fit(rule,matrix(train),labels(panel,train,h).ravel(),matrix(test),info)
        pred = pred.reshape(len(test),len(panel.markets))
    if rule["family"]=="context":
        limit = float(np.percentile(x["rms"][train//step],75))
        info["rms_limit"] = limit
        pred = np.where((pred*inputs["context"]>0)&(inputs["rms"]<=limit),pred,0.)
    if not np.isfinite(pred).all():
        raise ValueError("Pronóstico no finito.")
    return pred.round(8),info


def benchmarks(panel,bounds):
    a,b = bounds
    ids = origins(a,b,1)
    recent = panel.x[1,24]["log1"][ids]
    passive = np.full_like(recent,100.)
    result = {"cash":{"base":{"metrics":{"net":0}},"adverse":{"metrics":{"net":0}}}}
    for k,p in (("reference",recent),("passive",passive)):
        result[k] = {s:_compact(simulate(panel,a,b,p,CONTROL,s,passive=k=="passive"),s=="base")
                     for s in ("base","adverse")}
    return result


def control_metrics(controls):
    return dict(reference=controls["reference"]["base"]["metrics"]["net"],
                adverse_reference=controls["reference"]["adverse"]["metrics"]["net"],
                passive=controls["passive"]["base"]["metrics"]["net"],
                curve=controls["reference"]["base"]["curve"])


def _evaluate(panel,fold,bounds,rule,control,outside):
    start,stop = bounds
    pred = fit = prediction = None
    if rule:
        pred,fit = forecast(panel,rule,start,stop)
        y = labels(panel,origins(start,stop,rule["step"]),rule["horizon"])
        prediction = dict(observations=int(y.size),mse=float(np.square(pred-y).mean()),zero=float(np.square(y).mean()),
                          direction=float(np.mean(np.sign(pred)==np.sign(y))))

    def run(scenario):
        return simulate(panel,start,stop,pred,rule or CONTROL,scenario)

    base, stress = run("base"), run("adverse")
    m, adverse = base["metrics"],stress["metrics"]
    m.update(adverse=adverse["net"],reference=control["reference"],excess=m["net"]-control["reference"],
             passive=control["passive"],adverse_excess=adverse["net"]-control["adverse_reference"],
             base_risk=m["risk"],adverse_risk=adverse["risk"],risk=m["risk"] or adverse["risk"])
    data = dict(bounds=list(bounds),fit=fit,prediction=prediction,stress=_compact(stress),
                forecast=pred.ravel().tolist() if pred is not None else None,**base)
    if outside:
        data.update(free=_compact(run("free")),delay=_compact(run("delay")),funded=diagnose(base["path"]),
                    intervals=intervals(base["curve"],control["curve"],fold))
    else:
        del data["path"]
    return data


def _finish(fold,rule,periods,outside=False):
    row = _result(fold,"external" if outside else "internal",rule,periods)
    m = row["metrics"]
    row.update(periods=len(periods),fits=sum(int(w["fit"]["trained"]) for w in periods if w["fit"]),
               predictions=sum(w["prediction"]["observations"] for w in periods if w["prediction"]),
               simulations=4 if outside else 2*len(periods),pruned=False,components={},
               exits=rule["exit"] if rule else None, audit="conciliado")
    if outside:
        return row
    if len(periods)<RECIPE["inner_count"]:
        row.update(score=None,pruned=True,eligible=False,passes=False,
                   reasons=[r for r in row["reasons"] if r[2]!="score"])
        return row
    criteria = RECIPE["selection"]
    metrics = [w["metrics"] for w in periods]
    row["components"] = dict(
        base=10000*criteria["net"]*m["net"],stress=10000*criteria["stress"]*m["adverse"],
        reference=-10000*criteria["reference"]*m["reference"],
        drawdown=-10000*criteria["dd"]*fmean(z["drawdown"] for z in metrics),
        turnover=-criteria["turnover_bp"]*m["turnover"],
        dispersion=-criteria["dispersion"]*pstdev(utility(z) for z in metrics),
        complexity=-criteria["complexity_bp"]*rule["complexity"])
    for k in ("net","excess"):
        if m[k] <= 0:
            row["reasons"].append([None,COSTS if k=="net" else UNSTABLE,k])
            if row["eligible"]:
                row.update(eligible=False,passes=False,state=row["reasons"][-1][1])
    return row


def internal(panel,fold,rule,controls,observe=None):
    validate_rule(rule)
    bounds = windows(panel.config["design"],fold)[:-1]
    if len(panel.opens)!=bounds[-1][1] or len(controls)!=len(bounds):
        raise ValueError("El trabajador interior requiere el prefijo exacto.")
    periods = []
    for i,b in enumerate(bounds):
        w = _evaluate(panel,fold,b,rule,controls[i],False)
        periods.append(w)
        if observe:
            observe(i,w)
        if i==0 and failures(w["metrics"],False):
            break
    return _finish(fold,rule,periods)


def external(panel,fold,rule,control):
    if rule is not None:
        validate_rule(rule)
    bounds = windows(panel.config["design"],fold)[-1]
    if len(panel.opens)!=bounds[1]:
        raise ValueError("El trabajador exterior requiere el prefijo exacto.")
    return _finish(fold,rule,[_evaluate(panel,fold,bounds,rule,control,True)],True)
