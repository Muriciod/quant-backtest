"""Barreras por lote. Se reconstruye la búsqueda en orden de propuesta, nunca de llegada."""
from contextlib import closing
from dataclasses import replace
import sys

from ..adaptive import panel
from ..adaptive.campaign import _commitment, _inputs
from ..config import digest
from ..journal import Limit, _decode, _open
from . import calibration, search
from .contract import batches, experiment, windows


class Charges:
    def __init__(self,events=()):
        self.attempts = [0]*3
        self.proposals = [0]*3
        for e in events:
            if e["kind"]=="training" and e["stage"]=="internal":
                self.charge(e["fold"],1,0)
            if e["kind"]=="proposed":
                self.charge(e["fold"],0,e["count"])

    def charge(self,fold,attempts,proposals):
        if (type(fold) is not int or not 0<=fold<3 or min(attempts,proposals)<0
                or self.attempts[fold]+attempts>40000 or self.proposals[fold]+proposals>80000):
            raise Limit("Cupo de intentos o propuestas agotado, incluidos los reintentos.")
        self.attempts[fold] += attempts
        self.proposals[fold] += proposals


def assemble(spec):
    if spec["source"]=="synthetic":
        base = dict(source="fictitious",scenario="iid",design=spec["design"],seed=spec["seed"])
        series = calibration.synthetic(spec)
    elif spec["source"]=="asd04" and spec["design"]=="history":
        if not getattr(sys,"frozen",False) or spec!=experiment(spec,spec.get("preset")):
            raise ValueError("La preparación histórica exige el EXE y la receta publicada.")
        from .inputs import verified_series
        base = dict(source="asd03")
        series = verified_series()
    else:
        raise ValueError("Fuente fuera del registro.")
    return replace(panel.assemble(base,series),config=spec)


def trials(log,fold=None,prefix=""):
    with closing(_open(log.path)) as db:
        pattern = prefix+"i"+("?" if fold is None else str(fold))+"-*"
        for key,blob in db.execute("SELECT slot,payload FROM events WHERE slot GLOB ? ORDER BY seq",(pattern,)):
            yield key,_decode(blob,log.slots[key]["sha"])


def evaluate(cut,job):
    if len(cut.opens)!=job["end"]:
        raise ValueError("Prefijo incompatible con el trabajo.")
    f,stage = job["fold"],job["stage"]
    if stage=="control":
        return search.benchmarks(cut,job["bounds"])
    if stage=="external":
        return search.external(cut,f,job["rule"],job["control"])
    if stage not in ("internal","audit"):
        raise ValueError("Etapa fuera de contrato.")
    return search.internal(cut,f,job["rule"],job["controls"],detail=stage=="audit")


def commit(log,cut,job,row,performance):
    key,stage = job["key"],job["stage"]
    if stage=="control":
        row = dict(controls=row,bounds=job["bounds"],inputs=_inputs(cut,job["bounds"]))
    elif row["fold"]!=job["fold"] or row["rule"]!=job["rule"]:
        raise ValueError("Respuesta incompatible con el despacho.")
    if stage=="audit":
        if (digest(row["windows"])!=row["windows_sha"] or
                digest({k:v for k,v in row.items() if k!="windows"})!=job["expected"]):
            raise ValueError("La reconstrucción del ensayo no coincide.")
    rank = {k:row[k] for k in ("pruned","periods","eligible","score","signature","similarity")} if stage=="internal" else None
    if rank:
        rank.update(net=row["metrics"]["net"],reason=row["reasons"][0][-1] if row["reasons"] else None,
                    family=row["rule"]["family"],number=row["rule"]["number"])
    log.append("finished",key=key,detail=row,task_sha=digest(job),performance=performance,rank=rank)


def _pending(log,jobs,after):
    todo = []
    for j in jobs:
        e = log.slots.get(j["key"])
        if e is None:
            todo.append(j)
        elif e["kind"]!="finished" or e["task_sha"]!=digest(j) or e["seq"]<=after:
            raise ValueError("Prefijo de resultados fuera de secuencia.")
    return todo


def _control(log,key):
    return search.control_metrics(log.detail(key)["controls"])


def plan(log,spec,charges,prefix=""):
    sizes = batches(spec,log.meta["budget"]["scale"])
    choices = []
    barrier = log.slots[prefix+"panel"]["seq"]
    for fold in range(3):
        bounds = windows(spec["design"],fold)
        start = bounds[-1][0]
        refs = [dict(key=f"{prefix}b{fold}-{i}",stage="control",fold=fold,bounds=list(b),end=start)
                for i,b in enumerate(bounds[:-1])]
        if todo:=_pending(log,refs,barrier):
            yield todo
        controls = [_control(log,r["key"]) for r in refs]
        for c in controls:
            c.pop("curve")
            c.pop("passive_curve")
        barrier = max(log.slots[r["key"]]["seq"] for r in refs)
        rows = []
        for batch,size in enumerate(sizes):
            key = f"{prefix}p{fold}-{batch}"
            rules = search.propose(spec,fold,rows,size)
            fields = dict(fold=fold,batch=batch,count=size,seed=spec["seed"])
            if key not in log.slots:
                charges.charge(fold,0,size)
                log.append("proposed",key=key,detail=rules,**fields)
            event = log.slots[key]
            if (event["seq"]<=barrier or event["sha"]!=digest(rules)
                    or any(event[k]!=v for k,v in fields.items())):
                raise ValueError("El lote no reproduce las propuestas registradas.")
            jobs = [dict(key=f'{prefix}i{fold}-{r["ordinal"]}',stage="internal",fold=fold,end=start,
                         rule=r,batch=batch,controls=controls) for r in rules]
            if todo:=_pending(log,jobs,event["seq"]):
                yield todo
            for job in jobs:
                e = log.slots[job["key"]]
                if e["task_sha"]!=digest(job):
                    raise ValueError("El registro no corresponde a la propuesta.")
                rows.append(e["rank"]|dict(rule=job["rule"],fold=fold,stage="internal"))
                barrier = max(barrier,e["seq"])
        rule = search.select(spec,fold,rows,sum(sizes))
        key = f"{prefix}s{fold}"
        _commitment(log,"selected",key,fold=fold,rule=rule,prefix=digest(rows))
        if log.slots[key]["seq"]<=barrier:
            raise ValueError("Selección anterior al último ensayo.")
        barrier = log.slots[key]["seq"]
        choices.append(rule)
        rejected = next((r["rule"] for r in rows if not r["eligible"]),None)
        audits = []
        for tag,r in (("f",rule),("a",rejected)):
            if r:
                sha = log.slots[f'{prefix}i{fold}-{r["ordinal"]}']["sha"]
                audits.append(dict(key=f"{prefix}{tag}{fold}",stage="audit",fold=fold,
                                   end=start,rule=r,controls=controls,expected=sha))
        if todo:=_pending(log,audits,barrier):
            yield todo
        barrier = max([barrier]+[log.slots[j["key"]]["seq"] for j in audits])
    lock = prefix+"freeze"
    _commitment(log,"frozen",lock,choices=digest(choices),total=3*sum(sizes))
    if log.slots[lock]["seq"]<=barrier:
        raise ValueError("Selección conjunta incompleta.")
    for fold,rule in enumerate(choices):
        bounds = list(windows(spec["design"],fold)[-1])
        key = f"{prefix}b{fold}-3"
        ref = dict(key=key,stage="control",fold=fold,bounds=bounds,end=bounds[1])
        if todo:=_pending(log,[ref],log.slots[lock]["seq"]):
            yield todo
        job = dict(key=f"{prefix}e{fold}",stage="external",fold=fold,end=bounds[1],
                   rule=rule,control=_control(log,key))
        if todo:=_pending(log,[job],log.slots[key]["seq"]):
            yield todo


def fingerprint(log):
    if "diagnostics" in log.slots and "panel" not in log.slots:
        return digest({k:e["sha"] for k,e in log.slots.items() if e["kind"]=="supplement_done"})
    return digest({k:e.get("sha") or digest(e["rule"]) for k,e in log.slots.items()
                   if e["kind"] in ("finished","proposed","selected")})


def verify(log,complete=False):
    pending = {}
    finished = set()
    frozen = set()
    count = 0
    for e in log.events:
        if e["kind"]=="frozen":
            frozen.add(e["key"].removesuffix("freeze"))
        elif e["kind"]=="training":
            k = e["trial"]
            prefix = k.split("-")[0]+"-" if k.startswith("c") else ""
            if (k in pending or k in finished or
                    e["stage"]=="internal" and prefix in frozen or
                    e["stage"]=="external" and prefix not in frozen):
                raise ValueError("Despacho fuera de secuencia.")
            pending[k] = e["task_sha"]
        elif e["kind"]=="finished":
            if pending.pop(e["key"],None)!=e["task_sha"]:
                raise ValueError("Falta un despacho compatible.")
            finished.add(e["key"])
            count += int(e["rank"] is not None)
        elif e["kind"]=="queued":
            pending.clear()
    if complete and (pending or count!=log.meta["budget"]["trials"]):
        raise ValueError("Faltan ensayos para completar el informe.")
