"""Máquina de estados con cargos previos, elecciones selladas y reanudación por lote."""
from itertools import islice
import multiprocessing as mp
import shutil
from threading import Thread
from time import monotonic, thread_time
import subprocess

import psutil

from ..config import canonical, digest
from ..journal import Journal, Limit, SEALED
from ..resources import MIB, hardware
from ..workers import initialize, _watch
from . import analytics, calibration, codex, data, engine, plan, indicators

VERSION = "0.33.0"
REVISION = 2
RESERVE = 10240
PHASES = {"created", "preflight", "ready", "generating", "backtesting", "analyzing", "requesting",
          "quota_limit", "local_only", "freezing", "outer_validation", "reporting", "paused", *SEALED}


class Incompatible(ValueError):
    """Un diario de otra revisión requiere el programa que lo creó."""


def preflight(root, c):
    hw = hardware(root)
    if (hw["available"] < 1024+c["ram"] or hw["free"] < RESERVE+c["storage"]
            or c["workers"] > hw["physical"] or c["ram"] > hw["ram"]//2):
        raise ValueError("Recursos insuficientes. Reducí RAM, disco o procesos.")
    if c["source"] == "historical":
        for row in data.inventory():
            if row["asset"] in c["assets"] and row["step"] in c["steps"]:
                if not row["available"] or not row["rows"]:
                    raise ValueError("Faltan datos locales para "+row["asset"]+" en "+str(row["step"])+" min.")
    return hw


def create(root, options, replay=None):
    c = plan.configure(options)
    hw = preflight(root, c)
    return Journal.create(root, dict(replay=replay, version=VERSION, revision=REVISION, protocol="eedd650", config=c, hardware=hw,
        manifest=data.MANIFEST if c["source"] == "historical" else "", signature=digest(c),
        budget=dict(storage=c["storage"])))


def load(root, sid, verify=False):
    log = Journal.load(root, sid, verify)
    c = log.meta["config"]
    if log.meta["version"] != VERSION or log.meta.get("revision") != REVISION:
        raise Incompatible("Diario de otra revisión. Se conserva sin reanudarlo ni convertirlo.")
    if (log.meta["signature"] != digest(c) or plan.configure(c) != c
            or log.meta["protocol"] != "eedd650" or log.quota != c["storage"]*MIB
            or c["source"] == "historical" and log.meta["manifest"] != data.MANIFEST):
        raise ValueError("Configuración o inventario incompatible.")
    if log.events[-1]["kind"] == "completed" and log.events[-1]["fingerprint"] != log.result_hash:
        raise ValueError("La huella de la campaña no coincide.")
    return log


def _worker(pipe, source, saving):
    Thread(target=_watch, args=(mp.parent_process(),), daemon=True).start()
    try:
        pipe.send(("ready", initialize(1, saving)))
        sim = None
        while True:
            phase, job = pipe.recv()
            if phase == "calibration":
                payload = calibration.run(job)
            else:
                if sim is None or sim.outer != (phase == "outer"):
                    sim = engine.Simulator(source, phase == "outer")
                payload = sim.run(job)
            pipe.send(("ok", payload))
    except (BrokenPipeError, EOFError):
        return
    except Exception as exc:
        pipe.send(("error", f"{type(exc).__name__} · {str(exc)[:180]}"))
    finally:
        pipe.close()


class Stop(Exception):
    pass


def references(node):
    if isinstance(node, dict):
        for v in node.values():
            yield from references(v)
    elif isinstance(node, list):
        for v in node:
            yield from references(v)
    elif isinstance(node, str) and node.partition("@")[0].partition(":")[0] in indicators.UNITS:
        yield node.partition("@")[0].partition(":")[0]


def active_days(trades, start):
    # Un bit por día UTC, activo y lado. Solo se usa para contrastes posteriores.
    mask = 0
    for t in trades:
        day = (t["entry"]-start)//data.DAY
        bit = 2*(day*len(data.ASSETS)+data.ASSETS.index(t["asset"]))+(t["side"] == "short")
        mask |= 1 << bit
    return format(mask, "x")


def compact(ordinal, phase, job, result):
    base, adverse, r = result["base"], result["adverse"], job["rule"]
    return dict(ordinal=ordinal, phase=phase, family=r["id"] if r["origin"] == "local" else "personal",
        name=r["name"], origin=r["origin"], assets=r["assets"], direction=r["direction"], step=r["step"],
        style=r["style"], model=job["model"], regime=job["regime"], profile=job["profile"],
        parent=job["parent"], why=job["why"], control=job["control"], identity=plan.key(job),
        economic_sha=digest({k:v for k,v in result.items() if k != "seconds"}),
        size_sha=digest([[t["asset"], t["entry"], t["qty"]] for t in result["trades"]]),
        active_days=active_days(result["trades"], result["window"][0]),
        adverse_indeterminate=adverse["indeterminate"],
        indicators=sorted(set(references([r["long"], r["short"]]))),
        stress=adverse["rate"], **{k: result[k] for k in ("reasons","score","eligible","seconds","signals","signature")},
        **{k: base[k] for k in ("rate","gross_rate","drawdown","count","interval","p","per_day","exposure",
                                "effective_exposure","max_exposure","binding_caps","indeterminate",
                                "win_rate","without_best","fees","funding","slippage","spread","months","groups")})


def _aliases(event):
    for ordinal, _, label in event.get("duplicates", []):
        yield ordinal, "is_control" if label else "candidate"


def _project(row, roles):
    if row["phase"] == "outer":
        return row | dict(candidate=True, is_control=False, control="")
    return row | dict(candidate=not row["control"], is_control=bool(row["control"])) | roles.get(row["ordinal"], {})


def projected_rows(log):
    """Un resultado por cargo, con todos sus roles, sin modificar las filas del diario."""
    roles = {}
    for event in log.events:
        for ordinal, role in _aliases(event):
            roles.setdefault(ordinal, {})[role] = True
    return [_project(e["row"], roles) for e in log.events if "row" in e]


class Study:
    def __init__(self, log, command, notify, provider=codex.request):
        self.log, self.command, self.notify, self.provider = log, command, notify, provider
        self.c = log.meta["config"]
        self.pool = []
        self.phase = "created"
        self.jobs, self.identities, self.rows = {}, {}, []
        self.roles, self.finished = {}, {}
        self.offset = self.attempts = self.calls = self.proposals = self.tokens = self.estimated = 0
        self.local = self.in_outer = False
        self.counts = dict(done=0, inner=0, discarded=0, controls=0, outer=0, specialists=0, asset_specialists=0)
        self.pending, self.signatures, self.hypotheses = {}, set(), set()
        self.parent = None
        self.usage = dict(seconds=0, cpu=0, memory=0)
        self.events = []
        for e in log.events:
            self._record(e)
        self.base = self.usage.copy()
        if log.events[-1]["kind"] not in {"created", "paused", *SEALED}:
            self.base["seconds"] += 3
            self.base["cpu"] += 3*(self.c["workers"]+1)

    def _count_candidate(self, r):
        self.counts["inner"] += r["eligible"]
        self.counts["discarded"] += not r["eligible"]
        asset, side = plan.specialization(r, self.c)
        self.counts["specialists"] += asset or side
        self.counts["asset_specialists"] += asset
        if r["count"]:
            self.signatures.add(r["signature"])
            if self.parent is None or (r["score"], -r["ordinal"]) > (self.parent["score"], -self.parent["ordinal"]):
                self.parent = r

    def _record(self, e):
        k = e["kind"]
        if "usage" in e:
            self.usage = e["usage"] | dict(cpu=max(self.usage["cpu"], e["usage"]["cpu"]))
        if k in PHASES:
            self.phase = k
            self.events = (self.events+[dict(at=e["at"], state=k, message=e.get("message",""))])[-16:]
        if k == "proposed":
            self.offset += e["advance"]
            self.proposals += e["count"]
            for number, job in e["jobs"]:
                self.jobs[number] = job
                self.pending[number] = None
                self.hypotheses.add(job["rule"]["name"])
                self.identities[plan.key(job)] = number
            for ordinal, role in _aliases(e):
                self.roles.setdefault(ordinal, {})[role] = True
                row = self.finished.get(ordinal)
                if row and not row[role]:
                    row[role] = True
                    if role == "candidate":
                        self._count_candidate(row)
                    else:
                        self.counts["controls"] += 1
        if k == "charge":
            self.attempts += e["size"]
        if k == "finished":
            self.counts["done"] += 1
        if k == "finished" and "row" in e:
            r = _project(e["row"], self.roles)
            self.rows.append(r)
            if r["phase"] == "inner":
                self.pending.pop(r["ordinal"], None)
                self.finished[r["ordinal"]] = r
                self.counts["controls"] += r["is_control"]
                if r["candidate"]:
                    self._count_candidate(r)
            else:
                self.counts["outer"] += 1
        if k == "consult":
            self.calls += 1
            self.estimated += e["estimate"]
        if k == "answer":
            self.tokens += sum(e["tokens"].get(n, 0) for n in ("input_tokens", "output_tokens"))
        if k in ("local_only", "quota_limit"):
            self.local = True

    def event(self, kind, **fields):
        e = self.log.append(kind, usage=self.usage.copy(), **fields)
        self._record(e)
        if kind not in ("charge", "proposed", "answer"):
            self.notify(self)
        return e

    def tick(self, force=False):
        now = monotonic()
        intent = self.command()
        stopping = intent == "cancelled" or intent == "paused" and not self.in_outer
        if intent == "local" and not self.local:
            self.event("local_only", message="IA suspendida por el titular.")
        if now-self.saved < .3 and not force and not stopping:
            return
        cpu, memory = 0, 0
        for process, pipe, proc in self.pool:
            if not process.is_alive():
                raise RuntimeError("El trabajador terminó sin resultado.")
            clocks = proc.cpu_times()
            cpu += clocks.user+clocks.system
            memory += proc.memory_info().rss/MIB
        self.usage = dict(seconds=self.base["seconds"]+(now-self.start),
                          cpu=max(self.usage["cpu"], self.base["cpu"]+cpu+(thread_time()-self.cpu_start)), memory=memory)
        if stopping:
            raise Stop(intent)
        if (self.usage["seconds"] >= self.c["seconds"] or self.usage["cpu"] >= self.c["cpu"]
                or memory > self.c["ram"] or psutil.virtual_memory().available < 1024*MIB
                or shutil.disk_usage(self.log.path.parent).free < (RESERVE+32)*MIB):
            raise Limit("Se alcanzó un límite de tiempo, CPU, RAM o disco.")
        if self.log.path.stat().st_size >= self.log.quota*.45:
            raise Limit("Se reserva el resto de disco para los informes.")
        if now-self.saved >= 2:
            self.event("checkpoint")
            self.saved = now

    def start_pool(self):
        ctx = mp.get_context("spawn")
        for _ in range(self.c["workers"]):
            parent, child = ctx.Pipe()
            p = ctx.Process(target=_worker, args=(child, self.c["source"], self.c["workers"] > 1), daemon=True)
            p.start()
            child.close()
            self.pool.append((p, parent, psutil.Process(p.pid)))
        for p, pipe, proc in self.pool:
            self.event("worker", versions=self.receive(pipe, "ready"))

    def receive(self, pipe, expected="ok"):
        while not pipe.poll(.15):
            self.tick()
        status, payload = pipe.recv()
        if status != expected:
            raise ValueError(payload)
        self.tick(True)
        return payload

    def propose(self, jobs, advance=0, key=None):
        new, duplicates = [], []
        known = {}
        for job in jobs:
            plan.allowed(job["rule"], self.c)
            name = plan.key(job)
            prior = self.identities.get(name, known.get(name))
            if prior is not None:
                duplicates.append([prior, job["parent"], job["control"]])
            else:
                ordinal = len(self.jobs)+len(new)+1
                known[name] = ordinal
                new.append([ordinal, job])
        if self.proposals+len(jobs) > 240000:
            raise Limit("Tope de propuestas.")
        self.event("proposed", jobs=new, duplicates=duplicates, count=len(jobs), advance=advance, key=key)

    def consult(self):
        c = self.c
        if self.local or not c["calls"] or self.calls >= c["calls"] or "selection" in self.log.slots:
            return
        rows = [{k:v for k,v in row.items() if k not in ("name","why","groups","months","indicators")}
                for row in self.rows if row["phase"] == "inner"]
        if self.calls and len(rows) < 64*self.calls:
            return
        try:
            text = codex.compress(rows, dict(calls=c["calls"]-self.calls, trials=c["trials"]-self.attempts,
                allowed={k:c[k] for k in ("styles","steps","assets","directions")}), c["context"])
        except ValueError:
            self.event("local_only", message="El contexto autorizado resulta insuficiente.")
            return
        tag = "a"+digest(text)[:20]
        if tag in self.log.slots:
            return
        self.event("requesting", message="Solicitud de hipótesis" if not rows else "Revisión de interiores")
        self.event("consult", key=tag, estimate=(len(text.encode())+3)//4, size=len(text.encode()),
                   before=len(canonical(rows).encode()), fingerprint=digest(text))
        try:
            value, tokens = self.provider(text, c["model"], c["consent"], min(90, max(1, int(c["seconds"]-self.usage["seconds"]))))
            for r in value["strategies"]:
                plan.allowed(r, c)
            self.event("answer", key="b"+tag[1:], detail=value, tokens=tokens)
            jobs = [plan.basic(c, r, "Hipótesis asistida") for r in value["strategies"]]
            self.propose(jobs+[ctrl for job in jobs for ctrl in plan.controls(job)])
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            self.event("quota_limit" if "Cuota" in str(exc) else "local_only",
                       message="Cuota agotada." if "Cuota" in str(exc) else "Sin respuesta segura. Continúa local.")

    def search_stop(self):
        if self.usage["seconds"] >= self.c["seconds"]*.94:
            return "Se reserva tiempo para la selección y el cierre."
        if self.usage["cpu"] >= self.c["cpu"]*.94:
            return "Se reserva CPU para la selección y el cierre."
        if self.log.path.stat().st_size >= self.log.quota*.40:
            return "Se reserva disco para los exteriores y ambos ZIP."
        return ""

    def batch(self, phase, numbers):
        for at in range(0, len(numbers), len(self.pool)):
            group = numbers[at:at+len(self.pool)]
            if self.attempts+len(group) > self.c["trials"]:
                raise Limit("No queda presupuesto de ensayos.")
            self.tick(True)
            if phase == "inner" and not self.log.meta.get("replay") and self.search_stop():
                return
            self.in_outer = phase == "outer"
            for number, (_, pipe, _) in zip(group, self.pool):
                self.tick(True)
                self.event("charge", size=1, ordinal=number, stage=phase)
                pipe.send((phase, self.jobs[number]))
            for number, (_, pipe, _) in zip(group, self.pool):
                result = self.receive(pipe)
                row = compact(number, phase, self.jobs[number], result)
                self.event("finished", row=row, key=phase[0]+str(number), detail=result)
            self.in_outer = False

    def search(self):
        c = self.c
        replay = self.log.meta.get("replay")
        if replay:
            if not self.jobs:
                self.propose([replay["job"]])
            if "i1" not in self.log.slots:
                self.event("backtesting", message="Reproducción interior sin selección.")
                self.batch("inner", [1])
            check = self.log.detail("i1")
            check.pop("seconds")
            if digest(check) != replay["expected"]:
                raise ValueError("La reproducción interior difiere del registro.")
            return
        stream = islice(plan.agenda(c), self.offset, None)
        reserve = min(3, max(0, c["trials"]//5))
        limit = c["trials"]-reserve
        while "selection" not in self.log.slots:
            self.tick(True)
            if self.attempts >= limit or self.proposals >= 239960 or self.search_stop():
                break
            pending = list(self.pending)
            if not pending:
                self.consult()
                n = len(self.rows)
                if not c["specific"] and n >= 32 and "e"+str(n//32) not in self.log.slots:
                    parent = self.parent
                    variants = list(plan.evolve(self.jobs[parent["ordinal"]])) if parent else []
                    self.propose(variants+[ctrl for v in variants for ctrl in plan.controls(v)], key="e"+str(n//32))
                if self.phase != "generating":
                    self.event("generating")
                jobs = list(islice(stream, min(16, limit-self.attempts)))
                if jobs:
                    self.propose(jobs, advance=len(jobs))
                pending = list(self.pending)
                if not pending:
                    if not jobs:
                        break
                    continue
            self.event("backtesting")
            self.batch("inner", pending[:limit-self.attempts])
            self.event("analyzing")
        if "selection" not in self.log.slots:
            selected = analytics.freeze(self.rows)[:c["trials"]-self.attempts]
            self.event("freezing", key="selection", selected=selected, message=self.search_stop() or "Agenda o presupuesto de búsqueda agotado.",
                       seal=digest([c, [self.jobs[n] for n in selected]]))
        selection = self.log.slots["selection"]
        numbers = selection["selected"]
        if selection["seal"] != digest([c, [self.jobs[n] for n in numbers]]):
            raise ValueError("Selección alterada.")
        if numbers:
            if any(e.get("stage") == "outer" and "o"+str(e["ordinal"]) not in self.log.slots
                   for e in self.log.events if e["kind"] == "charge"):
                raise Limit("Exterior interrumpido. Se conserva como incompleto sin repetirlo.")
            self.event("outer_validation")
            self.batch("outer", [n for n in numbers if "o"+str(n) not in self.log.slots])

    def calibrate(self):
        for i, name in enumerate(calibration.CASES):
            if "r"+str(i) in self.log.slots:
                continue
            if self.attempts+135 > self.c["trials"]:
                raise Limit("Presupuesto de comprobación agotado.")
            self.event("backtesting", message=name)
            self.event("charge", size=135, stage="calibration", ordinal=i)
            pipe = self.pool[0][1]
            pipe.send(("calibration", i))
            summary, detail = self.receive(pipe)
            self.event("finished", key="r"+str(i), summary=summary, detail=detail)

    def run(self):
        self.start = self.saved = monotonic()
        self.cpu_start = thread_time()
        self.usage = self.base.copy()
        try:
            self.event("preflight")
            preflight(self.log.path.parent, self.c)
            self.start_pool()
            self.event("ready")
            if self.c["source"] == "calibration":
                self.calibrate()
            else:
                self.search()
            self.tick(True)
            self.event("reporting")
            self.event("completed", fingerprint=self.log.result_hash)
        except Stop as exc:
            self.event(str(exc))
        except Limit as exc:
            self.event("limited", message=str(exc))
        except Exception as exc:
            self.event("failed", message=(str(exc) if isinstance(exc, ValueError) else type(exc).__name__)[:240])
        finally:
            for process, pipe, proc in self.pool:
                pipe.close()
                if process.is_alive():
                    process.terminate()
                process.join(5)
                if process.is_alive():
                    process.kill()
                    process.join()
            self.pool.clear()
