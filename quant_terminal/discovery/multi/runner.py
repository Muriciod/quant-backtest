"""Coordinador ASD-05 sobre el supervisor local de Discovery Lab."""
import multiprocessing as mp
from threading import Thread
from time import monotonic, process_time

from ..alpha.runner import Runner as Supervisor, _message
from ..journal import Journal
from ..resources import MIB, hardware
from ..workers import Worker, _watch, initialize
from . import campaign, contract as c


def _worker(channel,config,project,budget):
    Thread(target=_watch,args=(mp.parent_process(),),daemon=True).start()
    try:
        channel.send(("ready",initialize(1)))
        from .composer import Panel
        panel = None
        while (task:=channel.recv()) is not None:
            updated,job = task
            start = process_time()
            if updated is not None:
                if updated.spec!=config:
                    raise ValueError("Cambió la campaña del trabajador.")
                panel = None
                panel = Panel(updated.frames)
            row,stats = campaign.evaluate(panel,config,job)
            channel.send(("result",(row,stats|dict(cpu=process_time()-start))))
    except (EOFError,BrokenPipeError):
        pass
    except Exception as exc:
        channel.send(("error",_message(exc)))
    finally:
        channel.close()


class Runner(Supervisor):
    engine = campaign

    def _diagnostics(self):
        from . import calibration
        log,spec = self.log,self.spec
        self.phase = "supplement"
        standalone = spec["source"]=="calibration"
        first = c.CAL["supplement"] if not standalone else (
            c.CAL["evaluation"][0] if spec["preset"] in ("test","balanced") else c.CAL["formal"])
        results = []
        for i in range(c.rounds(spec)*len(c.SCENARIOS)):
            key = f"extra-{i}"
            if key in log.slots:
                results.append(log.detail(key))
                continue
            if "diagnostics" in log.slots:
                break
            self.pulse()
            self._measure()
            left = min(c.remaining(self.budget,self.phase)-self.usage["seconds"],
                       self.budget["cpu"]-self.usage["cpu"]-self.budget["close"])
            if left<120 or log.quota-log.path.stat().st_size<64*MIB:
                break
            round_id,index = divmod(i,len(c.SCENARIOS))
            seed,scenario = first+round_id,c.SCENARIOS[index]
            log.append("supplement_start",seed=seed,scenario=scenario,ordinal=i,usage=self.usage,phase=self.phase)
            data = calibration.run(seed,scenario)
            log.append("supplement_done",key=key,detail=data)
            self.last = monotonic()
            results.append(data)
        if standalone and not results:
            raise ValueError("No se completó ningún diagnóstico.")
        campaign._commitment(log,"aggregate","diagnostics",count=len(results))
        return calibration.aggregate(results) if results else {}

    def _work(self):
        c.read_recipe()
        log = self.log
        current = c.limits(hardware(log.path.parent),self.spec,log.path.stat().st_size//MIB,
                           scale=self.budget["scale"])
        for k in ("ram","workers"):
            self.budget[k] = min(current[k],self.budget[k])
        self._measure()
        c.guard(self.usage,self.budget,self.phase)
        self.charges = campaign.Charges(log.events)
        campaign.verify(log)
        versions = initialize(1)
        if self.spec["source"]=="asd05" and versions!=c.evidence()["plan"]["versions"]:
            raise ValueError("Versiones fuera del registro ASD-05.")
        if self.spec["source"]!="calibration":
            for _ in range(self.budget["workers"]):
                self.pool.append(Worker(self.spec,None,self.budget,target=_worker))
            log.append("workers",limits=self.budget,usage=self.usage)
            self._campaign(self.spec,"",versions)
        extra = self._diagnostics() if c.rounds(self.spec) else {}
        self.phase = "report"
        self.last = monotonic()
        self.pulse()
        sealed = Journal.load(log.path.parent,log.id,verify=True)
        if sealed.head!=log.head:
            raise ValueError("Cambió el diario durante la auditoría.")
        campaign.verify(sealed,complete=True)
        from .report import summary
        result = summary(sealed,extra)
        if "report" not in log.slots:
            log.append("report",key="report",detail=result,usage=self.usage)
        elif result!=log.detail("report"):
            raise ValueError("Informe no reproducible.")
        self.pulse()
