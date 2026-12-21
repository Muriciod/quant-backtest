"""Puente local para CAL-032. El piloto de publicación no es una opción de la UI."""
from contextlib import closing
import os
import sys
from threading import Lock

from ..alpha import runtime as base
from ..journal import acquire, location
from . import contract as c, share


def estimate(preset,seconds,pairs,total,events):
    if not 0<pairs<total:
        return None
    if preset!="night":
        return round(seconds*(total-pairs)/pairs)
    # Tras la escalera solo restan pares pequeños. No extrapolar su coste desde el espejo.
    count = 0
    for e in reversed(events):
        if e["kind"]=="supplement_done":
            if e["receipt"]["tier"]=="full":
                if count>=10:
                    return round((seconds-e["usage"]["seconds"])*(total-pairs)/count)
                break
            count += 1
    return None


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
    if state in base.ACTIVE:
        eta = estimate(config["preset"],usage["seconds"],pairs,total,log.events)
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
        self._writing = Lock()
        self.transfer = dict(state="idle")
        self.audited = None

    def _output(self,phase,operation):
        if not self._writing.acquire(blocking=False):
            raise ValueError("Ya hay una verificación o exportación en curso.")
        def notify(done,total):
            self.transfer = dict(state="running",phase=phase,done=done,total=total)
        try:
            notify(0,1)
            result = operation(notify)
            self.transfer = self.transfer | dict(state="completed",done=self.transfer["total"])
            return result
        except Exception:
            self.transfer = self.transfer | dict(state="failed")
            raise
        finally:
            self._writing.release()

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
        if action=="transfer" and p=={}:
            return self.transfer
        if action=="folder" and p=={}:
            os.startfile(str(location(self.root)))
            return True
        if action=="pilot" and p=={}:
            return share.pilot_summary(self.profile)
        if action=="example" and type(p) is dict and p.keys()=={"index"}:
            return share.sample(self.profile,p["index"])
        if action=="share" and type(p) is dict and p.keys()=={"full"} and type(p["full"]) is bool:
            return self._output("export",lambda notify:share.export_pilot(self.profile,self.root,p["full"],notify))
        if action=="audit" and (p=={} or type(p) is dict and p.keys()=={"id"}):
            from .audit import audit
            self.audited = None
            self.audited = self._output("audit",lambda notify:
                audit(self.profile/"multi",p["id"],notify) if p else share.archive())
            return self.audited
        if (action=="archive" and type(p) is dict and p.keys()=={"hash"} and self.audited
                and self.audited["result_hash"]==p["hash"]):
            return self._output("export",lambda notify:share.export_audit(self.root,self.audited))
        if action=="options" and p=={}:
            c.read_recipe()
            return dict(version=c.RECIPE["version"],recipe=c.RECIPE_SHA,protocol=c.PROTOCOL,
                        profiles={k:c.PROFILES[k] for k in ("test","night")})
        return super().request(action,p)

    def _result(self,log,action,p):
        if action=="report" and p.keys()=={"id"}:
            return share.report(share.package(self._load(log.id,verify=True)))
        if action=="inspect" and p.keys()=={"id","index"} and type(p["index"]) is int:
            return log.detail("p"+str(p["index"]))
        raise ValueError("Consulta de diagnóstico no disponible.")

    def _export(self,log,full):
        return self._output("export",lambda notify:share.export_session(log,full,notify))
