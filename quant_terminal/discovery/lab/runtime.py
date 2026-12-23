"""Interfaz del laboratorio. Solo se aceptan identificadores y parámetros cerrados."""
from contextlib import ExitStack, closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from threading import RLock, Thread
from uuid import uuid4

import psutil

from ..config import digest
from ..journal import Journal, SEALED, Limit, acquire, ids, location, valid_id, _open, _safe
from ..resources import hardware
from . import codex, data, indicators, plan, report, rules, study, templates


CALIBRATION = "29b1ca6c131db3473a33830e35a169b34e51d04242a86971d5c70b71e2975c90"


PILOT = "7d6827ec8ed04fcac391b406cada369fb2def24277ecad63c9f4f59c966ea128"
PUBLIC = data.PUBLIC.parents[1]/"discovery-0.34.0"


# qa.lab_scale34, dos rondas por perfil en el SSD local y en el HDD secundario.
RATES = {1: 221.424, 2: 342.916, 4: 396.465}
SECONDARY_RATES = {1: 94.489, 2: 114.620, 4: 118.406}


def recommended(hw, measured=None):
    limit = min(16384,hw["ram"]//2,hw["available"]-1024)
    slots = max(1,min(hw["physical"]//2,hw["logical"]//2,(limit-1536)//1024))
    rates = {n:rate for n,rate in (RATES if measured is None else measured).items() if n<=slots}
    workers = min(n for n,rate in rates.items() if rate>=.95*max(rates.values()))
    return plan.configure(dict(source="historical", workers=workers, cpu=28800*(workers+1),
        storage=max(32,min(8192,(hw["free"]-study.RESERVE-256)//128*128)),
        ram=max(512,min(1536+workers*1024,limit//128*128))))


def output_folder(root):
    """El perfil local, nunca el formulario ni una estrategia, fija el destino de ASD-07."""
    try:
        link = _safe(location(root)/"asd-07.json")
        if not link.exists():
            return root
        if link.stat().st_size > 2048:
            raise ValueError()
        config = json.loads(link.read_bytes())
        if (type(config) is not dict or set(config) != {"folder", "profile"}
                or not valid_id(config["profile"]) or type(config["folder"]) is not str):
            raise ValueError()
        target = Path(config["folder"])
        if (not target.is_absolute() or target.anchor.startswith("\\\\") or "2026" in target.parts
                or target.name != "QuantTerminal-ASD-07" or target.is_relative_to(root)):
            raise ValueError()
        if os.name == "nt":
            from ctypes import windll
            if windll.kernel32.GetDriveTypeW(target.anchor) != 3:
                raise ValueError()
        marker = _safe(location(target)/".profile")
        if marker.stat().st_size != 32 or marker.read_bytes() != config["profile"].encode("ascii"):
            raise ValueError()
        return target
    except (OSError, ValueError, RuntimeError) as exc:
        raise ValueError("Revisá el destino privado de ASD-07. Falta la carpeta o cambió su identificación.") from exc


def candles(log, p):
    if (set(p)!={"id","phase","ordinal","trade"} or type(p["trade"]) is not int
            or type(p["ordinal"]) is not int or p["phase"] not in ("inner","outer")
            or study.archived(log)):
        raise ValueError("Elegí una operación registrada de ASD-07.")
    c = log.meta["config"]
    outer = p["phase"]=="outer"
    if (c["source"]=="calibration" or outer and
            p["ordinal"] not in log.slots.get("selection",{}).get("selected",[])):
        raise ValueError("Operación fuera del conjunto evaluado.")
    key = p["phase"][0]+str(p["ordinal"])
    detail = log.detail(key)
    if not 0 <= p["trade"] < len(detail["trades"]):
        raise ValueError("Número de operación inválido.")
    trade = detail["trades"][p["trade"]]
    asset, step = trade["asset"], log.slots[key]["row"]["step"]
    if asset not in c["assets"] or step not in c["steps"]:
        raise ValueError("Contrato ajeno a la sesión.")
    loader = data.historical if c["source"]=="historical" else data.synthetic
    frame, _ = loader(asset,step,outer)
    span = next((s for s in detail["spans"] if s[0]<=trade["signal"]<=trade["exit"]<s[1]), None)
    if not span:
        raise ValueError("Falta el tramo completo.")
    ms = data.MINUTE*step
    start = max(span[0],trade["signal"]-20*ms)
    stop = min(span[1],trade["exit"]+11*ms)
    clocks = frame.index.as_unit("ms").asi8
    view = frame.loc[(clocks>=start)&(clocks<stop), ["open","high","low","close"]]
    if not 0<len(view)<=240 or trade["entry"] not in view.index.as_unit("ms").asi8:
        raise ValueError("No coincide la apertura con el calendario de ejecución.")
    return dict(asset=asset, step=step, candles=[[int(t.timestamp()*1000),*values]
                for t,*values in view.itertuples(name=None)])


def authorize(root, p, config, resume=False):
    if config["source"]=="historical" and p.get("confirm")!="ASD-07":
        raise ValueError("Confirmá personalmente la exploración de futuros ASD-07.")
    reserved = config.get("stage")=="evaluation"
    study.require_app(config)
    if reserved and p.get("confirm")!="CAL-034":
        raise ValueError("Confirmá la evaluación final reservada CAL-034.")
    if (config.get("duration")=="intensive" or config["seconds"]>28800) and p.get("intensive") is not True:
        raise ValueError("Confirmá por separado el presupuesto intensivo.")
    if reserved:
        if (config["trials"],config["seconds"],config["cpu"],config["storage"]) != (361440,86400,86400,4096):
            raise ValueError("La reserva requiere su presupuesto exacto.")
        for sid in ids(root):
            if resume and sid==p["id"]:
                continue
            # Solo la cabecera. La exclusión mutua del perfil se mantiene hasta el cierre.
            with closing(_open(root/(sid+".sqlite3"))) as db:
                row = db.execute("SELECT event FROM events WHERE seq=1").fetchone()
                if not row or json.loads(row[0])["meta"]["config"].get("stage")=="evaluation":
                    raise ValueError("La evaluación final ya está registrada. Conservá su diario y reanudala si corresponde.")


def snapshot(runner, active):
    log = runner.log
    config = runner.c
    last = log.events[-1]
    phase = runner.phase
    if not active and phase not in {"paused", *SEALED}:
        phase = "interrupted"
    usage = runner.usage
    return dict(id=log.id, state=phase, active=active, source=config["source"], budget=config["trials"],
                version=log.meta["version"], study=report.identity(log), archived=study.archived(log),
                duration=config.get("duration","deep"), stage=config.get("stage","development"),
                batchDone=runner.batch_done, stop=log.slots.get("selection",{}).get("message",""), current=runner.current,
                duplicates=runner.proposals-len(runner.jobs), stagnant=runner.memory.dry if runner.memory else 0,
                seconds=config["seconds"], created=log.events[0]["at"], saved=last["at"], usage=usage,
                events=runner.events, trials=runner.attempts, proposed=runner.proposals, variants=len(runner.jobs),
                distinct=len(runner.signatures), **runner.counts, hypotheses=len(runner.hypotheses),
                calls=runner.calls, tokens=runner.tokens, replay=bool(log.meta.get("replay")),
                estimated=runner.estimated, local=runner.local or not config["calls"], cli_limit=config["calls"],
                workers=len(runner.pool) if active else 0, bytes=log.path.stat().st_size,
                selected=len(log.slots.get("selection",{}).get("selected",[])),
                cpu=config["cpu"], storage=config["storage"], pending=len(runner.pending),
                busy=psutil.cpu_percent(), memory=config["ram"], error=last.get("message", ""))


def library(folder):
    rows = []
    for sid in ids(folder):
        log = Journal.load(folder, sid, True)
        for event in log.events:
            if event["kind"] == "version":
                rows.append(dict(id=sid, rule=rules.validate(log.detail(event["key"])),
                                 archived=log.events[-1]["kind"] == "archived", date=event["at"]))
    return sorted(rows, key=lambda r:r["date"], reverse=True)


def save(folder, payload):
    with closing(acquire(folder)):
        if payload.get("id"):
            log = Journal.load(folder, payload["id"], True)
        else:
            log = None
        if "archive" in payload:
            if log is None or type(payload["archive"]) is not bool:
                raise ValueError("Elegí una estrategia guardada.")
            log.append("archived" if payload["archive"] else "restored")
        else:
            r = rules.loads(payload["text"])
            if log is None:
                log = Journal.create(folder, dict(budget=dict(storage=8)))
            v = len(log.slots)+1
            rule = rules.validate(r | dict(version=v, origin="human"))
            log.append("version", key=f"v{v}", detail=rule)
            return dict(id=log.id, rule=rule)
        return True


def _write_rule(folder, rule):
    path = folder/("regla-"+uuid4().hex[:12]+".json")
    with path.open("x", encoding="utf8") as f:
        json.dump(rule, f, indent=2, ensure_ascii=False, allow_nan=False)
    return path.name


def results(log, p):
    snapshot_rows = study.projected_rows(log)
    outer = {row["ordinal"] for row in snapshot_rows if row["phase"] == "outer"}
    mode = p.get("filter", "inner")
    selected = log.slots.get("selection", {}).get("selected", [])
    closed = log.events[-1]["kind"] == "completed"
    status = p.get("status", "")
    states = {
        "": lambda r: True,
        "candidate": lambda r: r["phase"] == "outer" and r["eligible"] and closed,
        "frozen": lambda r: r["phase"] == "inner" and r["ordinal"] in selected,
        "stable": lambda r: r["phase"] == "inner" and r["candidate"] and r["eligible"],
        "rejected": lambda r: r["candidate"] and not r["eligible"],
        "uncertain": lambda r: bool(r["indeterminate"] or r["adverse_indeterminate"]),
        "insufficient": lambda r: "muestra insuficiente" in r["reasons"],
        "control": lambda r: r["is_control"],
    }
    filters = dict(inner=lambda r:r["phase"] == "inner", outer=lambda r:r["phase"] == "outer",
        gross=lambda r:r["gross_rate"] > 0, positive=lambda r:r["rate"] > 0,
        stable=lambda r:r["eligible"], risk=lambda r:"riesgo" in r["reasons"],
        cost=lambda r:any("costos" in x for x in r["reasons"]),
        sample=lambda r:"muestra insuficiente" in r["reasons"],
        skipped=lambda r:r["ordinal"] not in outer, controls=lambda r:r["is_control"],
        all=lambda r:True)
    def match(r):
        if not filters[mode](r) or not states[status](r):
            return False
        for key in ("direction", "style", "step", "model", "origin", "regime"):
            if p.get(key) and str(r[key]) != str(p[key]):
                return False
        return ((not p.get("asset") or p["asset"] in r["assets"]) and
                (not p.get("leverage") or str(r["profile"]["leverage"]) == str(p["leverage"])) and
                (not p.get("indicator") or p["indicator"] in r["indicators"]) and
                p.get("query", "").casefold() in r["name"].casefold() and
                r["rate"] >= float(p.get("min", -1000))/100 and r["drawdown"] <= float(p.get("dd", 1000))/100 and
                r["per_day"] >= float(p.get("frequency", 0)))
    key = p.get("sort", "score")
    if mode not in filters or status not in states or key not in ("score","ordinal","rate","stress","drawdown","count","per_day","gross_rate"):
        raise ValueError("Filtro inválido.")
    rows = sorted(filter(match, snapshot_rows), key=lambda r:r[key], reverse=key not in ("drawdown","ordinal"))
    offset = p.get("offset", 0)
    if type(offset) is not int or offset < 0:
        raise ValueError("Página inválida.")
    return dict(total=len(rows), rows=[r | dict(tested=r["ordinal"] in outer) for r in rows[offset:offset+40]])


class Lab:
    def __init__(self, root):
        self.root = location(root/"lab")
        self.folder = self.root/"strategies"
        self.destination = None
        self.lock = RLock()
        self.intent = ""
        self.current = {}
        self.thread = None
        self.closing = False
        self.cached = None

    @property
    def active(self):
        return bool(self.thread and self.thread.is_alive())

    def close(self):
        with self.lock:
            self.closing = True
            if self.active:
                if self.intent != "cancelled":
                    self.intent = "paused"
                self.thread.join()

    def _output(self):
        folder = output_folder(self.root)
        if self.destination is None:
            self.destination = folder
        if folder != self.destination:
            raise ValueError("Cambió el destino de ASD-07. Verificá la unidad y volvé a abrir la aplicación.")
        return folder

    def _journals(self):
        records = dict.fromkeys(ids(self.root), self.root)
        try:
            target = self._output()
            if target != self.root:
                for sid in ids(target):
                    records[sid] = None if sid in records else target
        except (ValueError, OSError):
            pass  # El historial local permanece consultable si falta el segundo disco.
        return records

    def _directory(self, sid):
        records = self._journals()
        if not valid_id(sid) or sid not in records:
            raise ValueError("Diario inexistente o unidad no disponible.")
        if records[sid] is None:
            raise ValueError("Identificador de diario duplicado entre unidades.")
        return records[sid]

    def _launch(self, p, resume=False, replay=None):
        with self.lock:
            if self.closing:
                raise ValueError("Research Lab se está cerrando.")
            if self.active:
                raise ValueError("Ya hay una investigación en curso.")
            owner = ExitStack()
            try:
                owner.enter_context(closing(acquire(self.root)))
                if resume:
                    directory = self._directory(p["id"])
                else:
                    config = plan.configure(p["config"])
                    directory = self.root if config["source"] == "calibration" else self._output()
                if directory != self.root:
                    owner.enter_context(closing(acquire(directory)))
                if resume:
                    log = study.load(directory, p["id"], True)
                    if directory != self.root and log.meta["config"]["source"] == "calibration":
                        raise ValueError("La calibración requiere su perfil original.")
                    if study.archived(log):
                        raise study.Incompatible("Diario de otra revisión, solo para consulta.")
                    if log.events[-1]["kind"] in SEALED:
                        raise ValueError("Esta campaña está cerrada.")
                    authorize(self.root,p,log.meta["config"],True)
                    if log.meta["config"]["calls"] and p.get("consent") is not True:
                        log.append("local_only", message="Reanudación con protección estricta.")
                else:
                    authorize(self.root,p,config)
                    if config["calls"] and not codex.probe()["ready"]:
                        config.update(mode="local", calls=0, consent=False)
                    log = study.create(directory, config, replay)
                self.intent, self.cached = "", None
                runner = study.Study(log, lambda:self.intent, self._update)
                self._update(runner)
                def work():
                    with closing(owner):
                        try:
                            runner.run()
                            if runner.phase in SEALED:
                                try:
                                    saved = study.load(directory, log.id, True)
                                    self.current["package"] = report.export(saved).name
                                except (ValueError, Limit, OSError, sqlite3.Error) as exc:
                                    self.current["export_error"] = str(exc)[:160]
                        except (OSError, sqlite3.Error):
                            # Sin el volumen ni siquiera se puede registrar el cierre de la sesión.
                            self.current.update(state="interrupted",
                                error="Se perdió el acceso al diario. Revisá la unidad y consultá Historial.")
                        finally:
                            self.current.update(active=False, workers=0)
                self.thread = Thread(target=work, daemon=False, name=report.identity(log))
                self.thread.start()
                return self.current.copy()
            except BaseException:
                owner.close()
                raise

    def _update(self, runner):
        self.current = snapshot(runner, True)

    def _read(self, sid):
        if self.active and self.current.get("id") == sid:
            raise ValueError("Esperá el cierre o la pausa para inspeccionar el diario.")
        directory = self._directory(sid)
        if (not self.cached or self.cached.id != sid or self.cached.path.parent != directory
                or self.cached.events[-1]["kind"] not in SEALED):
            self.cached = study.load(directory, sid, True)
        return self.cached

    def request(self, action, p):
        if action == "options":
            try:
                markets = data.inventory()
            except (ValueError, OSError):
                markets = []
            local = hardware(self.root)
            error = ""
            try:
                folder = self._output()
                hw = hardware(folder) if folder != self.root else local
            except (ValueError, OSError):
                folder, hw = self.root, local
                error = "Destino privado de ASD-07 no disponible. Revisá la unidad y actualizá los recursos."
            rates = RATES if folder.drive == self.root.drive else SECONDARY_RATES
            return dict(defaults=recommended(hw, rates), hardware=hw, localHardware=local, storageError=error,
                        drive=folder.drive, localDrive=self.root.drive, rates=rates, grids=markets,
                        templates=templates.library(), units=indicators.UNITS, periods=indicators.PERIODS,
                        active=self.current.copy() if self.active else None, schema=indicators.SCHEMA)
        if action == "cli":
            return codex.probe()
        if action in ("pending", "save_pending"):
            path = _safe(location(self.root)/"anashei.json")
            if action == "save_pending":
                fields = p["fields"]
                if (type(fields) is not dict or set(fields) != {"market","clock","entry","exit","risk","evidence"}
                        or any(type(v) is not str or len(v) > 1500 for v in fields.values())):
                    raise ValueError("Ficha incompleta o demasiado extensa.")
                with closing(acquire(self.root)):
                    temp = path.with_name(uuid4().hex+".part")
                    with temp.open("x", encoding="utf8") as f:
                        json.dump(fields, f, ensure_ascii=False)
                    temp.replace(path)
            return json.loads(path.read_text("utf8")) if path.is_file() else {}
        if action == "library":
            return library(self.folder)
        if action == "save":
            return save(self.folder, p)
        if action == "validate":
            return rules.loads(p["text"])
        if action == "make":
            return templates.make(p["name"], p["style"], p["step"])
        if action == "rule":
            location(self.root).mkdir(parents=True, exist_ok=True)
            return _write_rule(self.root, rules.loads(p["text"]))
        if action == "idea":
            return codex.compress([], dict(calls=1), 12000, p["text"])
        if action == "interpret":
            return codex.response(p["text"])
        if action == "connection":
            if p.get("consent") is not True:
                raise ValueError("La protección estricta impide la consulta.")
            try:
                value, usage = codex.request(codex.compress([], dict(calls=1), 12000, p["text"]),
                                             p["model"], True, 45)
                return dict(value=value, usage=usage)
            except subprocess.TimeoutExpired as exc:
                raise ValueError("Se agotó el plazo de una consulta.") from exc
        if action == "published":
            version = p.get("version","0.33.0")
            if version not in ("0.33.0","0.34.0"):
                raise ValueError("Versión desconocida.")
            new = version=="0.34.0"
            raw = ((PUBLIC if new else data.PUBLIC.parent)/"calibration.json").read_bytes()
            if sha256(raw).hexdigest() != (PILOT if new else CALIBRATION):
                raise ValueError("Cambió el resultado publicado.")
            return json.loads(raw)
        if action == "start":
            return self._launch(p)
        if action == "resume":
            return self._launch(p, True)
        if action in ("pause", "cancel", "local"):
            if not self.active or p["id"] != self.current["id"]:
                raise ValueError("La investigación ya no está activa.")
            self.intent = dict(pause="paused", cancel="cancelled", local="local")[action]
            return True
        if action == "status":
            if self.current and (not p or p["id"] == self.current["id"]):
                return self.current.copy()
            return snapshot(study.Study(self._read(p["id"]), None, None), False) if p else {}
        if action == "folder":
            if "id" in p:
                directory = self._directory(p["id"])
            else:
                directory = self.root if p.get("source") == "calibration" else self._output()
            location(directory).mkdir(parents=True, exist_ok=True)
            os.startfile(directory)
            return True
        if action == "history":
            history = []
            for sid, directory in self._journals().items():
                if directory is None:
                    history.append(dict(id=sid, state="corrupt", created=""))
                    continue
                if self.active and self.current.get("id") == sid:
                    history.append(self.current.copy())
                    continue
                try:
                    history.append(snapshot(study.Study(study.load(directory, sid), None, None), False))
                except study.Incompatible:
                    history.append(dict(id=sid, state="incompatible", created=""))
                except (ValueError, OSError, KeyError, TypeError):
                    history.append(dict(id=sid, state="corrupt", created=""))
            return sorted(history, key=lambda x:x["created"], reverse=True)
        log = self._read(p["id"])
        if log.events[-1]["kind"] not in SEALED:
            raise ValueError("Informe disponible al cierre.")
        if action == "candles":
            return candles(log,p)
        if action == "packet":
            if study.archived(log) or log.meta["config"]["source"]=="calibration":
                raise ValueError("Solo se comparten interiores de ASD-07.")
            c = log.meta["config"]
            return codex.compress([r for r in study.projected_rows(log) if r["phase"]=="inner"],
                dict(calls=0,trials=0,allowed={k:c[k] for k in ("styles","steps","assets","directions")}), c["context"])
        if action == "export":
            with ExitStack() as owner:
                owner.enter_context(closing(acquire(self.root)))
                if log.path.parent != self.root:
                    owner.enter_context(closing(acquire(log.path.parent)))
                return report.export(study.load(log.path.parent, log.id, True), p["full"]).name
        if action == "report":
            info = report.totals(log)
            md = report.markdown(info)
            if len(info["calibration"])>18:
                info["calibration"]=info["calibration"][:18]
            return dict(summary=info, markdown=md)
        if action == "results":
            return results(log, p)
        if action in ("detail", "replay"):
            n = p["ordinal"]
            if type(n) is not int or p["phase"] not in ("inner", "outer"):
                raise ValueError("Ensayo inválido.")
            key = p["phase"][0]+str(n)
            detail = log.detail(key)
            job = next(j for e in log.events for i,j in e.get("jobs", []) if i == n)
            if action == "replay":
                if study.archived(log):
                    raise study.Incompatible("El historial de 0.33 se conserva en modo lectura.")
                if p["phase"] != "inner":
                    raise ValueError("Solo se reproduce el interior.")
                detail.pop("seconds")
                config = log.meta["config"] | dict(mode="local", calls=0, consent=False, trials=1, workers=1,
                                                 rules=[], specific=False, duration="deep", seconds=min(28800,log.meta["config"]["seconds"]),
                                                 cpu=min(144000,log.meta["config"]["cpu"]))
                return self._launch(dict(config=config, confirm=p.get("confirm")),
                                    replay=dict(expected=digest(detail), job=job))
            rows = study.projected_rows(log)
            row = next(r for r in rows if r["ordinal"] == n and r["phase"] == p["phase"])
            aliases = [x[0] for e in log.events for x in e.get("duplicates", []) if x[1] == row["identity"]]
            related = [r for r in rows if r["phase"] == "inner" and r["ordinal"] != n and
                       (r["parent"] == row["identity"] or r["identity"] == row["parent"] or r["ordinal"] in aliases)]
            pairs = [r for r in report.comparisons(log) if n in (r["parent"],r["child"])] if p["phase"]=="inner" else []
            return dict(job=job, row=row, result=detail, related=related[:80], comparisons=pairs[:80],
                        adjusted=report.adjusted(row, sum(e["size"] for e in log.events if e["kind"]=="charge")))
        raise ValueError("Acción desconocida.")
