"""Selección ASD-05. Los únicos precios visibles son los del prefijo del trabajo."""
from math import ceil
from statistics import fmean, pstdev

import numpy as np

from quant_backtest.bootstrap import block_starts
from ..adaptive.contract import first
from ..config import digest
from .contract import ASSETS, PLAN, RECIPE, windows

S = RECIPE["selection"]


def order(r):
    return (-r["score"],r["rule"]["complexity"],r["ordinal"])


def propose(spec,fold,steps,rows,seen,offset,size):
    from .composer import propose as draw
    parents = sorted((r for r in rows if r["score"] is not None),key=order)[:PLAN["elite"]]
    rules,duplicates = [],[]
    while len(rules)<size:
        i = offset+len(rules)+len(duplicates)
        if i>=80000:
            raise ValueError("Propuestas agotadas en este corte.")
        parent = parents[(i//2)%len(parents)]["rule"] if i%2 and parents and not 28<=i<38 else None
        rule = draw(spec["seed"],fold,i,steps,parent)
        key = digest(rule)
        if key in seen:
            duplicates.append([i,key])
        else:
            seen.add(key)
            rules.append(dict(ordinal=i,rule=rule))
    return dict(rules=rules,duplicates=duplicates)


def selected(rows):
    return min((r for r in rows if r["eligible"]),key=order,default=None)


def unsafe(m):
    return any(m[k] for k in ("risk","liquidations","indeterminate","insolvent")) or m["drawdown"]>=S["max_dd"]


def score(periods,complexity,outer=False):
    reasons = []
    groups = [[w[k] for w in periods] for k in ("base","adverse")]
    if any(unsafe(m) for g in groups for m in g):
        reasons.append("riesgo")
    b,a = [[m["net"]*10000 for m in g] for g in groups]
    result = dict(eligible=False,pruned=not outer and len(periods)<3,reasons=reasons,
                  net=fmean(b)/10000,stress=fmean(a)/10000,score=None)
    if result["pruned"]:
        return result
    required = S["outer_trades"] if outer else max(S["min_trades"],ceil(
        S["share"]*sum(w["info"]["opportunities"] for w in periods)))
    if min(sum(m["count"] for m in g) for g in groups)<required:
        reasons.append("actividad")
    if min(sum(m["days"] for m in g) for g in groups)<S["outer_days" if outer else "min_days"]:
        reasons.append("días")
    concentration = [m["concentration"] for m in groups[0] if m["concentration"] is not None]
    if not concentration or fmean(concentration)>S["concentration"]:
        reasons.append("concentración")
    if fmean(b)<=0:
        reasons.append("neto")
    if not outer:
        if fmean(a)<=0:
            reasons.append("estrés")
        if sum(x>0 for x in b)<S["min_positive"]:
            reasons.append("consistencia")
        dd = max(m["drawdown_capital"] for g in groups for m in g)*10000
        parts = dict(floor=min(fmean(a),fmean(b)),dd=-S["dd"]*dd,
                     dispersion=-S["dispersion"]*pstdev(b),complexity=-S["complexity"]*complexity)
        result.update(parts=parts,score=sum(parts.values()))
        if result["score"]<=0:
            reasons.append("score")
    return result | dict(eligible=not reasons,required=required)


def window(panel,spec,bounds,rule,stats,*,detail=False,diagnose=False,oracle=None,traces=None):
    from . import composer, margin
    r = rule or composer.baseline()
    step = r["step"]
    start,stop = [h*60//step for h in bounds]
    ts = int(first(spec["design"]).timestamp()*1000)
    if oracle is not None:
        pred,info = oracle,dict(opportunities=int(np.count_nonzero(oracle)))
    elif rule:
        pred,_,info = composer.signals(panel,r,start,stop)
        info = info.copy()
        for k in ("hits","fits","predictions","misses"):
            stats[k] += info.pop(k,0)
    else:
        pred,info = np.zeros((stop-start,5)),dict(opportunities=0)
    out = dict(bounds=list(bounds),info=info)
    for scenario in (("base","adverse","free","delay") if diagnose else ("base","adverse")):
        stats["simulations"] += 1
        account = margin.simulate(panel.frames[step],start,stop,pred,r,scenario,detail,ts)
        out[scenario] = account["metrics"]
        if traces is not None:
            traces.append(account["trajectory"])
        out[scenario+"_veto"] = account["veto"]
        if detail:
            out[scenario+"_detail"] = {k:v for k,v in account.items() if k not in ("metrics","veto")}
    return out


def internal(panel,spec,fold,rule,stats,detail=False,*,calibration=False):
    periods = []
    traces = []
    for bounds in windows(spec["design"],fold)[:-1]:
        w = window(panel,spec,bounds,rule,stats,detail=detail,traces=traces)
        periods.append(w)
        if any(unsafe(w[k]) for k in ("base","adverse")):
            break
    # La calibración publicada identifica filas por métricas. Ninguna firma decide una elección.
    signature = digest([[w[k] for k in ("base","adverse")] for w in periods] if calibration else traces)
    return dict(rule=rule,fold=fold,signature=signature,periods=periods,
                **score(periods,rule["complexity"]))


def audit(panel,spec,job,stats):
    from .composer import controls
    rule,fold = job["rule"],job["fold"]
    row = internal(panel,spec,fold,rule,stats,True)
    details = [{k:w.pop(k) for k in list(w) if k.endswith("_detail")} for w in row["periods"]]
    if digest(row)!=job["expected"]:
        raise ValueError("Falló la reconstrucción del ensayo.")
    row.update(details=details,controls={},specialized=False)
    if job["key"].startswith("f"):
        for name,control in controls(rule).items():
            test = internal(panel,spec,fold,control,stats)
            row["controls"][name] = test
            if name=="generalist":
                row["specialized"] = not test["pruned"] and row["stress"]>test["stress"]
    return row


def intervals(curve,control,fold):
    if [r[0] for r in curve]!=[r[0] for r in control] or not np.all(np.diff([r[0] for r in curve])==86400):
        raise ValueError("Se requieren días contiguos y alineados.")
    delta,ref = [np.diff([r[1] for r in a]) for a in (curve,control)]
    data = np.column_stack((delta,delta-ref))
    plan = RECIPE["bootstrap"]
    bands = {}
    for days in plan["days"]:
        if days>=len(delta):
            continue
        start = block_starts(len(delta),days,plan["draws"],plan["seed"]+fold)
        idx = (start[:,:,None]+np.arange(days)).reshape(len(start),-1)[:,:len(delta)]
        ci = np.percentile(data[idx].mean(axis=1),plan["percentiles"],axis=0)
        bands[str(days)] = dict(net=ci[:,0].tolist(),excess=ci[:,1].tolist())
    return bands


def external(panel,spec,fold,rule,stats,detail=True):
    from .composer import baseline
    bounds = windows(spec["design"],fold)[-1]
    w = window(panel,spec,bounds,rule,stats,detail=detail,diagnose=detail)
    row = dict(rule=rule,fold=fold,window=w,**score([w],0,True))
    if detail:
        ema = window(panel,spec,bounds,baseline(),stats,detail=True)
        row["ema"] = {k:ema[k] for k in ("base","adverse")}
        row["intervals"] = intervals(w["base_detail"]["curve"],ema["base_detail"]["curve"],fold)
    return row


def decision(rows):
    if [r["fold"] for r in rows]!=[0,1,2]:
        raise ValueError("Faltan exteriores sellados.")
    net,stress = (fmean(r[k] for r in rows) for k in ("net","stress"))
    simple = all(r["net"]>0 and r["rule"] for r in rows) and stress>0
    return dict(candidate=simple and all(r["eligible"] for r in rows),economic=simple,
                mean=net,adverse=stress,cash=sum(r["rule"] is None for r in rows),
                failed=[r["reasons"] if r["rule"] else ["efectivo"] for r in rows])
