"""Máquina de estados con cargos previos, elecciones selladas y reanudación por lote."""
from collections import Counter
from hashlib import sha256
from time import perf_counter
import multiprocessing as mp
import shutil
from threading import Thread
from time import monotonic, thread_time
import subprocess
import sys

import psutil

from ..config import canonical, digest
from ..journal import Journal, Limit, SEALED, _open
from ..resources import MIB, hardware
from ..workers import initialize, _watch
from . import analytics, calibration34, codex, data, engine, indicators, plan, research

VERSION = "0.34.0"
REVISION = 3
PROTOCOL = "28543ac79ccf3789c2d2f7ed702424779deab2fe"
CAL_PROTOCOL = "9d1a0c039086475c781dcf567d18d34cbc9e9c8b"
PROTOCOL_SHA = "e5de4064a8c7c80c7ca648e180245e63eec69618e8441e8740136e398c7786e5"
PREFLIGHT = "638ec57f2143fd78cfa5b40e142dd9d0b4f4c596b41ac94629934250540e241c"
RESERVE = 10240
PHASES = {"created", "preflight", "ready", "generating", "backtesting", "analyzing", "requesting",
          "quota_limit", "local_only", "freezing", "outer_validation", "reporting", "paused", *SEALED}


class Incompatible(ValueError):
    """Un diario de otra revisión requiere el programa que lo creó."""


def registered(c):
    if c["source"]=="calibration":
        calibration34.verify()
        name = "protocolo-cal-034.md"
    else:
        name = "protocolo-asd-07.md"
    raw = (data.PUBLIC.parents[2]/"docs"/name).read_bytes().replace(b"\r\n",b"\n")
    if name=="protocolo-asd-07.md" and sha256(raw).hexdigest()!=PROTOCOL_SHA:
        raise ValueError("El registro ASD-07 cambió.")
    return raw.decode("utf8")


def preflight(root, c):
    registered(c)
    hw = hardware(root)
    if (hw["available"] < 1024+c["ram"] or hw["free"] < RESERVE+c["storage"]
            or c["workers"] > hw["physical"] or c["ram"] > hw["ram"]//2):
        raise ValueError("Recursos insuficientes. Reducí RAM, disco o procesos.")
    if c["source"] == "historical":
        path = data.PUBLIC.parents[1]/"discovery-0.34.0/preflight.json"
        if sha256(path.read_bytes()).hexdigest()!=PREFLIGHT:
            raise ValueError("El preflight publicado de ASD-07 cambió.")
        for row in data.inventory():
            if row["step"] in c["steps"]:
                if not row["available"] or not row["rows"]:
                    raise ValueError("Faltan datos locales para "+row["asset"]+" en "+str(row["step"])+" min.")
    return hw


def protocol(c):
    return CAL_PROTOCOL if c["source"] == "calibration" else PROTOCOL


def archived(log):
    return log.meta.get("version") == "0.33.0" and log.meta.get("revision") == 2


def require_app(c):
    if (c["source"]=="historical" or c["stage"]=="evaluation") and not getattr(sys,"frozen",False):
        raise ValueError("El inicio requiere confirmación en el EXE.")


def create(root, options, replay=None):
    c = plan.configure(options)
    require_app(c)
    hw = preflight(root, c)
    return Journal.create(root, dict(replay=replay, version=VERSION, revision=REVISION, protocol=protocol(c), config=c, hardware=hw,
        manifest=data.MANIFEST if c["source"] == "historical" else "", signature=digest(c),
        budget=dict(storage=c["storage"])))


def load(root, sid, verify=False):
    log = Journal.load(root, sid, verify)
    c = log.meta["config"]
    legacy = archived(log)
    if not legacy and (log.meta["version"] != VERSION or log.meta.get("revision") != REVISION):
        raise Incompatible("Diario de otra revisión. Se conserva sin reanudarlo ni convertirlo.")
    if (log.meta["signature"] != digest(c) or not legacy and plan.configure(c) != c
            or log.meta["protocol"] != ("eedd650" if legacy else protocol(c)) or log.quota != c["storage"]*MIB
            or c["source"] == "historical" and log.meta["manifest"] != data.MANIFEST):
        raise ValueError("Configuración o inventario incompatible.")
    if log.events[-1]["kind"] == "completed" and log.events[-1]["fingerprint"] != log.result_hash:
        raise ValueError("La huella de la campaña no coincide.")
    return log


def _worker(pipe, source, saving=False):
    Thread(target=_watch, args=(mp.parent_process(),), daemon=True).start()
    try:
        pipe.send(("ready", initialize(1, saving)))
        sim = None
        while True:
            phase, job = pipe.recv()
            if phase == "calibration":
                def freeze(seal):
                    pipe.send(("seal", seal))
                    if pipe.recv() != "saved":
                        raise ValueError("No se pudo persistir la elección.")
                payload = calibration34.run(*job, freeze=freeze)
            else:
                if sim is None or sim.outer != (phase == "outer"):
                    sim = engine.Simulator(source, phase == "outer")
                payload = sim.run(job), sim.timing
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
    # Un bit por día UTC, activo y lado para medir dependencia interior.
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
        variant=job["variant"], generation=job.get("generation",0),
        training_plan=[{k:v for k,v in f.items() if k not in ("mean","scale")} for f in result.get("training",[])],
        training_reasons=sorted({f["reason"] for k in ("training","fits") for f in result.get(k,[])
                                  if f.get("reason")}),
        **{k:result[k] for k in ("training_ok","edge") if k in result},
        **{k:base[k] for k in ("r","expectancy","profit_factor","concentration","mae","mfe","blocks",
                                "penalty","liquidation","payments","halves","portfolio") if k in base},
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
    rows = [_project(e["row"], roles) for e in log.events if "row" in e]
    _decisions(rows, log.slots.get("selection",{}))
    return rows


def _decisions(rows, selection):
    changes = {n:fields for n, fields in selection.get("decisions", [])}
    for r in rows:
        if r["phase"]=="inner" and r["ordinal"] in changes:
            r.update(changes[r["ordinal"]])


class Study:
    def __init__(self, log, command, notify, provider=codex.request):
        self.log, self.command, self.notify, self.provider = log, command, notify, provider
        self.c = log.meta["config"]
        self.pool = []
        self.phase = "created"
        self.jobs, self.identities, self.rows = {}, {}, []
        self.roles, self.finished = {}, {}
        self.attempts = self.calls = self.proposals = self.tokens = self.estimated = 0
        self.local = self.in_outer = False
        self.counts = dict(done=0, inner=0, discarded=0, controls=0, outer=0, specialists=0, asset_specialists=0)
        self.pending, self.signatures, self.hypotheses = {}, set(), set()
        self.memory = None if archived(log) else research.Memory(self.c)
        self.sensitive, self.telemetry = [], Counter()
        self.batch_done = 0
        self.writer = None
        self.counts.update(batches=0, fits_ok=0, fits_failed=0, predictions=0, simulations=0, accepted=0)
        self.current = {}
        self.usage = dict(seconds=0, cpu=0, memory=0)
        self.events = []
        for e in log.events:
            self._record(e)
        self.base = self.usage.copy()
        if log.events[-1]["kind"] not in {"created", "paused", *SEALED}:
            self.base["seconds"] += 3
            self.base["cpu"] += 3*(self.c["workers"]+1)

    def _count_candidate(self, r):
        if self.memory:
            self.memory.observe(r, self.jobs[r["ordinal"]])
            if r["eligible"]:
                self.sensitive.append(r["ordinal"])
        self.counts["inner"] += r["eligible"]
        self.counts["discarded"] += not r["eligible"]
        asset, side = plan.specialization(r, self.c)
        self.counts["specialists"] += asset or side
        self.counts["asset_specialists"] += asset
        if r["count"]:
            self.signatures.add(r["signature"])

    def _record(self, e):
        k = e["kind"]
        if "usage" in e:
            self.usage = e["usage"] | dict(cpu=max(self.usage["cpu"], e["usage"]["cpu"]))
        if k in PHASES:
            self.phase = k
            self.events = (self.events+[dict(at=e["at"], state=k, message=e.get("message",""))])[-16:]
        if k == "proposed":
            if e.get("agenda"):
                self.batch_done = 0
            if e.get("agenda") and self.memory.index < e["agenda"]["index"]:
                self.memory.restore(e["agenda"])
            self.proposals += e["count"]
            for number, job in e["jobs"]:
                self.jobs[number] = job
                self.pending[number] = None
                self.hypotheses.add(job["rule"]["name"])
                if self.memory:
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
            if e.get("stage") in ("inner","outer"):
                job = self.jobs[e["ordinal"]]
                r = job["rule"]
                self.current = dict(family=r["name"], reason=job["why"], hypothesis=r["hypothesis"],
                                    step=r["step"], model=job["model"], n=e["ordinal"])
        if k == "batch_complete":
            self.counts["batches"] += 1
            self.memory.complete()
            self.sensitive.clear()
        if k == "freezing" and "decisions" in e:
            _decisions(self.rows, e)
            self.counts["inner"] = sum(r["eligible"] and r["candidate"] for r in self.rows)
            self.counts["discarded"] = sum(not r["eligible"] and r["candidate"] for r in self.rows)
        if k == "finished":
            self.counts["done"] += 1
        if k == "finished" and "row" in e:
            r = _project(e["row"], self.roles)
            self.rows.append(r)
            self.counts["simulations"] += 2
            for key in ("fits_ok","fits_failed","predictions","accepted"):
                self.counts[key] += r.get("edge",{}).get(key,0)
            self.telemetry.update(e.get("timing",{}))
            if r["phase"] == "inner":
                self.batch_done += 1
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
        started = perf_counter()
        e = self.log.append(kind, transaction=self.writer, usage=self.usage.copy(), **fields)
        self.telemetry["storage"] += perf_counter()-started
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
        cpu, memory = 0, max(0, self.proc.memory_info().rss-self.initial_rss)/MIB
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
            reason = ("tiempo" if self.usage["seconds"] >= self.c["seconds"] else
                      "CPU" if self.usage["cpu"] >= self.c["cpu"] else
                      "RAM" if memory > self.c["ram"] or psutil.virtual_memory().available < 1024*MIB else "disco")
            raise Limit(f"Se alcanzó el límite de {reason}.")
        if self.log.path.stat().st_size >= self.log.quota*.45:
            raise Limit("Se reserva el resto de disco para los informes.")
        if now-self.saved >= 2:
            self.event("checkpoint")
            self.saved = now

    def start_pool(self):
        ctx = mp.get_context("spawn")
        for _ in range(self.c["workers"]):
            parent, child = ctx.Pipe()
            p = ctx.Process(target=_worker, args=(child, self.c["source"]), daemon=True)
            p.start()
            child.close()
            self.pool.append((p, parent, psutil.Process(p.pid)))
        for p, pipe, proc in self.pool:
            self.event("worker", versions=self.receive(pipe, "ready"))

    def receive(self, pipe, expected="ok"):
        started = perf_counter()
        while not pipe.poll(.15):
            self.tick()
        t = perf_counter()
        self.telemetry["wait"] += t-started
        status, payload = pipe.recv()
        self.telemetry["receive"] += perf_counter()-t
        if status != expected:
            raise ValueError(payload)
        self.tick(True)
        return payload

    def propose(self, jobs, advance=0, key=None, agenda=None):
        if "selection" in self.log.slots:
            raise ValueError("La selección está cerrada.")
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
        self.event("proposed", jobs=new, duplicates=duplicates, count=len(jobs), advance=advance, key=key, agenda=agenda)

    def consult(self):
        c = self.c
        if self.local or not c["calls"] or self.calls >= c["calls"] or "selection" in self.log.slots:
            return
        rows = [{k:v for k,v in row.items() if k not in ("name","why","groups","months")}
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
            self.propose(jobs+[ctrl for job in jobs for ctrl in research.contrasts(c,job)])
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
        if self.attempts+len(numbers) > self.c["trials"]:
            raise Limit("No queda presupuesto de ensayos.")
        # Una sola tarea en vuelo por hijo. La recepción sigue el ordinal aunque otro hijo acabe antes.
        width = len(self.pool)
        if numbers and not width:
            raise RuntimeError("Faltan trabajadores para este lote.")
        if phase=="outer" and numbers:
            self.tick(True)
        sent = 0
        self.in_outer = phase == "outer"
        for at, number in enumerate(numbers):
            while sent < min(at+width,len(numbers)):
                self.tick(True)
                if phase == "inner" and not self.log.meta.get("replay") and self.search_stop():
                    break
                ordinal = numbers[sent]
                pipe = self.pool[sent%width][1]
                self.event("charge", size=1, ordinal=ordinal, stage=phase)
                t = perf_counter()
                pipe.send((phase, self.jobs[ordinal]))
                self.telemetry["send"] += perf_counter()-t
                sent += 1
            if at == sent:
                break
            result, timing = self.receive(self.pool[at%width][1])
            row = compact(number, phase, self.jobs[number], result)
            self.event("finished", row=row, key=phase[0]+str(number), detail=result, timing=timing)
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
        limit = c["trials"]-min(3, c["trials"]//5)
        while "selection" not in self.log.slots:
            self.tick(True)
            reason = self.search_stop()
            if reason:
                break
            if self.attempts >= limit:
                reason = "Presupuesto de ensayos interiores alcanzado."
                break
            if self.pending:
                self.event("backtesting")
                self.batch("inner", list(self.pending)[:limit-self.attempts])
                self.event("analyzing")
                continue
            if self.memory.pending:
                key = f"s{self.memory.index}"
                if self.sensitive and key not in self.log.slots:
                    checks = [j for n in self.sensitive for j in research.sensitivity(self.jobs[n])]
                    if self.proposals+len(checks) > 240000:
                        reason = "Tope de propuestas antes de completar los contrastes."
                        break
                    self.propose(checks, key=key)
                    if self.pending:
                        continue
                self.event("batch_complete", index=self.memory.index)
            if self.memory.stagnant:
                reason = f"Estancamiento en {research.PATIENCE} lotes consecutivos."
                break
            if self.proposals >= 240000:
                reason = "Presupuesto de propuestas alcanzado."
                break
            self.consult()
            self.event("generating", message=f"Lote {self.memory.index+1} · nuevas reglas y contrastes interiores.")
            jobs, agenda = self.memory.batch()
            if not jobs:
                reason = "Agenda de hipótesis distintas agotada."
                break
            self.propose(jobs[:240000-self.proposals], agenda=agenda)
        if "selection" not in self.log.slots:
            qualified = research.qualify(self.rows, self.jobs)
            selected = analytics.freeze(qualified)[:c["trials"]-self.attempts]
            chosen = [self.finished[n] for n in selected]
            decisions = []
            for original, row in zip(self.rows, qualified, strict=True):
                if not original["candidate"] or not original["eligible"]:
                    continue
                n = row["ordinal"]
                fields = {k:row[k] for k in ("edge","reasons","eligible")}
                if row["eligible"] and n not in selected:
                    fields["exclusion"] = analytics.exclusion(row,chosen) or "Presupuesto agotado"
                decisions.append([n,fields])
            self.event("freezing", key="selection", selected=selected, decisions=decisions, message=reason,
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
        stage = self.c["stage"]
        charged = {e["ordinal"] for e in self.log.events if e["kind"]=="charge"}
        for i in range(calibration34.STAGES[stage]):
            if i in charged:
                continue
            if self.attempts+calibration34.COST > self.c["trials"]:
                raise Limit("Presupuesto de comprobación agotado.")
            self.tick(True)
            self.event("backtesting", message=calibration34.case_at(i, stage))
            self.event("charge", size=calibration34.COST, stage="calibration", ordinal=i)
            pipe = self.pool[0][1]
            pipe.send(("calibration", (i,stage)))
            seal = self.receive(pipe,"seal")
            self.event("freezing", key=f"f{i}", seal=seal)
            pipe.send("saved")
            summary, detail = self.receive(pipe)
            if summary["sha"] != digest(detail) or summary["seal"] != seal:
                raise ValueError("Sello de calibración inconsistente.")
            self.event("finished", key=f"r{i}", summary=summary, detail=detail)
        if self.counts["done"] != calibration34.STAGES[stage]:
            raise Limit("Hay paneles interrumpidos. Se conservan los cargos sin repetirlos.")

    def run(self):
        if archived(self.log):
            raise Incompatible("Diario de otra revisión. Disponible solo para consulta.")
        require_app(self.c)
        self.proc = psutil.Process()
        self.initial_rss = self.proc.memory_info().rss
        self.start = self.saved = monotonic()
        self.cpu_start = thread_time()
        self.usage = self.base.copy()
        try:
            self.writer = _open(self.log.path)
            self.event("preflight")
            preflight(self.log.path.parent, self.c)
            self.start_pool()
            self.telemetry["startup"] = monotonic()-self.start
            self.event("ready")
            if self.c["source"] == "calibration":
                self.calibrate()
            else:
                self.search()
            self.tick(True)
            self.event("reporting")
            self.event("completed", fingerprint=self.log.result_hash, telemetry=dict(self.telemetry))
        except Stop as exc:
            self.event(str(exc))
        except Limit as exc:
            self.event("limited", message=str(exc))
        except Exception as exc:
            self.event("failed", message=(str(exc) if isinstance(exc, ValueError) else type(exc).__name__)[:240])
        finally:
            if self.writer is not None:
                self.writer.close()
                self.writer = None
            for process, pipe, proc in self.pool:
                pipe.close()
                if process.is_alive():
                    process.terminate()
                process.join(5)
                if process.is_alive():
                    process.kill()
                    process.join()
            self.pool.clear()
