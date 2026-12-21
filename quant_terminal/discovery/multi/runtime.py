"""Puente ASD-05. Misma exclusión, reservas por usuario y recuperación de ASD-04."""
from pathlib import Path

from ..alpha import runtime as base
from ..status import usage_of
from . import contract as c, report


def snapshot(log):
    m = log.meta
    spec = m["config"]
    last = log.events[-1]
    status = base.state(log)
    usage = usage_of(log)
    stats = report.statistics(log)
    b = m["budget"]
    phase,fold = "prepare",None
    count,start = 0,None
    for e in log.events:
        if e["kind"] in ("queued","workers"):
            b = e["limits"]
        if "phase" in e:
            phase = e["phase"]
        if e["kind"]=="training":
            fold = e["fold"]
        if e["kind"]=="supplement_start" and start is None:
            start = e["usage"]["seconds"]
        if e["kind"]=="supplement_done":
            count += 1
    total = b["trials"]
    limit = c.rounds(spec)*len(c.SCENARIOS)
    eta = None
    if phase=="supplement" and count:
        eta = (usage["seconds"]-start)*(limit-count)/count
    elif phase in ("explore","adapt") and 10<=stats["done"]<total:
        eta = usage["seconds"]*(total-stats["done"])/stats["done"]
    return dict(id=log.id,state=status,parent=m["parent"],created=log.events[0]["at"],updated=last["at"],
                config=spec,phase=phase,fold=fold,usage=usage,budget=b,bytes=log.path.stat().st_size,
                total=total,done=stats["done"],stats=stats,eta=eta,error=last.get("error",""),
                supplement_done=count,supplement_limit=limit,finished="e2" in log.slots,
                result_hash=last.get("fingerprint"),match=last.get("match"))


class Multi(base.Alpha):
    contract = c
    source = "asd05"
    snapshot = staticmethod(snapshot)
    _preflight = staticmethod(c.preflight)
    chart = None

    def __init__(self,profile):
        super().__init__(profile)
        self.root = profile/"multi"
        self.shared = Path.home()/"QuantBacktest"/"ASD-05"/"coordinator"

    def _launch(self,sid,token):
        base.launch(sid,token,"--multi-worker")

    def _run(self,log,start):
        from .runner import Runner
        return Runner(log,start).run()

    def request(self,action,p):
        if action=="options" and p=={}:
            return dict(recipe=c.RECIPE_SHA,contract=c.read_recipe(),scenarios=c.SCENARIOS,folder=str(self.root),
                        assets=c.ASSETS,publication=c.PUBLICATION)
        return super().request(action,p)

    def _export(self,log,full):
        from .export import export
        return export(log,full)

    def _result(self,log,action,p):
        if action=="report" and p.keys()=={"id"}:
            return report.result(log)
        f = p.get("fold")
        if type(f) is int and 0<=f<3 and f"e{f}" in log.slots:
            if (action=="trials" and p.keys()=={"id","fold","offset","eligible"}
                    and type(p["offset"]) is int and 0<=p["offset"]<=40000 and type(p["eligible"]) is bool):
                return report.trials(log,f,p["offset"],p["eligible"])
            if action=="trade" and p.keys()=={"id","fold","index"} and type(p["index"]) is int:
                with self._lock:
                    return report.trade(self,log,f,p["index"])
        raise ValueError("Consulta de resultados fuera del registro.")
