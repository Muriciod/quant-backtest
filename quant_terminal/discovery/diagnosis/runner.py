"""Coordinador CAL-032. Solo el padre conoce la clave y escribe el diario."""
from collections import defaultdict, deque
import multiprocessing as mp
from multiprocessing.connection import wait
from threading import Thread
from time import monotonic, process_time

from ..alpha import campaign
from ..alpha.runner import Runner as Supervisor, _message
from ..config import digest
from ..journal import Journal
from ..multi.campaign import Prices
from ..multi.contract import windows
from ..resources import MIB, hardware
from ..workers import Worker, _watch, initialize
from . import contract as c, engine, experiment, panels, statistics

VERSIONS = (engine.REFERENCE,engine.VARIANT)


def payload(prices,job,arm,fold):
    design = "demo" if job["tier"] == "reduced" else "mirror"
    end = windows(design,fold)[-1][0]
    return (prices.prefix(end).frames,design,fold,VERSIONS[arm],job["research"],c.sizes(job["tier"]))


def _worker(pipe,*_):
    Thread(target=_watch,args=(mp.parent_process(),),daemon=True).start()
    try:
        pipe.send(("ready",initialize(1)))

        def checkpoint(index,record,rows):
            pipe.send(("propose" if rows is None else "rows",(index,record,rows)))
            return pipe.recv()

        while (task:=pipe.recv()) is not None:
            start = process_time()
            result = engine.select(*task,checkpoint=checkpoint)
            del task, result["trials"]  # El coordinador ya recibió las filas por lote.
            result["telemetry"]["cpu"] = process_time()-start
            pipe.send(("choice",result))
    except (EOFError,BrokenPipeError):
        pass
    except Exception as exc:
        pipe.send(("error",_message(exc)))
    finally:
        pipe.close()


def batch_key(index,arm,fold,batch):
    return f"b{index}-{arm}-{fold}-{batch}"


class Charges:
    def __init__(self,log):
        self.log = log
        self.plan = c.jobs(log.meta["config"]["preset"])
        self.counts = defaultdict(campaign.Charges)
        self.proposed = {}
        for e in log.events:
            if e["kind"]=="charge":
                self._charge(*e["task"],e["record"])

    def _charge(self,index,arm,fold,batch,record):
        key = batch_key(index,arm,fold,batch)
        if (not 0<=index<len(self.plan) or arm not in (0,1) or fold not in range(3)
                or record != self.proposed.get(key,record)):
            raise ValueError("Cambió la secuencia de propuestas.")
        schedule = c.sizes(self.plan[index]["tier"])
        if batch not in range(len(schedule)) or record["size"] != schedule[batch] or record["duplicates"] < 0:
            raise ValueError("Lote ajeno al presupuesto registrado.")
        self.counts[index,arm].charge(fold,record["size"],record["size"]+record["duplicates"])
        self.proposed[key] = record

    def send(self,index,arm,fold,batch,record):
        task = [index,arm,fold,batch]
        if batch_key(*task) in self.log.slots:
            raise ValueError("El lote ya terminó.")
        self._charge(*task,record)
        self.log.append("charge",task=task,record=record,phase="search")


def records(log):
    return [e["receipt"] for e in log.events if e["kind"]=="supplement_done"]


def verify(log,complete=True):
    """Reconciliar el registro por lotes con las dos elecciones y cada decisión publicada."""
    charges = Charges(log)
    rows = records(log)
    for i, row in enumerate(rows):
        entry = log.slots[f"p{i}"]
        key = f"f{i}"
        if (entry["sha"]!=row["sha"] or log.slots[key]["seal"]!=row["frozen"]
                or log.slots[key]["seq"]>=entry["seq"] or log.slots[f"m{i}"]["panel"]!=row["panel"]):
            raise ValueError("No concilian panel, elecciones y resultado.")
        data = log.detail(f"p{i}")
        if statistics.receipt(charges.plan[i],data)!=row:
            raise ValueError("No coincide la decisión registrada.")
        for arm,v in enumerate(VERSIONS):
            for k, fold in enumerate(data["engines"][v]["folds"]):
                if [b["size"] for b in fold["batches"]] != c.sizes(row["tier"]):
                    raise ValueError("Presupuesto por corte incompleto.")
                offset = 0
                for j, batch in enumerate(fold["batches"]):
                    slot = batch_key(i,arm,k,j)
                    b = log.slots[slot]
                    if (batch["offset"]!=offset or b["seq"]>=log.slots[key]["seq"] or
                            charges.proposed[slot] | dict(results=b["sha"]) != batch):
                        raise ValueError("El resultado no coincide con los lotes despachados.")
                    offset += batch["size"]+batch["duplicates"]
    assessment = statistics.assess(log.meta["config"]["preset"],rows)
    if complete and not assessment["complete"]:
        raise ValueError("La calibración está incompleta.")
    if "diagnostics" in log.slots and log.detail("diagnostics")!=assessment:
        raise ValueError("Cambió la decisión agregada.")
    return assessment


class Runner(Supervisor):
    def _prepare(self):
        log = self.log
        c.read_recipe()
        current = c.limits(hardware(log.path.parent),self.spec,log.path.stat().st_size//MIB,scale=self.budget["scale"])
        for k in ("ram","workers"):
            self.budget[k] = min(current[k],self.budget[k])
        self._measure()
        c.guard(self.usage,self.budget,self.phase)
        self.charges = Charges(log)
        versions = initialize(1)
        if versions!=c.RECIPE["environment"]:
            raise ValueError("Versiones numéricas distintas de las registradas.")
        self.last = monotonic()
        self.pulse()
        for _ in range(self.budget["workers"]):
            self.pool.append(Worker(None,None,None,target=_worker))
        log.append("workers",limits=self.budget,usage=self.usage,phase=self.phase,versions=versions)
        for w in self.pool:
            while not w.pipe.poll(.1):
                self.pulse()
                if not w.process.is_alive():
                    raise OSError("Trabajador interrumpido.")
            kind, msg = w.pipe.recv()
            if kind!="ready" or msg!=versions:
                raise ValueError("El trabajador no pudo preparar el entorno registrado.")
            w.ready = True

    def _receive(self,w,blind):
        kind,value = w.pipe.recv()
        self.last = w.sent = monotonic()
        i,arm,k = w.task
        log = self.log
        if kind=="error":
            raise ValueError(value)
        if kind=="choice":
            if w.pending is not None or sum(b["size"] for b in value["batches"])!=len(w.rows):
                raise ValueError("El trabajador omitió un lote.")
            log.append("telemetry",task=w.task,stats=value.pop("telemetry"),usage=self.usage)
            blind[VERSIONS[arm]][k] = value | dict(trials=w.rows)
            w.task,w.rows = None,None
            return
        j,record,rows = value
        slot = batch_key(i,arm,k,j)
        if kind=="propose" and w.pending is None and record["offset"]==w.offset:
            if self.control=="pausing":
                w.task = None
                return
            if slot not in log.slots:
                self.charges.send(i,arm,k,j,record)
                w.pending = (j,record)
                w.pipe.send(None)
                return
            if self.charges.proposed.get(slot)!=record:
                raise ValueError("No se reproduce el prefijo de la búsqueda.")
            rows = log.detail(slot)
            w.pipe.send(rows)
        elif kind=="rows" and w.pending==(j,record) and len(rows)==record["size"]:
            log.append("batch",key=slot,detail=rows,size=record["size"],phase="search",usage=self.usage)
            w.pending = None
            w.pipe.send(True)
        else:
            raise ValueError("Respuesta de lote sin despacho válido.")
        w.offset += record["size"]+record["duplicates"]
        w.rows.extend(rows)

    def _search(self,prices,job):
        self.phase = "search"
        blind = {v:[None]*3 for v in VERSIONS}
        queue = deque((arm,k) for k in range(3) for arm in range(2))
        while queue or any(w.task for w in self.pool):
            self.pulse()
            for w in self.pool:
                if w.task is None and queue and self.control!="pausing":
                    arm,k = queue.popleft()
                    w.sent,w.offset,w.pending,w.rows = monotonic(),0,None,[]
                    w.task = (job["index"],arm,k)
                    w.pipe.send(payload(prices,job,arm,k))
            active = {w.pipe:w for w in self.pool if w.task}
            if active:
                for pipe in wait(active, timeout=.1):
                    self._receive(active[pipe],blind)
        self.pulse()
        return blind

    def _pair(self,job):
        self.phase = "prepare"
        self.last = monotonic()
        self.pulse()
        i = job["index"]
        log = self.log
        demo = job["tier"]=="reduced"
        law = c.PROFILES[self.spec["preset"]]["law"]
        design = "demo" if demo else "mirror"
        frames,truth = panels.generate(job["case"],job["market"],law,design,quarters=not demo)
        prices = Prices({},frames)
        engine.validate(frames,len(prices.opens))
        if f"m{i}" not in log.slots:
            log.append("market",key=f"m{i}",panel=prices.hashes,usage=self.usage,phase=self.phase)
        elif log.slots[f"m{i}"]["panel"]!=prices.hashes:
            raise ValueError("El panel no coincide con el guardado.")
        blind = self._search(prices,job)
        self.phase = "calibration"
        seal = digest({v:[r["chosen"] for r in runs] for v,runs in blind.items()})
        if f"f{i}" not in log.slots:
            log.append("frozen",key=f"f{i}",seal=seal,usage=self.usage,phase=self.phase)
        elif log.slots[f"f{i}"]["seal"]!=seal:
            raise ValueError("Cambió una elección sellada.")
        result = experiment.judge(prices,truth,blind,design)
        receipt = statistics.receipt(job,result)
        if receipt["frozen"]!=seal or receipt["panel"]!=log.slots[f"m{i}"]["panel"]:
            raise ValueError("Cambió el panel durante la evaluación.")
        log.append("supplement_done",key=f"p{i}",detail=result,receipt=receipt,phase=self.phase,usage=self.usage)

    def _work(self):
        log = self.log
        self._prepare()
        for job in self.charges.plan:
            if "p"+str(job["index"]) not in log.slots:
                self._pair(job)
        self.phase = "report"
        self.last = monotonic()
        self.pulse()
        log.append("verifying",phase=self.phase,usage=self.usage)
        sealed = Journal.load(log.path.parent,log.id,verify=True)
        if sealed.head!=log.head:
            raise ValueError("El diario cambió durante el cierre.")
        result = verify(sealed)
        self.last = monotonic()
        self.pulse()
        if "diagnostics" not in log.slots:
            log.append("aggregate",key="diagnostics",detail=result,usage=self.usage,phase=self.phase)
