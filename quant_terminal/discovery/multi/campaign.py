"""Propuestas previas, reconstrucciones y sellado conjunto de las tres elecciones."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import sys

from ..adaptive.campaign import _commitment
from ..alpha.campaign import Charges, _pending, fingerprint, trials, verify
from ..config import digest
from . import contract as c, search, synthetic


@dataclass
class Prices:
    spec: dict
    frames: dict

    @property
    def opens(self):
        return self.frames[60]["open"]

    @property
    def hashes(self):
        sums = {}
        for step,f in self.frames.items():
            h = sha256()
            for k in sorted(f):
                h.update(k.encode())
                h.update(f[k].tobytes())
            sums[str(step)] = h.hexdigest()
        return sums

    def prefix(self,end):
        if not 0<end<=len(self.opens) or end%4:
            raise ValueError("Prefijo incompatible.")
        return Prices(self.spec,{s:{k:x[:end*60//s] for k,x in f.items()} for s,f in self.frames.items()})


def assemble(spec):
    if spec["source"]=="synthetic":
        frames = synthetic.frames(spec)
    elif (spec["source"]=="asd05" and getattr(sys,"frozen",False)
          and spec==c.experiment(spec,spec["preset"])):
        from . import data
        c.preflight()
        frames = data.load()
    else:
        raise ValueError("El histórico exige la receta registrada desde el ejecutable.")
    return Prices(spec,frames)


def evaluate(panel,spec,job):
    stats = Counter()
    f,r,stage = job["fold"],job["rule"],job["stage"]
    end = c.windows(spec["design"],f)[-1][int(stage=="external")]
    if job["end"]!=end or len(panel.frames[60]["open"])!=end:
        raise ValueError("Prefijo de precios incompatible.")
    if stage=="internal":
        row = search.internal(panel,spec,f,r,stats)
    elif stage=="audit":
        row = search.audit(panel,spec,job,stats)
    elif stage=="external":
        row = search.external(panel,spec,f,r,stats)
        if r:
            from .composer import signals
            from ..adaptive.contract import first
            step = r["step"]
            start,stop = [h*60//step for h in row["window"]["bounds"]]
            pred,_,_ = signals(panel,r,start,stop)
            ts = int(first(spec["design"]).timestamp())
            slow = c.RECIPE["grammar"]["context_minutes"][str(step)]
            x = panel.x[slow]
            for t in row["window"]["base_detail"]["trades"]:
                i = (t["signal"]-ts)//(60*step)-1
                j = c.ASSETS.index(t["asset"][:-4])
                t["expected"] = float(pred[i-start,j])
                q = (i+1)*step//slow-1
                diff = x["ema8"][q,j]-x["ema21"][q,j]
                t["regime"] = ("lateral" if abs(diff)<.5*x["atr"][q,j] else
                               "alcista" if diff>0 else "bajista")
    else:
        raise ValueError("Etapa desconocida.")
    return row,dict(stats)


def commit(log,cut,job,row,performance):
    if row["fold"]!=job["fold"] or row["rule"]!=job["rule"]:
        raise ValueError("Respuesta incompatible con la tarea.")
    rank = None
    # El diario valida hasta 32 MiB por carga. Partir cuentas densas sin omitir operaciones.
    windows = [row["window"]] if job["stage"]=="external" else row.get("details",[])
    for n,window in enumerate(windows):
        for name,detail in window.items():
            if not name.endswith("_detail") or len(detail["trades"])<=2000:
                continue
            trades = detail.pop("trades")
            detail["chunks"] = {}
            for i in range(0,len(trades),2000):
                key = f'{job["key"]}-{n}-{name.removesuffix("_detail")}-{i}'
                chunk = trades[i:i+2000]
                if key not in log.slots:
                    log.append("fills",key=key,detail=chunk)
                if log.slots[key]["sha"]!=digest(chunk):
                    raise ValueError("Cambió el detalle de la cuenta.")
                detail["chunks"][key] = log.slots[key]["sha"]
    if job["stage"]=="internal":
        rank = {k:row[k] for k in ("eligible","pruned","net","stress","score","signature","reasons")}
        r = row["rule"]
        rank.update(number=digest(r),**{k:r[k] for k in ("asset","step","profile","family","side","model")})
    log.append("finished",key=job["key"],detail=row,task_sha=digest(job),performance=performance,rank=rank)


def base_trades(log,window):
    detail = window["base_detail"]
    if "trades" in detail:
        return detail["trades"]
    rows = []
    for k in sorted(detail["chunks"],key=lambda key:int(key.rsplit("-",1)[1])):
        if log.slots[k]["sha"]!=detail["chunks"][k]:
            raise ValueError("Falta un tramo verificado de la cuenta.")
        rows.extend(log.detail(k))
    if len(rows)!=window["base"]["count"]:
        raise ValueError("Cuenta exterior incompleta.")
    return rows


def plan(log,spec,charges,prefix=""):
    sizes = c.batches(spec,log.meta["budget"]["scale"])
    choices = []
    barrier = log.slots[prefix+"panel"]["seq"]
    for fold in range(3):
        bounds = c.windows(spec["design"],fold)
        start = bounds[-1][0]
        steps = sorted(map(int,log.slots["panel"]["identity"]["hashes"]))
        seen,rows,offset = set(),[],0
        for batch,size in enumerate(sizes):
            key = f"p{fold}-{batch}"
            proposal = search.propose(spec,fold,steps,rows,seen,offset,size)
            count = size+len(proposal["duplicates"])
            offset += count
            fields = dict(fold=fold,batch=batch,count=count,seed=spec["seed"])
            if key not in log.slots:
                charges.charge(fold,0,count)
                log.append("proposed",key=key,detail=proposal,**fields)
            event = log.slots[key]
            if (event["seq"]<=barrier or event["sha"]!=digest(proposal)
                    or any(event[k]!=v for k,v in fields.items())):
                raise ValueError("El lote no reproduce las propuestas registradas.")
            jobs = [dict(key=f'i{fold}-{r["ordinal"]}',stage="internal",fold=fold,end=start,
                         batch=batch,**r) for r in proposal["rules"]]
            if todo:=_pending(log,jobs,event["seq"]):
                yield todo
            for job in jobs:
                e = log.slots[job["key"]]
                if e["task_sha"]!=digest(job):
                    raise ValueError("El registro no corresponde a la propuesta.")
                rows.append(e["rank"]|dict(rule=job["rule"],ordinal=job["ordinal"],key=job["key"]))
                barrier = max(barrier,e["seq"])
        best = search.selected(rows)
        rule = best["rule"] if best else None
        key = f"{prefix}s{fold}"
        _commitment(log,"selected",key,fold=fold,rule=rule,trial=best["key"] if best else None,prefix=digest(rows))
        if log.slots[key]["seq"]<=barrier:
            raise ValueError("Selección anterior al último ensayo.")
        barrier = log.slots[key]["seq"]
        choices.append(rule)
        rejected = next((r for r in rows if not r["eligible"]),None)
        audits = []
        for tag,r in (("f",best),("a",rejected)):
            if r:
                sha = log.slots[f'{prefix}i{fold}-{r["ordinal"]}']["sha"]
                audits.append(dict(key=f"{prefix}{tag}{fold}",stage="audit",fold=fold,
                                   end=start,rule=r['rule'],expected=sha))
        if todo:=_pending(log,audits,barrier):
            yield todo
        barrier = max([barrier]+[log.slots[j["key"]]["seq"] for j in audits])
    lock = prefix+"freeze"
    _commitment(log,"frozen",lock,choices=digest(choices),total=3*sum(sizes))
    if log.slots[lock]["seq"]<=barrier:
        raise ValueError("Selección conjunta incompleta.")
    for fold,rule in enumerate(choices):
        bounds = list(c.windows(spec["design"],fold)[-1])
        job = dict(key=f"e{fold}",stage="external",fold=fold,end=bounds[1],rule=rule)
        if todo:=_pending(log,[job],log.slots[lock]["seq"]):
            yield todo
