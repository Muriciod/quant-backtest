"""Coordinador privado de ASD-04. Un hilo numérico por trabajador, un escritor SQLite."""
from collections import deque
import multiprocessing as mp
import os
import sqlite3
from threading import Thread
from time import monotonic, process_time, sleep

from ..adaptive.runner import Runner as Supervisor, _message
from ..adaptive.runtime import command, transition
from ..config import digest
from ..journal import Journal, Limit
from ..resources import hardware, MIB
from ..workers import Worker, _watch, initialize
from . import calibration, campaign, report, search
from .contract import RECIPE, guard, limits, read_recipe, remaining, repetitions


def _worker(channel,config,project,budget):
    Thread(target=_watch,args=(mp.parent_process(),),daemon=True).start()
    try:
        channel.send(("ready",initialize(1)))
        cut = None
        while (task:=channel.recv()) is not None:
            updated,job = task
            if updated is not None:
                cut = updated
            if cut is None or (cut.config!=config and not (
                    config["source"]=="calibration" and cut.config["source"]=="synthetic")):
                raise ValueError("Cambió el prefijo del trabajador.")
            prior = search.cache_stats()
            cpu = process_time()
            row = campaign.evaluate(cut,job)
            counts = {k:v-prior[k] for k,v in search.cache_stats().items()}
            channel.send(("result",(row,dict(cpu=process_time()-cpu,**counts))))
    except (EOFError,BrokenPipeError):
        pass
    except Exception as exc:
        channel.send(("error",_message(exc)))
    finally:
        channel.close()


class Stopped(Exception):
    pass


class Runner(Supervisor):
    engine = campaign
    phase = "prepare"

    def _monitor(self):
        while not self.stop.wait(.25):
            try:
                self._measure()
                guard(self.usage,self.budget,self.phase)
                self.control = command(self.log,self.token) or self.control
            except Exception as exc:
                self.failure = exc
            if self.failure or self.control=="stopping":
                for w in self.pool:
                    if w.process.is_alive():
                        w.process.terminate()
                break

    def pulse(self):
        if self.failure:
            raise self.failure
        if self.control=="stopping" or self.control=="pausing" and not any(w.task for w in self.pool):
            raise Stopped
        if monotonic()-self.beat>=2:
            self.log.append("usage",usage=self.usage,phase=self.phase)
            self.beat = monotonic()

    def _campaign(self,spec,prefix,versions):
        campaign = self.engine
        log = self.log
        self.phase = "prepare"
        self.pulse()
        data = campaign.assemble(spec)
        identity = dict(versions=versions,hashes=data.hashes,config=spec,recipe=log.meta["recipe"])
        campaign._commitment(log,"prepared",prefix+"panel",identity=identity)
        if log.meta["expected"] and not prefix and identity!=log.meta["expected"]:
            raise ValueError("La entrada de la réplica no coincide con la primaria.")
        self.last = monotonic()
        cut = None
        for w in self.pool:
            w.end = None
        for group in campaign.plan(log,spec,self.charges,prefix):
            j = group[0]
            stage = j["stage"]
            self.phase = ("calibration" if prefix else "external" if "freeze" in log.slots else
                          ("adapt" if j["batch"] else "explore") if stage=="internal" else stage)
            self.pulse()
            self._measure()
            guard(self.usage,self.budget,self.phase)
            if cut is None or len(cut.opens)!=j["end"]:
                cut = data.prefix(j["end"])
            jobs = deque(group)
            while jobs or any(w.task for w in self.pool):
                self.pulse()
                for w in self.pool:
                    if w.pipe.poll():
                        kind,value = w.pipe.recv()
                        if kind=="error":
                            raise ValueError(value)
                        if kind=="ready" and not w.ready and value==versions:
                            w.ready = True
                        elif kind=="result" and w.task:
                            row,stats = value
                            stats.update(wall=monotonic()-w.sent)
                            campaign.commit(log,cut,w.task,row,stats)
                            w.task = None
                        else:
                            raise ValueError("Respuesta de proceso incompatible.")
                        self.last = monotonic()
                    elif not w.process.is_alive():
                        raise OSError("Trabajador interrumpido.")
                    if jobs and not self.control and w.ready and w.task is None:
                        task = jobs.popleft()
                        if stage=="internal":
                            self.charges.charge(task["fold"],1,0)
                        log.append("training",trial=task["key"],task_sha=digest(task),stage=stage,
                                   fold=task["fold"],batch=task.get("batch"),phase=self.phase)
                        w.sent = self.last = monotonic()
                        w.task = task
                        w.pipe.send((cut if w.end!=task["end"] else None,task))
                        w.end = task["end"]
                sleep(.002)
        self.pulse()

    def _supplement(self):
        from .diagnostic import run
        agenda = RECIPE["planning"]["supplement"]
        policy = agenda[self.spec["preset"]]
        slots = len(calibration.SCENARIOS)
        limit = policy["rounds"]*slots
        self.phase = "supplement"
        records = []
        for i in range(limit):
            key = f"extra-{i}"
            if key not in self.log.slots:
                self.pulse()
                self._measure()
                left = min(remaining(self.budget,self.phase)-self.usage["seconds"],
                           self.budget["cpu"]-self.budget["close"]-self.usage["cpu"])
                if (left<agenda["min_remaining_s"] or
                        self.log.quota-self.log.path.stat().st_size<agenda["min_room_mib"]*MIB):
                    break
                seed = policy["seed"]+i//slots
                scenario = calibration.SCENARIOS[i%slots]
                self.log.append("supplement_start",seed=seed,scenario=scenario,ordinal=i,
                                usage=self.usage,phase=self.phase)
                data = run(seed,scenario)
                self.log.append("supplement_done",key=key,detail=data)
                self.last = monotonic()
            else:
                data = self.log.detail(key)
            records.append(data["modes"]["adaptive"])
        return dict(completed=len(records),limit=limit,aggregate=calibration.aggregate(records) if records else {})

    def _work(self):
        read_recipe()
        log = self.log
        current = limits(hardware(log.path.parent),self.spec,log.path.stat().st_size//MIB)
        for k in ("ram","workers"):
            self.budget[k] = min(current[k],self.budget[k])
        self._measure()
        guard(self.usage,self.budget,self.phase)
        self.charges = campaign.Charges(log.events)
        campaign.verify(log)
        versions = initialize(1)
        if self.spec["source"]=="asd04":
            from .inputs import approved
            if versions!=approved()["versions"]:
                raise ValueError("El software no coincide con el preflight ASD-04.")
        for _ in range(self.budget["workers"]):
            self.pool.append(Worker(self.spec,None,self.budget,target=_worker))
        log.append("workers",limits=self.budget,usage=self.usage)
        if self.spec["source"]=="calibration":
            results = []
            for i in range(repetitions(self.spec)):
                prefix = f"c{i}-"
                spec = calibration.experiment(i)
                self._campaign(spec,prefix,versions)
                rows = [log.detail(f"{prefix}e{f}") for f in range(3)]
                results.append(dict(scenario=spec["scenario"],candidate=search.decision(rows)["candidate"],
                                    favorable=sum(not r["reasons"] and r["rule"] is not None for r in rows),
                                    cash=sum(r["rule"] is None for r in rows)))
            if "calibration" not in log.slots:
                log.append("aggregate",key="calibration",detail=calibration.aggregate(results))
        else:
            self._campaign(self.spec,"",versions)
        extra = {}
        if self.spec["preset"] in ("night","intensive") and self.spec["source"]!="calibration":
            if "report" in log.slots:
                extra["supplement"] = log.detail("report")["supplement"]
            else:
                extra["supplement"] = self._supplement()
        self.phase = "report"
        self.last = monotonic()
        self.pulse()
        sealed = Journal.load(log.path.parent,log.id,verify=True)
        if sealed.head!=log.head:
            raise ValueError("Diario alterado al verificar.")
        campaign.verify(sealed,complete=True)
        result = report.summary(sealed)|extra
        if "report" not in log.slots:
            log.append("report",key="report",detail=result,usage=self.usage)
        elif digest(result)!=log.slots["report"]["sha"]:
            raise ValueError("Informe no reproducible.")
        self.pulse()

    def run(self):
        log = self.log
        log.append("running",pid=os.getpid(),birth=self.parent.create_time(),token=self.token,usage=self.prior)
        monitor = Thread(target=self._monitor,daemon=True)
        monitor.start()
        outcome,message = "completed",""
        try:
            self._work()
        except Stopped:
            outcome = "paused"
        except Exception as exc:
            reason = self.failure or exc
            outcome = ("limited" if isinstance(reason,Limit) else "interrupted"
                       if isinstance(reason,(OSError,EOFError,sqlite3.Error)) else "failed")
            message = _message(reason)
        finally:
            self.stop.set()
            monitor.join()
            self._measure()
            for w in self.pool:
                try:
                    w.close()
                except (OSError,ValueError):
                    outcome,message = "interrupted","No se comprobó el cierre de procesos."
        extra = {}
        if outcome=="completed":
            fp = campaign.fingerprint(log)
            extra = dict(fingerprint=fp,match=fp==log.meta["reference"] if log.meta["parent"] else None)
        self._measure()
        try:
            if self.failure:
                raise self.failure
            guard(self.usage,self.budget,self.phase)
        except Exception as exc:
            outcome,message = ("limited" if isinstance(exc,Limit) else "interrupted"),_message(exc)
        outcome = transition(log,outcome,usage=self.usage|{"ram":0},error=message,**extra)
        return 0 if outcome in ("completed","paused","cancelled") else 1
