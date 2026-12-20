"""Un coordinador por perfil. Solo se despacha el exterior después de guardar la elección."""
from contextlib import ExitStack, closing
from datetime import UTC, datetime
import os
import shutil
import sqlite3
from threading import RLock, Thread, get_native_id
from time import monotonic, sleep, thread_time

import psutil

from quant_backtest import __version__
from .config import ASSETS, GROUPS, INTERVALS, MODELS, PROTOCOL, SCENARIOS, digest, experiment
from .data import SPOT, spot_path
from .evaluation import classify, select
from .futures import contract, publication, report, search, sources
from .journal import Journal, Limit, SEALED, acquire, ids, location
from .models import grid
from .resources import MIB, PROFILES, RESERVE, budget, capacity, hardware, preset
from .status import INACTIVE, snapshot, state_of, usage_of
from .workers import Worker

CPU_SECONDS = 7200
ENGINE = "756d74374514e7291b654e9feb20419c473ea69a"


def _options(root, project):
    hw = hardware(location(root))
    try:
        local = all(spot_path(project, asset) for asset in SPOT)
    except (ValueError, OSError):
        local = False
    return dict(defaults=experiment({}), asd=experiment({"source": "asd"}), local=local,
                assets=list(ASSETS), models=list(MODELS), features=GROUPS, intervals=list(INTERVALS),
                scenarios=list(SCENARIOS), hardware=hw, capacity=capacity(hw),
                profiles={p: preset(p, hw) for p in PROFILES}, futures=contract.options())


def _contract(config):
    if contract.applies(config):
        return contract.experiment(config), contract.grid, contract.RECIPE_SHA, contract.PROTOCOL
    return experiment(config), grid, ENGINE, PROTOCOL


def _budget(options, hw, spec):
    if contract.applies(spec):
        return contract.limits(options, hw, spec["source"] == "asd02")
    return budget(options, hw, spec["source"] == "asd")


def _check(log, hw):
    meta = log.meta
    spec, rules, engine, protocol = _contract(meta["config"])
    limits = meta["budget"]
    versions = (contract.VERSION,) if contract.applies(spec) else ("0.27.0", "0.28.0", __version__)
    if (meta["version"] not in versions or meta["engine"] != engine or meta["protocol"] != protocol
            or meta["signature"] != digest(spec) or rules(spec) != meta["grid"]
            or limits["profile"] not in PROFILES):
        raise ValueError("Cambió la versión, el protocolo o la grilla de la investigación.")
    _budget(limits | {"profile": "custom"}, hw, spec)
    if contract.applies(spec):
        for fold in range(3):
            chosen = log.slots.get(f"s{fold}")
            if chosen is not None:
                inside = [log.slots[_inner(fold, r["number"])] for r in meta["grid"]]
                if (any(e["seq"] >= chosen["seq"] for e in inside)
                        or chosen["rule"] != search.select([e["row"] for e in inside])
                        or chosen["rule_sha"] != digest(chosen["rule"])):
                    raise ValueError("La elección guardada no coincide con los ensayos.")
            outside = log.slots.get(f"e{fold}")
            if outside and (not chosen or outside["seq"] <= chosen["seq"]
                            or outside["row"]["rule"] != chosen["rule"]):
                raise ValueError("Exterior sin elección previa verificada.")


def _search(spec, rules):
    # Comparar las reglas efectivas sin perder la huella de las opciones solicitadas.
    inputs = {k: v for k, v in spec.items() if k not in ("models", "features", "trials")}
    return digest([inputs, rules])


def _history(root):
    result = []
    for sid in ids(root):
        try:
            log = Journal.load(root, sid)
            data = snapshot(log)
            data["search"] = _search(data["config"], data["grid"])
            result.append({k: data[k] for k in ("id", "state", "created", "updated", "config", "signature", "search",
                                                 "parent", "duplicate", "done", "total", "candidates", "error",
                                                 "rejected", "usage", "match", "result_hash")})
        except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, RecursionError):
            result.append(dict(id=sid, state="corrupt", created="", error="No se pudo verificar el diario."))
    return sorted(result, key=lambda r: r["created"], reverse=True)


def _inner(fold, number):
    return f"i{fold}-{number}"


class Campaign:
    def __init__(self, log, project, owner):
        self.log, self.project, self.owner = log, project, owner
        self.state, self.error = "running", ""
        self.limits = log.meta["budget"]
        config = log.meta.get("config", {})
        self.futures = contract.applies(config)
        self.historical = config.get("source") == "asd02"
        self.pool, self.pids = [], []
        self.prior = usage_of(log) | {"ram": 0}
        if len(log.events) > 1 and state_of(log, exclusive=True) == "interrupted":
            # Recuperación conservadora del tiempo entre el último latido y una interrupción.
            gap = 30 if self.futures else 3
            self.prior["seconds"] += gap
            self.prior["cpu"] += gap*(1+self.limits["workers"]*self.limits["threads"])
        self.usage = self.prior.copy()
        self.thread = Thread(target=self._run, name="Discovery Lab", daemon=False)

    def _measure(self):
        elapsed = monotonic()-self.started
        cpu = thread_time()-self.initial_cpu
        memory = 0
        for w in self.pool:
            with w.stats.oneshot():
                times = w.stats.cpu_times()
                cpu += times.user + times.system
                memory += w.stats.memory_info().rss
        self.usage = dict(cpu=self.prior["cpu"]+cpu, seconds=self.prior["seconds"]+elapsed,
                          ram=memory/MIB, peak=max(memory/MIB, self.usage["peak"]))
        cpu_limit = contract.BUDGET["per_run_cpu_s"] if self.futures else CPU_SECONDS
        safety = 15 if self.historical else 2
        if self.usage["cpu"] >= cpu_limit - safety*(1+self.limits["workers"]*self.limits["threads"]):
            raise Limit("Se alcanzó el límite acumulado de CPU.")
        deadline = self.log.meta.get("deadline")
        if deadline and (datetime.fromisoformat(deadline)-datetime.now(UTC)).total_seconds() <= safety:
            raise Limit("Se alcanzó el plazo UTC del piloto.")
        if self.usage["seconds"] >= self.limits["seconds"]-(safety if self.historical else 0):
            raise Limit("Se agotó la duración máxima.")
        if self.usage["ram"] > self.limits["ram"] or psutil.virtual_memory().available < RESERVE*MIB:
            raise Limit("Se alcanzó el límite de RAM o la reserva de memoria.")
        reserve = contract.BUDGET["reserve_mib"]+32 if self.historical else RESERVE
        if shutil.disk_usage(self.log.path.parent).free < reserve*MIB:
            raise Limit("Se alcanzó la reserva de disco.")
        if elapsed-self.heartbeat >= 1:
            self.log.append("usage", usage=self.usage)
            self.heartbeat = elapsed

    def _prepared(self, data):
        identity = dict(versions=data["versions"], hashes=data["hashes"], clock_sha=digest(data["clock"]))
        expected = self.log.slots.get("panel") or self.log.meta.get("expected")
        if expected and any(expected[k] != v for k, v in identity.items()):
            raise ValueError("Las huellas del panel, el reloj o las versiones cambiaron.")
        if "panel" not in self.log.slots:
            self.log.append("prepared", key="panel", detail={"clock": data["clock"]}, **identity)

    def _receive(self, worker):
        kind, data = worker.pipe.recv()
        if kind == "error":
            raise ValueError("Falló el cálculo local. "+data)
        if kind == "ready":
            self._prepared(data)
            worker.ready = True
            return
        key, fold, stage, rule = worker.task
        if kind != "result" or (data["fold"], data["stage"], data["rule"]) != (fold, stage, rule):
            raise ValueError("Respuesta de trabajador fuera de secuencia.")
        if stage == "external" and not self.futures:
            data["joint_state"] = (classify(self.log.slots[_inner(fold, rule["number"])]["row"], data)
                                   if rule else "Efectivo")
        row = {k: v for k, v in data.items() if k != "windows"}
        self.log.append("finished", key=key, detail=data, row=row, fold=fold, stage=stage,
                        state=data.get("joint_state", data["state"]), usage=self.usage,
                        number=rule["number"] if rule else None)
        worker.task = None

    def _dispatch(self):
        slots = self.log.slots
        for fold in range(3):
            if f"e{fold}" in slots:
                continue
            trials = [(_inner(fold, r["number"]), fold, "internal", r) for r in self.log.meta["grid"]]
            if all(k in slots for k, *_ in trials):
                chosen = f"s{fold}"
                if chosen not in slots:
                    choose = search.select if self.futures else select
                    rule = choose([slots[k]["row"] for k, *_ in trials])
                    self.log.append("selected", key=chosen, fold=fold, rule=rule, rule_sha=digest(rule),
                                    number=rule["number"] if rule else None)
                trials = [(f"e{fold}", fold, "external", slots[chosen]["rule"])]
            busy = {w.task[0] for w in self.pool if w.task}
            todo = (t for t in trials if t[0] not in slots and t[0] not in busy)
            for worker in self.pool:
                if worker.task or self.state != "running":
                    continue
                task = next(todo, None)
                if task is None:
                    break
                key, _, stage, rule = task
                self.log.append("training", trial=key, fold=fold, stage=stage,
                                number=rule["number"] if rule else None, model=rule["model"] if rule else None)
                worker.task = task
                worker.pipe.send((fold, stage, rule))
            return False
        return True

    def _loop(self):
        self._measure()
        for _ in range(self.limits["workers"]):
            if self.state != "running":
                break
            w = Worker(self.log.meta["config"], self.project, self.limits)
            self.pool.append(w)
            self.pids.append(w.process.pid)
        while True:
            self._measure()
            if self.state == "stopping":
                return "cancelled"
            for worker in self.pool:
                if worker.pipe.poll():
                    self._receive(worker)
                elif not worker.process.is_alive():
                    raise ValueError("Se interrumpió un trabajador de cálculo.")
            if self.state == "pausing" and not any(w.task for w in self.pool):
                return "paused"
            if self.state == "running" and self.pool and all(w.ready for w in self.pool):
                if self._dispatch():
                    return "completed"
            sleep(.025)

    def _run(self):
        self.started, self.initial_cpu, self.heartbeat = monotonic(), thread_time(), 0.
        end = "failed"
        try:
            self.log.append("running", pid=os.getpid(), birth=psutil.Process().create_time(),
                            tid=get_native_id(), usage=self.prior)
            end = self._loop()
            self._measure()
        except Limit as exc:
            end, self.error = "limited", str(exc)
        except ValueError as exc:
            self.error = str(exc)[:300]
        except Exception as exc:
            self.error = f"Se interrumpió la investigación ({type(exc).__name__}). Se conserva el último corte."
        finally:
            try:
                for worker in self.pool:
                    try:
                        worker.close()
                    except (OSError, ValueError) as exc:
                        end = "failed"
                        self.error += f" Falló el cierre de un trabajador ({type(exc).__name__})."
                self.pids.clear()
                self.usage = self.usage | {"ram": 0}
                self.log.append(end, usage=self.usage, error=self.error, result_hash=self.log.result_hash)
            except (OSError, ValueError, sqlite3.Error):
                end, self.error = "interrupted", "No se pudo guardar el cierre. Revisá el diario y el disco."
            finally:
                self.owner.close()
                self.state = end


class DiscoveryRuntime:
    def __init__(self, root):
        self.root = root
        self.lock = RLock()
        self.current = None
        self.closed = False

    @property
    def active(self):
        return self.current is not None and self.current.state not in INACTIVE

    def _launch(self, action, payload, project, *, pilot=None):
        if self.active:
            raise ValueError("Ya hay una investigación en marcha.")
        hw = hardware(location(self.root))
        if action == "start":
            spec, _, _, _ = _contract(payload["config"])
            limits = _budget(payload.get("budget", {}), hw, spec)
            if spec["source"] == "asd02" and not sources.available(contract.HISTORY):
                raise ValueError(sources.MISSING)
        owner = ExitStack()
        try:
            owner.enter_context(closing(acquire(self.root)))
            parent = expected = reference = None
            if action in ("repeat", "resume"):
                log = Journal.load(self.root, payload["id"], verify=True)
                _check(log, hw)
                spec = log.meta["config"]
                if spec["source"] == "asd02" and not sources.available(contract.HISTORY):
                    raise ValueError(sources.MISSING)
                state = state_of(log, exclusive=True)
                if action == "resume" and state not in ("paused", "interrupted"):
                    raise ValueError("Solo se puede reanudar una pausa o interrupción.")
                if action == "repeat":
                    if contract.applies(log.meta["config"]) and state != "completed":
                        raise ValueError("Campaña pendiente o incompleta. Solo se replican estudios terminados.")
                    parent = log.id
                    spec, limits = log.meta["config"], log.meta["budget"]
                    if "panel" in log.slots:
                        expected = {k: log.slots["panel"][k] for k in ("hashes", "versions", "clock_sha")}
                    if state == "completed":
                        reference = log.result_hash
            if spec["source"] == "asd02":
                owner.enter_context(closing(acquire(sources.data_root().parent/"replays")))
                if action in ("start", "repeat") and pilot is None:
                    published = publication.load()
                    expected = {k:published[k] for k in ("hashes","clock_sha","versions")}
                    reference = published["result_hash"]
            if action != "resume":
                spec, make_grid, engine, protocol = _contract(spec)
                rules = make_grid(spec)
                search_id = _search(spec, rules)
                matches = [r for r in _history(self.root) if r.get("search") == search_id]
                futures = contract.applies(spec)
                if futures and any(r["state"] not in SEALED for r in matches):
                    raise ValueError("Hay una campaña pendiente. Reanudala para conservar los límites acumulados.")
                duplicate = matches[0]["id"] if matches else None
                meta = dict(config=spec, budget=limits, parent=parent, duplicate=duplicate, hardware=hw,
                            signature=digest(spec), version=contract.VERSION if futures else __version__,
                            engine=engine, protocol=protocol,
                            grid=rules, expected=expected, reference=reference)
                if pilot is not None:
                    if spec["source"] != "asd02" or pilot not in ("primary", "replica"):
                        raise ValueError("Etapa del piloto inválida.")
                    meta.update(pilot=pilot, deadline=contract.BUDGET[pilot+"_deadline"])
                log = Journal.create(self.root, meta)
            campaign = Campaign(log, project, owner)
            campaign.thread.start()
        except BaseException:
            owner.close()
            raise
        self.current = campaign
        return snapshot(log, campaign)

    def request(self, action, p, project):
        with self.lock:
            if self.closed:
                raise ValueError("Ventana cerrada.")
            if "id" in p and not Journal(self.root, p["id"]).path.is_file():
                raise ValueError("Investigación inexistente.")
            if action == "options" and not p:
                return _options(self.root, project)
            if action == "study" and not p:
                return publication.overview()
            if action == "example" and "name" in p and p.keys() <= {"name", "reveal"}:
                return publication.example(**p)
            if action == "history" and p.keys() <= {"offset"}:
                offset = p.get("offset", 0)
                if type(offset) is not int or offset < 0:
                    raise ValueError("Página inválida.")
                entries = _history(self.root)
                return dict(items=entries[offset:offset+25], total=len(entries))
            if ((action == "start" and "config" in p and p.keys() <= {"config", "budget"})
                    or (action in ("resume", "repeat") and p.keys() == {"id"})):
                try:
                    return self._launch(action, p, project)
                except Limit as exc:
                    raise ValueError(str(exc)) from exc
            current = self.current
            sid = p.get("id", current.log.id if current else None)
            if action == "status" and p.keys() <= {"id"}:
                if not p and not current:
                    return dict(state="idle")
                if current and current.log.id == sid and self.active:
                    return snapshot(current.log, current)
                log = Journal.load(self.root, sid)
                if current and current.state == "interrupted" and current.log.head == log.head:
                    return snapshot(log, current)
                return snapshot(log)
            if action in ("pause", "cancel") and p.keys() == {"id"}:
                if current and current.log.id == sid and self.active:
                    if current.state == "stopping":
                        raise ValueError("Ya se está deteniendo la investigación.")
                    current.state = "pausing" if action == "pause" else "stopping"
                    return snapshot(current.log, current)
                if action == "cancel":
                    with closing(acquire(self.root)):
                        log = Journal.load(self.root, sid, verify=True)
                        if state_of(log, exclusive=True) not in ("paused", "interrupted"):
                            raise ValueError("Esta campaña ya terminó.")
                        log.append("cancelled", usage=usage_of(log), result_hash=log.result_hash)
                        return snapshot(log)
        if action in report.ACTIONS and {"id", "key"} <= p.keys():
            return report.query(Journal.load(self.root, sid), action, p)
        if action == "detail" and p.keys() == {"id", "key"}:
            log = Journal.load(self.root, sid)
            if contract.applies(log.meta["config"]):
                raise ValueError("Usá la consulta de futuros con revelación explícita.")
            if type(p["key"]) is str and log.slots.get(p["key"], {}).get("kind") == "finished":
                return log.detail(p["key"])
        if action == "verify" and p.keys() == {"id"}:
            return snapshot(Journal.load(self.root, sid, verify=True))
        if action == "export" and p.keys() == {"id"}:
            with closing(acquire(self.root)):
                log = Journal.load(self.root, sid, verify=True)
                if state_of(log, exclusive=True) not in SEALED:
                    raise ValueError("Finalizá la campaña antes de exportarla.")
                if contract.applies(log.meta["config"]) and state_of(log, exclusive=True) != "completed":
                    raise ValueError("Resultados incompletos de futuros protegidos.")
                try:
                    return log.export()
                except Limit as exc:
                    raise ValueError(str(exc)) from exc
        raise ValueError("Acción de investigación no disponible o solicitud incompleta.")

    def close(self):
        with self.lock:
            self.closed = True
            if self.active and self.current.state == "running":
                self.current.state = "pausing"
            thread = self.current.thread if self.current else None
        if thread:
            thread.join()
