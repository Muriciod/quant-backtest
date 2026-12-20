"""Puente local. El coordinador posee el diario y sobrevive al cierre de la ventana."""
from contextlib import closing, ExitStack
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from time import monotonic, sleep
from uuid import uuid4

from ..config import digest
from ..journal import Journal, Limit, SEALED, _open, _safe, acquire, ids, location, valid_id
from ..resources import MIB, PROFILES, capacity, hardware
from ..status import INACTIVE, state_of, usage_of
from . import campaign
from .contract import (ASSETS, BUDGET as B, CALIBRATION, PROTOCOL, RECIPE, RECIPE_SHA,
                       batches, experiment, read_recipe)

ACTIVE = ("queued","running","pausing","stopping")
SCHEMA = 1
RESERVED = "Primaria reservada. Abrí el historial del perfil original para reanudar o pedir una réplica fiel."


def limits(hw,spec,options,*,replica=False,spent=0):
    if type(options) is not dict or options.keys() != {"preset","profile"}:
        raise ValueError("Elegí duración y perfil de recursos.")
    preset,profile = options["preset"],options["profile"]
    if (type(preset) is not str or preset not in B["presets"] or profile not in ("saving","balanced","intensive")
            or preset=="test" and spec["source"]=="asd03"):
        raise ValueError("El presupuesto de prueba solo admite datos ficticios. Revisá el perfil y la duración.")
    need = B["output_mib"]*(2 if spec["source"]=="asd03" and not replica else 1) + B["reserve_mib"]
    if hw["free"]+spent//MIB < need:
        raise ValueError(f"Falta espacio de disco para el presupuesto y la reserva de seguridad de {need} MiB.")
    ram = min(hw["ram"]//2,7*hw["available"]//10)
    usable = min(ram,hw["available"]-B["free_ram_mib"])
    workers = min(PROFILES[profile],B["workers"],capacity(hw),(usable-B["coordinator_mib"])//B["worker_mib"])
    if workers < 1:
        raise ValueError("Memoria disponible insuficiente para un trabajador y el coordinador.")
    return dict(**options,workers=workers,threads=B["threads"],ram=ram,storage=B["journal_mib"],
                seconds=B["presets"][preset],output=B["output_mib"])


def guard(usage,budget,offset):
    if usage["cpu"]>=B["compute_cpu_s"]:
        raise Limit("Se alcanzó el tope acumulado de CPU reservado para cálculo.")
    if usage["seconds"]>=B["compute_s"] or budget["preset"]=="test" and usage["seconds"]>=budget["seconds"]-10:
        raise Limit("Se alcanzó el límite de tiempo activo. Se reservó el margen de cierre.")
    if usage["ram"]>budget["ram"]:
        raise Limit("Se alcanzó el límite de RAM del investigador.")
    if usage["available"]<B["free_ram_mib"]:
        raise Limit("Falta memoria para conservar la reserva del sistema.")
    if usage["free"]<B["reserve_mib"]+64:
        raise Limit("Se alcanzó la reserva de disco.")
    if usage["age"]>B["timeout_s"]:
        raise Limit("Se agotó el tiempo permitido para una operación.")
    if budget["preset"]=="balanced" and usage["seconds"]-offset>=budget["seconds"]-10:
        return "paused"


def _commands(log):
    with closing(_open(log.path)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS commands(token TEXT, action TEXT, PRIMARY KEY(token,action))")


def create(root,spec,hw,options,parent=None):
    spec = experiment(spec)
    budget = limits(hw,spec,options,replica=parent is not None)
    reference = campaign.fingerprints(parent) if parent else None
    expected = parent.slots["panel"]["identity"] if parent else None
    meta = dict(schema=SCHEMA,protocol=PROTOCOL,version=RECIPE["version"],recipe=RECIPE_SHA,
                config=spec,hardware=hw,budget=budget,signature=digest(spec),
                parent=parent.id if parent else None,reference=reference,expected=expected)
    log = Journal.create(root,meta)
    _commands(log)
    return log


def _check(log):
    m = log.meta
    spec = experiment(m["config"])
    b = m["budget"]
    opts = {k:b[k] for k in ("profile","preset")}
    if (m["schema"]!=SCHEMA or m["protocol"]!=PROTOCOL or m["recipe"]!=RECIPE_SHA
            or m["version"]!=RECIPE["version"] or digest(spec)!=m["signature"] or spec!=m["config"]
            or b!=limits(m["hardware"],spec,opts,replica=bool(m["parent"]))):
        raise ValueError("El contrato de investigación cambió. Se conserva el diario.")
    if (log.events[-1]["kind"]=="completed"
            and log.events[-1].get("fingerprint")!=digest(campaign.fingerprints(log))):
        raise ValueError("La huella del resultado no coincide.")


def _last(log,kind):
    return next((e for e in reversed(log.events) if e["kind"]==kind),None)


def _age(e):
    return (datetime.now(UTC)-datetime.fromisoformat(e["at"])).total_seconds()


def prior(log):
    usage = usage_of(log)
    if len(log.events)==1 or log.events[-1]["kind"] in INACTIVE:
        return usage
    queued = _last(log,"queued")
    last = log.events[-1]
    gap = max(B["orphan_s"],min(B["timeout_s"]+B["orphan_s"],_age(last)))
    workers = (queued["limits"] if queued else log.meta["budget"])["workers"]
    return usage | dict(seconds=usage["seconds"]+gap,cpu=usage["cpu"]+gap*(1+workers),ram=0)


def _requested(db,token):
    actions = {row[0] for row in db.execute("SELECT action FROM commands WHERE token=?",(token,))}
    if "cancel" in actions:
        return "stopping"
    if "pause" in actions:
        return "pausing"


def command(log,token,action=None):
    with closing(_open(log.path)) as db, db:
        if action is not None:
            if action not in ("pause","cancel"):
                raise ValueError("Comando de control inválido.")
            db.execute("BEGIN IMMEDIATE")
            queued = _last(log,"queued")
            newer = db.execute("SELECT event FROM events WHERE seq>?",(len(log.events),))
            if (not queued or queued["token"]!=token or log.events[-1]["kind"] in INACTIVE
                    or any(json.loads(row[0])["kind"] in INACTIVE+("queued",) for row in newer)):
                raise ValueError("El estado de la investigación cambió. Volvé a consultar el diario.")
            db.execute("INSERT OR IGNORE INTO commands VALUES (?,?)",(token,action))
        return _requested(db,token)


def transition(log,kind,**fields):
    # Una orden aceptada debe prevalecer incluso entre el último sondeo y el cierre.
    with closing(_open(log.path)) as db:
        db.execute("BEGIN IMMEDIATE")
        owner = _last(log,"queued")
        pending = _requested(db,owner["token"]) if owner else None
        if pending=="stopping":
            kind,fields = "cancelled",dict(usage=fields["usage"],error="Detenida por el titular.")
        elif pending=="pausing" and kind=="completed":
            kind,fields = "paused",dict(usage=fields["usage"],error="")
        return log.append(kind,transaction=db,**fields)["kind"]


def state(log):
    last = log.events[-1]
    if last["kind"]=="queued":
        base = "queued" if -1<=_age(last)<60 else "interrupted"
    else:
        base = state_of(log)
    if base in ACTIVE or base=="interrupted":
        owner = _last(log,"queued")
        pending = command(log,owner["token"]) if owner else None
        if base in ACTIVE:
            return pending or base
        if pending=="stopping":
            return "cancelled"
    return base


def snapshot(log):
    current = state(log)
    pending = {}
    done = trained = pruned = proposed = rejected = eligible = abandoned = 0
    work = 0
    numbers = set()
    phase,fold,batch = "prepare",0,None
    for e in log.events:
        kind = e["kind"]
        if kind=="proposed":
            proposed += len(e["rules"])
        if kind=="training":
            pending[e["trial"]] = e
            phase,fold,batch = e["stage"],e["fold"],e["batch"]
        if kind=="finished":
            work += 1
            pending.pop(e["key"],None)
            if e["stage"]=="internal":
                r = e["row"]
                done += 1
                trained += r["fits"]
                pruned += int(r["pruned"])
                eligible += int(r["eligible"])
                rejected += int(not r["eligible"])
                numbers.add(r["rule"]["number"])
        if kind in INACTIVE + ("queued",):
            abandoned += len(pending)
            pending.clear()
    if current in INACTIVE:
        abandoned += len(pending)
        pending.clear()
    meta = log.meta
    queued = _last(log,"queued")
    workers = _last(log,"workers")
    budget = queued["limits"] if queued else meta["budget"]
    if workers and queued and workers["seq"]>queued["seq"]:
        budget = workers["limits"]
    usage = usage_of(log)
    if current not in ACTIVE:
        usage = usage | {"ram":0}
    total = sum(batches(meta["config"]))*3
    fraction = work/(total+15)
    eta = None
    if current=="running" and done and fraction<1:
        t = usage["seconds"]*(1-fraction)/fraction
        spread = .25+.6*(1-fraction)
        eta = [int(t*(1-spread)),int(t*(1+spread))+1]
    item = dict(id=log.id,state=current,created=log.events[0]["at"],updated=log.events[-1]["at"],
                budget=budget,usage=usage,parent=meta["parent"],config=meta["config"],version=meta["version"],
                phase=phase,fold=fold,batch=batch,done=done,total=total,work=work,progress=fraction,
                proposed=proposed,unique=len(numbers),pruned=pruned,rejected=rejected,eligible=eligible,
                fits=trained,abandoned=abandoned,pending=sum(e["stage"]=="internal" for e in pending.values()),
                attempts=sum(e["kind"]=="training" for e in log.events),errors=sum(bool(e.get("error")) for e in log.events),
                bytes=log.path.stat().st_size,eta=eta,error=log.events[-1].get("error",""))
    if current=="completed":
        item.update(result_hash=log.events[-1]["fingerprint"],match=log.events[-1]["match"],
                    decision=campaign.results(log)["decision"])
    return item


def launch(sid,token):
    args = [sys.executable]
    if not getattr(sys,"frozen",False):
        args.extend(["-m","quant_terminal"])
    args.extend(["--night",sid,token])
    env = os.environ | {"PYINSTALLER_RESET_ENVIRONMENT":"1"}
    subprocess.Popen(args,env=env,close_fds=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))


def default_profile():
    return Path(os.environ["LOCALAPPDATA"])/"QuantTerminal"/"discovery"


def _historical():
    try:
        from . import inputs
    except ImportError as exc:
        raise ValueError("Históricos bloqueados. Falta la publicación de elegibilidad de ASD-03.") from exc
    return inputs


class Night:
    def __init__(self,profile):
        self.profile = profile
        self.root = profile/"night"
        self.shared = Path.home()/"QuantBacktest"/"ASD-03"/"coordinator"

    def check(self,config,budget):
        read_recipe()
        spec = experiment(config)
        hw = hardware(location(self.root))
        resources = limits(hw,spec,budget)
        dates = RECIPE["designs"][spec["design"]]
        proof = None
        if spec["source"]=="asd03":
            with closing(acquire(self.profile)):
                if _safe(location(self.shared)/"primary.ref").exists():
                    raise ValueError(RESERVED)
                proof = _historical().preflight()
        return dict(budget=resources,hardware=hw,config=spec,proof=proof,
                    trials=3*sum(batches(spec)),start=dates["start"],end=dates["outer"][-1])

    def history(self):
        items = []
        for sid in ids(self.root):
            try:
                log = Journal.load(self.root,sid)
                _check(log)
                items.append(snapshot(log))
            except (ValueError,KeyError,TypeError,OSError,sqlite3.Error,RecursionError):
                items.append(dict(id=sid,state="corrupt",created="",error="No se pudo verificar el diario."))
        return sorted(items,key=lambda r:r["created"],reverse=True)

    def _start(self,action,p):
        read_recipe()
        hw = hardware(location(self.root))
        with ExitStack() as owner:
            owner.enter_context(closing(acquire(self.profile)))
            history = self.history()
            if any(item["state"] in ACTIVE for item in history):
                raise ValueError("Ya hay una investigación activa. Abrila desde el historial.")
            parent = None
            if action=="start":
                spec = experiment(p["config"])
                options = p["budget"]
            else:
                log = Journal.load(self.root,p["id"],verify=True)
                _check(log)
                spec = log.meta["config"]
                last = _last(log,"queued")
                b = last["limits"] if last else log.meta["budget"]
                options = p.get("budget",{k:b[k] for k in ("preset","profile")})
                if action=="repeat":
                    if state(log)!="completed":
                        raise ValueError("Solo se reproducen campañas completas.")
                    parent = log
                elif state(log) not in ("paused","interrupted"):
                    raise ValueError("Solo se reanuda una pausa o una interrupción.")
                elif type(options) is not dict or (options.get("preset")=="test")!=(b["preset"]=="test"):
                    raise ValueError("La prueba conserva su presupuesto original.")
            real = spec["source"]=="asd03"
            if real:
                limits(hw,spec,options,replica=bool(parent) or action=="resume" and bool(log.meta["parent"]),
                       spent=log.path.stat().st_size if action=="resume" else 0)
                owner.enter_context(closing(acquire(self.shared)))
                ref = _safe(self.shared/"primary.ref")
                first = ref.read_text(encoding="ascii") if ref.exists() else None
                # Un corte entre la creación de SQLite y la reserva deja solo el evento inicial.
                unstarted = (action=="resume" and first is None and not log.meta["parent"]
                             and len(log.events)==1 and log.events[0]["kind"]=="created")
                if (any(r["state"]=="corrupt" or r.get("config")==spec and r["state"] not in SEALED
                        and r["id"]!=p.get("id") for r in history)
                        or action=="start" and (first is not None or any(r.get("config")==spec for r in history))
                        or action=="repeat" and first!=parent.id
                        or action=="resume" and not unstarted and first!=(log.meta["parent"] or log.id)):
                    raise ValueError(RESERVED)
                # La vista previa puede llevar horas abierta. Verificar antes de consumir la primaria.
                _historical().preflight()
            if action!="resume":
                log = create(self.root,spec,hw,options,parent)
            elif len(log.events)==1:
                _commands(log)
            if real and (action=="start" or unstarted):
                pending = self.shared/(uuid4().hex+".part")
                with pending.open("x",encoding="ascii") as stream:
                    stream.write(log.id)
                    stream.flush()
                    os.fsync(stream.fileno())
                pending.rename(ref)
            usage = prior(log)
            budget = limits(hw,spec,options,replica=bool(log.meta["parent"]),spent=log.path.stat().st_size)
            try:
                guard(usage|dict(ram=0,free=hw["free"],available=hw["available"],age=0),budget,usage["seconds"])
            except Limit as exc:
                transition(log,"limited",error=str(exc),usage=usage)
                raise ValueError(str(exc)) from exc
            token = uuid4().hex
            if transition(log,"queued",token=token,limits=budget,hardware=hw,usage=usage)!="queued":
                return snapshot(log)
            try:
                launch(log.id,token)
            except OSError as exc:
                transition(log,"interrupted",usage=usage,error="No se pudo iniciar el proceso independiente.")
                raise ValueError("Revisá la instalación y reanudá la investigación.") from exc
            return snapshot(log)

    def request(self,action,p):
        if type(p) is not dict:
            raise ValueError("Solicitud inválida.")
        if action=="options" and not p:
            read_recipe()
            return dict(grammar=RECIPE["grid"]["size"],version=RECIPE["version"],recipe=RECIPE_SHA,
                        assets=ASSETS,allowed=["1h","4h"],excluded=RECIPE["input"]["feasibility_only"],
                        costs=RECIPE["cost_per_side_bp"],capital=RECIPE["capital_usdt"],
                        maximum=B["active_s"],cpu=B["cpu_s"],presets=B["presets"],output=B["output_mib"],
                        scenarios=CALIBRATION["scenarios"],hardware=hardware(location(self.root)),
                        folder=r"%LOCALAPPDATA%\QuantTerminal\discovery\night")
        if action=="check" and p.keys()=={"config","budget"}:
            return self.check(**p)
        if action=="history" and not p:
            items = self.history()
            return dict(items=items,total=len(items))
        if ((action=="start" and p.keys()=={"config","budget"}) or
                (action in ("resume","repeat") and "id" in p and p.keys()<={"id","budget"})):
            return self._start(action,p)
        if action=="status" and not p:
            return next((r for r in self.history() if r["state"] in ACTIVE),dict(state="idle"))
        if "id" not in p:
            raise ValueError("Elegí un diario de investigación.")
        log = Journal.load(self.root,p["id"])
        _check(log)
        if action=="verify" and p.keys()=={"id"}:
            if log.events[-1]["kind"] in SEALED:
                log = Journal.load(self.root,p["id"],verify=True)
                _check(log)
            else:
                # Leer por clave permite al coordinador confirmar nuevos resultados entre lecturas.
                for key,event in log.slots.items():
                    if "sha" in event:
                        log.detail(key)
            return snapshot(log)
        if action=="status" and p.keys()=={"id"}:
            return snapshot(log)
        if action in ("pause","cancel") and p.keys()=={"id"}:
            if state(log) in ACTIVE:
                command(log,_last(log,"queued")["token"],action)
                return snapshot(log)
            if action=="cancel":
                with closing(acquire(self.profile)):
                    log = Journal.load(self.root,p["id"],verify=True)
                    if state(log) in ("paused","interrupted"):
                        log.append("cancelled",usage=prior(log),error="Detenida por el titular.")
                        return snapshot(log)
            raise ValueError("La investigación no está en curso.")
        if state(log)!="completed":
            raise ValueError("El informe y los exteriores siguen cerrados hasta completar todos los cortes.")
        from . import report
        return report.request(log,action,p)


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
        log = Journal.load(app.root,sid)
        e = log.events[-1]
        if e["kind"]!="queued" or e["token"]!=token or _age(e)>=60:
            return 2
        _check(log)
        if log.meta["config"]["source"]=="asd03":
            owner.enter_context(closing(acquire(app.shared)))
            ref = _safe(app.shared/"primary.ref").read_text(encoding="ascii")
            if ref!=(log.meta["parent"] or sid):
                return 2
        from .runner import Runner
        return Runner(log,start).run()
