"""Puente local para CAL-032. El piloto de publicación no es una opción de la UI."""
from contextlib import closing
import sys

from ..alpha import runtime as base
from ..journal import acquire
from . import contract as c


def snapshot(log):
    last, config = log.events[-1],log.meta["config"]
    state = base.state(log)
    usage = base.usage_of(log)
    budget = next((e["limits"] for e in reversed(log.events) if "limits" in e),log.meta["budget"])
    phase = next((e["phase"] for e in reversed(log.events) if "phase" in e),"prepare")
    done = attempts = proposed = pairs = prepared = 0
    for e in log.events:
        if e["kind"]=="charge":
            r = e["record"]
            attempts += r["size"]
            proposed += r["size"]+r["duplicates"]
        elif e["kind"]=="batch":
            done += e["size"]
        elif e["kind"]=="supplement_done":
            pairs += 1
        elif e["kind"]=="market":
            prepared += 1
    total = budget["pairs"]
    progress = dict(prepare=[prepared,total],search=[done,budget["trials"]],
                    calibration=[pairs,total],report=[int("diagnostics" in log.slots),1])
    eta = None
    if state in base.ACTIVE and 0<pairs<total and config["preset"]!="night":
        eta = round(usage["seconds"]*(total-pairs)/pairs)
    error = last.get("error","")
    if state=="interrupted" and not error:
        error = "Se interrumpió el proceso. Se conservan lotes, orden y consumos."
    result = dict(id=log.id,state=state,phase=phase,progress=progress,usage=usage,
                  created=log.events[0]["at"],updated=last["at"],config=config,budget=budget,
                  bytes=log.path.stat().st_size,attempts=attempts,proposed=proposed,
                  error=error,eta=eta,version=log.meta["version"])
    if state=="completed":
        result.update(result_hash=last["fingerprint"],decision=log.detail("diagnostics")["status"])
    return result


class Diagnosis(base.Alpha):
    source = "disabled"
    contract = c
    snapshot = staticmethod(snapshot)

    def __init__(self,profile):
        super().__init__(profile)
        self.root = profile/"diagnosis"

    def _launch(self,sid,token):
        base.launch(sid,token,"--cal-worker")

    def _run(self,log,start):
        from .runner import Runner
        return Runner(log,start).run()

    def check(self,config,budget):
        if type(budget) is not dict or budget.get("preset") not in ("test","night"):
            raise ValueError("Elegí la comprobación o la calibración nocturna.")
        return super().check(config,budget)

    def _start(self,action,p):
        if action=="repeat":
            raise ValueError("La muestra reservada no se repite.")
        if action=="resume":
            preset = self._load(p["id"]).meta["config"]["preset"]
        else:
            options = p["budget"]
            preset = options.get("preset") if type(options) is dict else None
            if type(options) is not dict or type(options.get("trials")) is not int:
                raise ValueError("Primero comprobá los recursos y el plan.")
            if preset=="night" and options.get("confirmed") is not True:
                raise ValueError("Confirmá la reserva nocturna antes de iniciar.")
        if preset not in ("test","night") or preset=="night" and not getattr(sys,"frozen",False):
            raise ValueError("La reserva nocturna solo puede iniciarse desde el EXE.")
        if preset=="night" and action=="start":
            with closing(acquire(self.root)):
                if any(r["state"]=="corrupt" or r["config"]["preset"]=="night" for r in self.history()):
                    raise ValueError("Reserva ya utilizada o sin verificar. Consultá el historial.")
                return super()._start(action,p)
        return super()._start(action,p)

    def request(self,action,p):
        if action=="options" and p=={}:
            c.read_recipe()
            return dict(version=c.RECIPE["version"],recipe=c.RECIPE_SHA,protocol=c.PROTOCOL,
                        profiles={k:c.PROFILES[k] for k in ("test","night")})
        return super().request(action,p)

    def _result(self,log,action,p):
        if action=="report" and p.keys()=={"id"}:
            return log.detail("diagnostics")
        if action=="inspect" and p.keys()=={"id","index"} and type(p["index"]) is int:
            return log.detail("p"+str(p["index"]))
        raise ValueError("Consulta de diagnóstico no disponible.")

    def _export(self,log,full):
        raise ValueError("La exportación requiere un informe verificado.")
