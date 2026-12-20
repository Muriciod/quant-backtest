"""Un mismo itinerario para la calibración, la demostración y el coordinador nocturno."""
from decimal import Decimal, localcontext

from quant_backtest.execution import ACCOUNTING_CONTEXT
from ..config import digest
from ..journal import Limit
from . import search
from .contract import ASSETS, RECIPE, SEARCH, batches, windows


def _commitment(log,kind,key,**fields):
    if key in log.slots:
        e = log.slots[key]
        if e["kind"] != kind or digest({k:e[k] for k in fields}) != digest(fields):
            raise ValueError("El prefijo guardado no reproduce la búsqueda.")
    else:
        log.append(kind,key=key,**fields)


def _pending(log,jobs):
    todo = []
    for j in jobs:
        e = log.slots.get(j["key"])
        if not e:
            todo.append(j)
        elif e["kind"] != "finished" or e["task_sha"] != digest(j):
            raise ValueError("Resultado incompatible con su propuesta.")
    return todo


def plan(log):
    """Cada yield es una barrera. Confirmar todas las claves antes de avanzar."""
    config = log.meta["config"]
    for fold in range(3):
        bounds = windows(config["design"],fold)
        start,end = bounds[-1]
        refs = [dict(key=f"b{fold}-{i}",stage="control",fold=fold,period=i,bounds=list(b),
                     end=start,rule=None) for i,b in enumerate(bounds[:-1])]
        if todo := _pending(log,refs):
            yield todo
        controls = [log.slots[r["key"]]["row"]["control"] for r in refs]
        rows = []
        for batch,_ in enumerate(batches(config)):
            rules = search.propose(config,fold,rows)
            key = f"p{fold}-{batch}"
            _commitment(log,"proposed",key,fold=fold,batch=batch,seed=config["seed"],rules=rules,
                        prefix=digest(rows),guides=[r["rule"]["number"] for r in
                        search._ranked(rows,fold)[1][:SEARCH["elite"]]])
            jobs = [dict(key=f'i{fold}-{r["ordinal"]}',fold=fold,stage="internal",rule=r,
                         batch=batch,end=start,controls=controls) for r in rules]
            if todo := _pending(log,jobs):
                yield todo
            for j in jobs:
                e = log.slots[j["key"]]
                if e["seq"] <= log.slots[key]["seq"] or e["row"]["rule"] != j["rule"]:
                    raise ValueError("Propuesta interior fuera de orden.")
                rows.append(e["row"])
        chosen = search.select(config,fold,rows)
        slot = f"s{fold}"
        _commitment(log,"selected",slot,fold=fold,rule=chosen,rule_sha=digest(chosen),prefix=digest(rows))
        ref = dict(key=f"b{fold}-3",stage="control",fold=fold,period=3,bounds=list(bounds[-1]),end=end,rule=None)
        if todo := _pending(log,[ref]):
            yield todo
        control = log.slots[ref["key"]]
        if control["seq"] <= log.slots[slot]["seq"]:
            raise ValueError("Referencia exterior previa a la elección.")
        job = dict(key=f"e{fold}",stage="external",fold=fold,rule=chosen,
                   control=control["row"]["control"],end=end)
        if todo := _pending(log,[job]):
            yield todo
        e = log.slots[job["key"]]
        if e["seq"] <= control["seq"] or e["row"]["rule"] != chosen:
            raise ValueError("Evaluación exterior no autorizada.")


def dispatch(log,job,usage,token):
    count = sum(e["kind"]=="training" and e["fold"]==job["fold"] for e in log.events)
    if count >= SEARCH["max_attempts"]:
        raise Limit("Límite de intentos por corte, incluidas interrupciones.")
    if job["key"] in log.slots:
        raise ValueError("Ya se confirmó el ensayo.")
    log.append("training",trial=job["key"],stage=job["stage"],fold=job["fold"],rule=job["rule"],
               batch=job.get("batch"),attempt=count+1,task_sha=digest(job),usage=usage,token=token,
               seed=log.meta["config"]["seed"],end=job["end"])


def evaluate(panel,job,callback=None):
    if len(panel.opens)!=job["end"]:
        raise ValueError("El prefijo del trabajador no coincide con su etapa.")
    if job["stage"]=="control":
        return search.benchmarks(panel,job["bounds"])
    if job["stage"]=="internal":
        def send(i,w):
            callback(dict(period=i,metrics=w["metrics"],fit=w["fit"],prediction=w["prediction"],
                          bounds=w["bounds"],full_sha=digest(w)))
        return search.internal(panel,job["fold"],job["rule"],job["controls"],send if callback else None)
    if job["stage"]=="external":
        return search.external(panel,job["fold"],job["rule"],job["control"])
    raise ValueError("Etapa no registrada.")


def observe(log,job,part,usage,token):
    i = part["period"]
    cuts = windows(log.meta["config"]["design"],job["fold"])[:-1]
    if job["stage"]!="internal" or type(i) is not int or not 0<=i<len(cuts) or part["bounds"]!=list(cuts[i]):
        raise ValueError("Observación interior fuera del calendario.")
    key = f'o{job["fold"]}-{job["rule"]["ordinal"]}-{i}'
    if key in log.slots:
        if digest(log.slots[key]["part"])!=digest(part):
            raise ValueError("Cambió una observación interior al reintentar.")
        log.append("rechecked",trial=job["key"],period=i,token=token,usage=usage)
    else:
        log.append("observed",key=key,trial=job["key"],part=part,token=token,usage=usage)


def _inputs(panel, bounds):
    # Una copia por ventana, compartida entre todas las reglas de esa cuenta.
    a,b = bounds
    features = {f"{step}-{w}":{k:v[a//step:b//step].tolist() for k,v in data.items()}
                for (step,w),data in panel.x.items()}
    return dict(features=features, symbols=[m.symbol for m in panel.markets],
                open=[[str(t.open) for t in m.candles[a:b]] for m in panel.markets],
                high=[[str(t.high) for t in m.candles[a:b]] for m in panel.markets],
                low=[[str(t.low) for t in m.candles[a:b]] for m in panel.markets],
                close=[[str(t.close) for t in m.candles[a-24:b]] for m in panel.markets],
                quote=[[str(t.quote_asset_volume) for t in m.candles[a:b]] for m in panel.markets])


def commit(log,job,data,usage,*,panel=None,compact=False):
    key = job["key"]
    if job["stage"]=="control":
        control = search.control_metrics(data)
        if job["period"]!=3:
            control.pop("curve")
        row = dict(fold=job["fold"],stage="control",control=control,simulations=4,
                   reference=data["reference"]["base"]["metrics"],passive=data["passive"]["base"]["metrics"])
        if not compact:
            data = dict(controls=data,inputs=_inputs(panel,job["bounds"]),bounds=job["bounds"])
    else:
        if (data["fold"],data["stage"],data["rule"])!=(job["fold"],job["stage"],job["rule"]):
            raise ValueError("Respuesta fuera de secuencia.")
        row = {k:v for k,v in data.items() if k!="windows"}
        if job["stage"]=="external":
            with localcontext(ACCOUNTING_CONTEXT):
                net = sum((Decimal(t["net"]) for t in data["windows"][0]["trades"]
                           if t["asset"]==ASSETS[0]+"USDT"),Decimal(0))
                row["first_asset_usdt"] = str(net)
    if compact:
        data = dict(full_sha=digest(data),periods=[w["metrics"] for w in data.get("windows",[])])
    log.append("finished",key=key,stage=job["stage"],fold=job["fold"],task_sha=digest(job),
               row=row,detail=data,usage=usage)


def results(log):
    rows = [e["row"] for e in log.slots.values() if e["kind"]=="finished"]
    inside = [r for r in rows if r["stage"]=="internal"]
    outside = [log.slots[f"e{i}"]["row"] for i in range(3)]
    n = sum(batches(log.meta["config"]))
    if len(inside)!=3*n or len(rows)!=3*(n+5):
        raise ValueError("Faltan configuraciones o controles.")
    return dict(decision=search.decision(outside),unique=len({r["rule"]["number"] for r in inside}),
                evaluated=len(inside),pruned=sum(r["pruned"] for r in inside),
                simulations=sum(r["simulations"] for r in rows),fits=sum(r.get("fits",0) for r in rows),
                predictions=sum(r.get("predictions",0) for r in rows),
                operations=sum(r["metrics"]["count"] for r in inside),
                selected=[r["rule"]["number"] if r["rule"] else None for r in outside],
                outer=[r["metrics"] for r in outside],favorable=sum(r["passes"] for r in outside),
                first_asset_usdt=[r["first_asset_usdt"] for r in outside])


def fingerprints(log):
    return {k:e["sha"] if e["kind"]=="finished" else digest({a:v for a,v in e.items() if a not in ("at","seq")})
            for k,e in sorted(log.slots.items()) if e["kind"] in ("proposed","selected","finished")}
