"""Un proceso autónomo, un escritor y trabajadores sin acceso al diario."""
from collections import deque
import multiprocessing as mp
import os
import shutil
import sqlite3
from threading import Event, Thread
from time import monotonic, sleep

import psutil

from ..config import digest
from ..journal import Journal, Limit
from ..resources import MIB, hardware
from ..workers import Worker, _watch, initialize
from . import campaign, panel
from .contract import BUDGET as B, SEARCH, batches, read_recipe
from .runtime import command, guard, limits, transition


class PrefixError(ValueError):
    pass


class _Boundary(Exception):
    pass


def checkpoint(log):
    """Reconstruir el orden por lotes sin insertar eventos ni elegir al ver un exterior."""
    stream = deque(e for e in log.events if e["kind"] in ("training","finished","selected","proposed"))
    error = "No se reproduce el prefijo de propuestas, despachos y resultados."

    class Cursor:
        meta = log.meta
        slots = {}

        def append(self,kind,key,**fields):
            if not stream:
                raise _Boundary
            e = stream.popleft()
            if (e["kind"]!=kind or e.get("key")!=key or
                    digest({k:e.get(k) for k in fields})!=digest(fields)):
                raise PrefixError(error)
            self.slots[key] = e

    cursor = Cursor()
    attempts = [0]*3
    try:
        for jobs in campaign.plan(cursor):
            todo = {j["key"]:j for j in jobs}
            dispatched = {}
            while todo:
                if not stream:
                    return False
                e = stream.popleft()
                key = e.get("trial",e.get("key"))
                job = todo.get(key)
                if not job or e["kind"] not in ("training","finished") or e["task_sha"]!=digest(job):
                    raise PrefixError(error)
                if e["kind"]=="training":
                    i = job["fold"]
                    attempts[i] += 1
                    if (e["attempt"]!=attempts[i] or e["attempt"]>SEARCH["max_attempts"]
                            or e["token"]==dispatched.get(key)
                            or e["seed"]!=log.meta["config"]["seed"]
                            or any(e[k]!=job[k] for k in ("fold","stage","rule","end"))):
                        raise PrefixError(error)
                    dispatched[key] = e["token"]
                else:
                    if key not in dispatched:
                        raise PrefixError(error)
                    cursor.slots[key] = e
                    todo.pop(key)
        if stream:
            raise PrefixError(error)
    except _Boundary:
        return False
    except (KeyError,ValueError,TypeError) as exc:
        raise PrefixError(error) from exc
    return True


def _message(exc):
    if isinstance(exc,(ValueError,ArithmeticError,Limit)) and not any(c in str(exc) for c in "\\/:"):
        return str(exc)[:250]
    return f"Fallo de cálculo local ({type(exc).__name__}). Se conserva el diario."


def _worker(channel,config,project,budget):
    Thread(target=_watch,args=(mp.parent_process(),),daemon=True).start()
    try:
        versions = initialize(budget["threads"],budget["profile"]=="saving")
        channel.send(("ready",versions))
        cut = None
        while (task:=channel.recv()) is not None:
            updated,job = task
            if updated is not None:
                cut = updated
            if cut is None or cut.config!=config:
                raise ValueError("Entradas de otro experimento.")
            result = campaign.evaluate(cut,job,lambda part:channel.send(("observed",part)))
            channel.send(("result",result))
    except (EOFError,BrokenPipeError):
        pass
    except Exception as exc:
        channel.send(("error",_message(exc)))
    finally:
        channel.close()


def _difference(log):
    current = campaign.fingerprints(log)
    ref = log.meta["reference"]
    if ref is None:
        return dict(match=None,difference=None,fingerprint=digest(current))
    keys = []
    for fold in range(3):
        keys.extend(f"b{fold}-{period}" for period in range(3))
        start = 1
        for batch,size in enumerate(batches(log.meta["config"])):
            keys.append(f"p{fold}-{batch}")
            keys.extend(f"i{fold}-{n}" for n in range(start,start+size))
            start += size
        keys.extend([f"s{fold}",f"b{fold}-3",f"e{fold}"])
    keys.extend(sorted((current.keys()|ref.keys())-set(keys)))
    diff = next((k for k in keys if current.get(k)!=ref.get(k)),None)
    return dict(match=diff is None,difference=diff,fingerprint=digest(current))


class Runner:
    def __init__(self,log,start):
        self.log = log
        queued = log.events[-1]
        self.token = queued["token"]
        self.budget = queued["limits"].copy()
        self.prior = queued["usage"]
        self.spec = log.meta["config"]
        self.start = self.last = self.beat = start
        self.usage = self.prior.copy()
        self.parent = psutil.Process()
        self.pool = []
        self.cpu = {}
        self.stop = Event()
        self.control = self.failure = None

    def _measure(self):
        now = monotonic()
        ram = 0
        for proc in [self.parent]+[w.stats for w in self.pool]:
            try:
                with proc.oneshot():
                    t = proc.cpu_times()
                    self.cpu[proc.pid] = t.user+t.system
                    ram += proc.memory_info().rss/MIB
            except psutil.NoSuchProcess:
                continue
        age = max([now-self.last]+[now-w.sent for w in self.pool if w.task])
        self.usage = dict(cpu=self.prior["cpu"]+sum(self.cpu.values()),
                          seconds=self.prior["seconds"]+now-self.start,peak=max(self.usage["peak"],ram),ram=ram,
                          free=shutil.disk_usage(self.log.path.parent).free//MIB,
                          available=psutil.virtual_memory().available//MIB,age=age)

    def _monitor(self):
        # También vigila las transferencias grandes y la verificación de SQLite.
        while not self.stop.wait(.2):
            try:
                self._measure()
                limit = guard(self.usage,self.budget,self.prior["seconds"])
                cmd = command(self.log,self.token)
                self.control = cmd or limit or self.control
            except Exception as exc:
                self.failure = exc
            if self.failure or self.control in ("stopping","paused"):
                if not self.stop.wait(2):
                    for w in self.pool:
                        if w.process.is_alive():
                            w.process.terminate()
                return

    def _pulse(self):
        if self.failure:
            raise self.failure
        if self.control=="stopping":
            return "cancelled"
        if self.control=="paused" or self.control=="pausing" and not any(w.task for w in self.pool):
            return "paused"
        if monotonic()-self.beat>=1:
            self.log.append("usage",usage=self.usage)
            self.beat = monotonic()

    def _prepare(self):
        read_recipe()
        log = self.log
        hw = hardware(log.path.parent)
        actual = limits(hw,self.spec,{k:self.budget[k] for k in ("profile","preset")},
                        replica=bool(log.meta["parent"]),spent=log.path.stat().st_size)
        for k in ("workers","ram"):
            self.budget[k] = min(actual[k],self.budget[k])
        self._measure()
        guard(self.usage,self.budget,self.prior["seconds"])
        check = Journal.load(log.path.parent,log.id,verify=True)
        checkpoint(check)
        versions = initialize(1,self.budget["profile"]=="saving")
        if self.spec["source"]=="fictitious":
            series = panel.synthetic(self.spec)
        else:
            from .inputs import verified_series
            series = verified_series()
        self.data = panel.assemble(self.spec,series)
        identity = dict(versions=versions,hashes=self.data.hashes,
                        calendar=digest([self.spec["design"],len(self.data.opens),self.data.hashes]))
        expected = log.slots.get("panel",{}).get("identity",log.meta["expected"])
        if expected and expected!=identity:
            raise PrefixError("Cambiaron las versiones, el calendario o las huellas de datos.")
        if "panel" not in log.slots:
            log.append("prepared",key="panel",identity=identity,usage=self.usage)
        self.last = monotonic()
        if self._pulse():
            return
        for _ in range(self.budget["workers"]):
            w = Worker(self.spec,None,self.budget,target=_worker)
            w.end = None
            self.pool.append(w)
        log.append("workers",pids=[w.process.pid for w in self.pool],limits=self.budget,usage=self.usage)

    def _work(self):
        self._prepare()
        if end:=self._pulse():
            return end
        cut = None
        for group in campaign.plan(self.log):
            if cut is None or len(cut.opens)!=group[0]["end"]:
                cut = self.data.prefix(group[0]["end"])
            jobs = deque(group)
            while jobs or any(w.task for w in self.pool):
                if end:=self._pulse():
                    return end
                for w in self.pool:
                    if w.pipe.poll():
                        kind,value = w.pipe.recv()
                        if kind=="error":
                            raise ValueError(value)
                        if kind=="ready" and value==self.log.slots["panel"]["identity"]["versions"]:
                            w.ready = True
                        elif kind=="observed" and w.task:
                            try:
                                campaign.observe(self.log,w.task,value,self.usage,self.token)
                            except ValueError as exc:
                                raise PrefixError(str(exc)) from exc
                        elif kind=="result" and w.task:
                            if w.task["stage"]=="internal":
                                for i,period in enumerate(value["windows"]):
                                    key = f'o{w.task["fold"]}-{w.task["rule"]["ordinal"]}-{i}'
                                    if self.log.slots[key]["part"]["full_sha"]!=digest(period):
                                        raise PrefixError("El detalle difiere de la observación registrada.")
                            campaign.commit(self.log,w.task,value,self.usage,panel=cut)
                            w.task = None
                        else:
                            raise ValueError("Respuesta fuera del protocolo de cálculo.")
                        self.last = monotonic()
                    elif not w.process.is_alive():
                        raise ValueError("Se interrumpió un trabajador.")
                    if jobs and not self.control and w.ready and w.task is None:
                        task = jobs.popleft()
                        campaign.dispatch(self.log,task,self.usage,self.token)
                        w.sent = self.last = monotonic()
                        w.task = task
                        w.pipe.send((cut if w.end!=task["end"] else None,task))
                        w.end = task["end"]
                sleep(.01)
        if end:=self._pulse():
            return end
        self.last = monotonic()
        audited = Journal.load(self.log.path.parent,self.log.id,verify=True)
        if not checkpoint(audited) or audited.head!=self.log.head:
            raise PrefixError("El diario quedó incompleto.")
        campaign.results(audited)
        return self._pulse() or "completed"

    def run(self):
        log = self.log
        log.append("running",pid=os.getpid(),birth=self.parent.create_time(),token=self.token,usage=self.prior)
        monitor = Thread(target=self._monitor,daemon=True)
        monitor.start()
        outcome,message = "failed",""
        try:
            outcome = self._work()
        except Exception as exc:
            reason = self.failure or exc
            if isinstance(reason,Limit):
                outcome = "limited"
            elif isinstance(reason,(PrefixError,OSError,sqlite3.Error)):
                outcome = "interrupted"
            message = _message(reason)
        finally:
            self.stop.set()
            monitor.join()
            if self.failure:
                outcome = "limited" if isinstance(self.failure,Limit) else "interrupted"
                message = _message(self.failure)
            elif self.control in ("stopping","paused"):
                outcome,message = ("paused" if self.control=="paused" else "cancelled"),""
            self._measure()
            for w in self.pool:
                try:
                    w.close()
                except (OSError,ValueError):
                    outcome,message = "interrupted","No se verificó el cierre del trabajador."
            self._measure()
            self.usage = self.usage | {"ram":0}
            extra = _difference(log) if outcome=="completed" else {}
            outcome = transition(log,outcome,usage=self.usage,error=message,**extra)
        return 0 if outcome in ("completed","paused","cancelled") else 1
