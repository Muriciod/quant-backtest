"""Puente local y reserva exclusiva de ASD-04 por usuario."""
from collections import Counter
from contextlib import closing, ExitStack
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import RLock
from time import monotonic, sleep, process_time
from uuid import uuid4

from ..adaptive.runtime import (ACTIVE, _age, _commands, _last, command, default_profile, prior,
                                state, transition)
from ..config import digest
from ..journal import Journal, Limit, SEALED, _open, _safe, acquire, ids, location, valid_id
from ..resources import hardware, MIB
from ..status import usage_of
from . import campaign, contract as c


def create(root,spec,hw,parent=None,*,c=c):
    meta = dict(schema=1,protocol=c.PROTOCOL,version=c.RECIPE["version"],recipe=c.RECIPE_SHA,
                config=spec,hardware=hw,budget=c.limits(hw,spec,scale=parent.meta["budget"]["scale"] if parent else None),
                signature=digest(spec),
                parent=parent.id if parent else None,reference=campaign.fingerprint(parent) if parent else None,
                expected=parent.slots.get("panel",{}).get("identity") if parent else None)
    return Journal.create(root,meta)


def diagnostic():
    from .inputs import evidence
    return evidence()["aggregate"]["adaptive"]


def _check(log,c=c):
    meta = log.meta
    spec = c.experiment(meta["config"],meta["config"]["preset"])
    if (meta["schema"]!=1 or meta["recipe"]!=c.RECIPE_SHA or meta["protocol"]!=c.PROTOCOL
            or spec!=meta["config"] or digest(spec)!=meta["signature"]
            or meta["version"]!=c.RECIPE["version"] or meta["budget"]!=c.limits(
                meta["hardware"],spec,scale=meta["budget"]["scale"] if meta["parent"] else None)):
        raise ValueError("Contrato de sesión incompatible.")
    last = log.events[-1]
    if last["kind"]=="completed" and campaign.fingerprint(log)!=last["fingerprint"]:
        raise ValueError("Huella de resultado incorrecta.")


def snapshot(log):
    m,last = log.meta,log.events[-1]
    spec = m["config"]
    current = state(log)
    active = current in ACTIVE
    done = proposed = eligible = pruned = attempts = work = errors = batches = 0
    pending,unique = set(),set()
    families,veto,counts = Counter(),Counter(),Counter(duplicates=0,fits=0,predictions=0,hits=0,misses=0)
    phase,fold,budget = "prepare",None,m["budget"]
    batch_end = set()
    for e in log.events:
        kind = e["kind"]
        if kind=="proposed":
            proposed += e["count"]
            batch_end.add(proposed)
        if kind=="training":
            phase,fold = e["phase"],e["fold"]
            if e["stage"]=="internal":
                attempts += 1
                pending.add(e["trial"])
        if kind=="finished":
            work += 1
            counts.update(e["performance"])
            if r:=e["rank"]:
                pending.discard(e["key"])
                done += 1
                batches += done in batch_end
                unique.add(r["number"])
                pruned += r["pruned"]
                eligible += r["eligible"]
                families[r["family"]] += 1
                if r["reason"]:
                    veto[r["reason"]] += 1
        if kind in ("queued","workers"):
            budget = e["limits"]
            pending.clear()
        if kind in ("usage","report","supplement_start"):
            phase = e.get("phase","report")
        if e.get("error"):
            errors += 1
    total = budget["trials"]
    usage = usage_of(log)
    if not active:
        pending.clear()
        usage = usage|{"ram":0}
    eta = None
    if active and 20<=done<total:
        t = usage["seconds"]*(total-done)/done
        eta = [int(t*.75),int(t*1.5)+1]
    reps = c.repetitions(spec)
    prefixes = [""] if reps==1 else [f"c{i}-" for i in range(reps)]
    outer = sum(f"{prefix}e{f}" in log.slots for prefix in prefixes for f in range(3))
    fraction = 1 if current=="completed" else (done+outer)/(total+3*reps+1)
    extra = c.RECIPE["planning"]["supplement"].get(spec["preset"],{})
    item = dict(id=log.id,config=spec,parent=m["parent"],version=m["version"],state=current,
                supplement_done=sum(k.startswith("extra-") for k in log.slots),
                supplement_limit=extra.get("rounds",0)*len(campaign.calibration.SCENARIOS),
                error=last.get("error",""),created=log.events[0]["at"],updated=last["at"],
                done=done,work=work,total=total,attempts=attempts,proposed=proposed,eligible=eligible,
                pruned=pruned,unique=len(unique),families=families,veto=veto,counts=counts,
                rejected=done-eligible,pending=len(pending),abandoned=attempts-done-len(pending),
                errors=errors,batches=batches,batch_total=len(c.batches(spec))*3*c.repetitions(spec),
                progress=fraction,eta=eta,budget=budget,usage=usage,phase=phase,fold=fold,
                fits=counts["fits"],phase_remaining=max(0,c.remaining(budget,phase)-usage["seconds"]),
                bytes=log.path.stat().st_size)
    if current=="completed":
        item.update(result_hash=last["fingerprint"],match=last["match"],
                    decision=log.detail("report").get("decision"))
    return item


def launch(sid,token,flag="--alpha-worker"):
    args = [sys.executable]
    if not getattr(sys,"frozen",False):
        args.extend(["-m","quant_terminal"])
    subprocess.Popen([*args,flag,sid,token],close_fds=True,
                     env=os.environ|{"PYINSTALLER_RESET_ENVIRONMENT":"1"},
                     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))


def _accept(options,profile):
    if (type(options) is not dict or options.keys()-{"preset","accepted","confirmed","trials"}
            or options.get("accepted") is not True or profile=="intensive" and options.get("confirmed") is not True):
        raise ValueError("Confirmá el presupuesto y, para el perfil intensivo, las 24 horas por separado.")


RESERVED = "Primaria ya reservada. Abrí el historial del perfil original para continuar o reproducirla."


class Alpha:
    contract = c
    source = "asd04"
    snapshot = staticmethod(snapshot)

    def _preflight(self):
        from .inputs import preflight
        return preflight()

    def _launch(self,sid,token):
        launch(sid,token)

    def _run(self,log,start):
        from .runner import Runner
        return Runner(log,start).run()

    def __init__(self,profile):
        self.profile = profile
        self.root = profile/"alpha"
        self.shared = Path.home()/"QuantBacktest"/"ASD-04"/"coordinator"
        self._cached = None
        self._lock = RLock()

    def _load(self,sid,verify=False):
        with self._lock:
            return self._read(sid,verify)

    def _read(self,sid,verify):
        log = self._cached
        if verify or log is None or log.id!=sid:
            log = Journal.load(self.root,sid,verify=verify)
        else:
            with closing(_open(log.path)) as db:
                tail = db.execute("SELECT hash FROM events WHERE seq=?",(len(log.events),)).fetchone()
                if tail!=(log.head,):
                    raise ValueError("Cambió el prefijo del diario.")
                for seq,key,raw,head in db.execute(
                        "SELECT seq,slot,event,hash FROM events WHERE seq>? ORDER BY seq",(len(log.events),)):
                    event = json.loads(raw)
                    if (seq!=len(log.events)+1 or event["seq"]!=seq or event.get("key")!=key or
                            digest([log.head,event])!=head):
                        raise ValueError("Cambio de secuencia en el diario.")
                    log._record(event,head)
        _check(log,self.contract)
        self._cached = log
        return log

    def history(self):
        items = []
        for sid in ids(self.root):
            try:
                items.append(self.snapshot(self._load(sid)))
            except (ValueError,KeyError,TypeError,OSError,sqlite3.Error,RecursionError):
                items.append(dict(id=sid,state="corrupt",created="",error="No se pudo verificar el diario."))
        return sorted(items,key=lambda r:r["created"],reverse=True)

    def check(self,config,budget):
        c = self.contract
        c.read_recipe()
        if type(budget) is not dict or budget.keys()!={"preset"}:
            raise ValueError("Elegí una duración.")
        spec = c.experiment(config,budget["preset"])
        hw = hardware(location(self.root))
        b = c.limits(hw,spec)
        proof = None
        if spec["source"]==self.source:
            if _safe(location(self.shared)/"primary.ref").exists():
                raise ValueError(RESERVED)
            proof = self._preflight()
        return dict(config=spec,budget=b,hardware=hw,proof=proof,trials=b["trials"],
                    projection=c.projection(b))

    def _start(self,action,p):
        start,cpu = monotonic(),process_time()
        c = self.contract
        c.read_recipe()
        hw = hardware(location(self.root))
        with ExitStack() as owner:
            owner.enter_context(closing(acquire(self.profile)))
            history = self.history()
            if any(r["state"] in ACTIVE for r in history):
                raise ValueError("Ya hay una investigación en curso.")
            parent = None
            if action=="start":
                opts = p["budget"]
                if type(opts) is not dict:
                    raise ValueError("Falta el perfil.")
                spec = c.experiment(p["config"],opts.get("preset"))
                _accept(opts,spec["preset"])
                if ("trials" in opts or spec["source"]==self.source) and (
                        type(opts.get("trials")) is not int or opts["trials"]!=c.limits(hw,spec)["trials"]):
                    raise ValueError("Cambió la capacidad del equipo. Volvé a comprobar el plan antes de iniciar.")
            else:
                log = self._load(p["id"],verify=True)
                spec = log.meta["config"]
                if action=="repeat":
                    _accept({k:v for k,v in p.items() if k!="id"},spec["preset"])
                    if state(log)!="completed" or log.meta["parent"]:
                        raise ValueError("Solo se reproduce una primaria completa.")
                    parent = log
                elif state(log) not in ("paused","interrupted"):
                    raise ValueError("Esta investigación no se puede reanudar.")
            resume = action=="resume"
            b = c.limits(hw,spec,log.path.stat().st_size//MIB if resume else 0,
                         scale=log.meta["budget"]["scale"] if action!="start" else None)
            real = spec["source"]==self.source
            if real:
                if not getattr(sys,"frozen",False):
                    raise ValueError("El titular debe iniciar la investigación histórica desde el EXE.")
                owner.enter_context(closing(acquire(self.shared)))
                replica = parent or (resume and log.meta["parent"])
                ref = _safe(self.shared/("replica.ref" if replica else "primary.ref"))
                reserved = ref.read_text(encoding="ascii") if ref.exists() else None
                if (reserved and (not resume or reserved!=log.id)
                        or not reserved and resume and len(log.events)>1
                        or not resume and any(r["state"]=="corrupt" or r.get("config",{}).get("source")==self.source
                           and bool(r["parent"])==bool(replica) for r in history)):
                    raise ValueError(RESERVED)
                if replica and _safe(self.shared/"primary.ref").read_text(encoding="ascii")!=(
                        parent.id if parent else log.meta["parent"]):
                    raise ValueError(RESERVED)
                self._preflight()
            if not resume:
                log = create(self.root,spec,hw,parent,c=c)
            if len(log.events)==1:
                _commands(log)
            if real and not reserved:
                pending = ref.with_suffix("."+uuid4().hex+".part")
                with pending.open("x",encoding="ascii") as stream:
                    stream.write(log.id)
                    stream.flush()
                    os.fsync(stream.fileno())
                pending.rename(ref)
            usage = prior(log).copy()
            usage["seconds"] += monotonic()-start
            usage["cpu"] += process_time()-cpu
            for k in ("ram","workers"):
                b[k] = min(b[k],log.meta["budget"][k])
            try:
                c.guard(usage|dict(ram=0,free=hw["free"],available=hw["available"],age=0),b,"prepare")
            except Limit as exc:
                transition(log,"limited",error=str(exc),usage=usage)
                raise ValueError(str(exc)) from exc
            token = uuid4().hex
            if transition(log,"queued",token=token,limits=b,hardware=hw,usage=usage)=="queued":
                try:
                    self._launch(log.id,token)
                except OSError as exc:
                    transition(log,"interrupted",usage=usage,error="No se inició el proceso local.")
                    raise ValueError("Revisá la instalación y reanudá la investigación.") from exc
            return self.snapshot(log)


    def request(self,action,p):
        if type(p) is not dict:
            raise ValueError("Solicitud de investigación inválida.")
        if action=="options" and not p:
            r = c.read_recipe()
            return dict(version=r["version"],recipe=c.RECIPE_SHA,recipe_data=r,profiles=c.PROFILES,
                        grammar=campaign.search.SIZE,assets=c.ASSETS,protocol=c.PROTOCOL,
                        folder=str(self.root),scenarios=r["calibration"]["scenarios"],
                        calibration=c.CALIBRATION,diagnostic=diagnostic())
        if action=="check" and p.keys()=={"config","budget"}:
            return self.check(**p)
        if action=="history" and not p:
            items = self.history()
            return dict(items=items,total=len(items))
        if ((action=="start" and p.keys()=={"config","budget"}) or
                (action=="resume" and p.keys()=={"id"}) or
                (action=="repeat" and "id" in p and p.keys()<={"id","accepted","confirmed"})):
            return self._start(action,p)
        if action=="status" and not p:
            return next((r for r in self.history() if r["state"] in ACTIVE),dict(state="idle"))
        if not valid_id(p.get("id")):
            raise ValueError("Elegí un diario de investigación.")
        log = self._load(p["id"],verify=action=="verify")
        if action=="folder" and p.keys()=={"id"}:
            os.startfile(str(location(self.root)))
            return dict(path=str(self.root))
        if action in ("verify","status") and p.keys()=={"id"}:
            return self.snapshot(log)
        if action in ("pause","cancel") and p.keys()=={"id"}:
            if state(log) in ACTIVE:
                command(log,_last(log,"queued")["token"],action)
                return self.snapshot(log)
            if action=="cancel":
                with closing(acquire(self.profile)):
                    log = self._load(log.id,verify=True)
                    if state(log) in ("paused","interrupted"):
                        log.append("cancelled",usage=prior(log),error="Detenida por el titular.")
                        return self.snapshot(log)
            raise ValueError("La sesión no está activa.")
        if state(log)!="completed":
            raise ValueError("Los resultados exteriores siguen cerrados hasta terminar la investigación.")
        if action=="export" and p.keys()=={"id","full"} and type(p["full"]) is bool:
            with closing(acquire(self.profile)):
                return self._export(self._load(log.id,verify=True),p["full"])
        return self._result(log,action,p)

    def _export(self,log,full):
        from .export import export
        return export(log,full)

    def _result(self,log,action,p):
        from .report import request
        return request(log,action,p)


def coordinate(app,sid,token):
    if not valid_id(sid) or not valid_id(token):
        return 2
    with ExitStack() as owner:
        start = monotonic()
        while True:
            try:
                owner.enter_context(closing(acquire(app.profile)))
                break
            except ValueError:
                if monotonic()-start>10:
                    return 2
                sleep(.1)
        log = app._load(sid,verify=True)
        e = log.events[-1]
        delay = _age(e)-(monotonic()-start)
        if e["kind"]!="queued" or e["token"]!=token or not -1<=delay<60:
            return 2
        if log.meta["config"]["source"]==app.source:
            if not getattr(sys,"frozen",False):
                return 2
            owner.enter_context(closing(acquire(app.shared)))
            name = "replica.ref" if log.meta["parent"] else "primary.ref"
            if _safe(app.shared/name).read_text(encoding="ascii")!=sid:
                return 2
        return app._run(log,start-max(0,delay))
