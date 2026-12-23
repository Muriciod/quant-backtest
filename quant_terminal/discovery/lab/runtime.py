"""Interfaz del laboratorio. Solo se aceptan identificadores y parámetros cerrados."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
import os
import subprocess
from threading import RLock, Thread
from uuid import uuid4

import psutil

from ..config import digest
from ..journal import Journal, SEALED, Limit, acquire, ids, location, _safe
from ..resources import hardware
from . import codex, data, indicators, plan, report, rules, study, templates


CALIBRATION = "29b1ca6c131db3473a33830e35a169b34e51d04242a86971d5c70b71e2975c90"


def snapshot(runner, active):
    log = runner.log
    config = runner.c
    last = log.events[-1]
    phase = runner.phase
    if not active and phase not in {"paused", *SEALED}:
        phase = "interrupted"
    usage = runner.usage
    return dict(id=log.id, state=phase, active=active, source=config["source"], budget=config["trials"],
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

    def _launch(self, p, resume=False, replay=None):
        with self.lock:
            if self.closing:
                raise ValueError("Research Lab se está cerrando.")
            if self.active:
                raise ValueError("Ya hay una investigación en curso.")
            owner = acquire(self.root)
            try:
                if resume:
                    log = study.load(self.root, p["id"], True)
                    if log.events[-1]["kind"] in SEALED:
                        raise ValueError("Esta campaña está cerrada.")
                    if log.meta["config"]["calls"] and p.get("consent") is not True:
                        log.append("local_only", message="Reanudación con protección estricta.")
                else:
                    config = plan.configure(p["config"])
                    if config["source"] == "historical" and p.get("confirm") != "ASD-06":
                        raise ValueError("Confirmá personalmente la exploración de futuros.")
                    if config["calls"] and not codex.probe()["ready"]:
                        config.update(mode="local", calls=0, consent=False)
                    log = study.create(self.root, config, replay)
                self.intent, self.cached = "", None
                runner = study.Study(log, lambda:self.intent, self._update)
                self._update(runner)
                def work():
                    with closing(owner):
                        runner.run()
                        try:
                            if runner.phase in SEALED:
                                self.current["package"] = report.export(study.load(self.root, log.id, True)).name
                        except (ValueError, Limit, OSError) as exc:
                            self.current["export_error"] = str(exc)[:160]
                        self.current.update(active=False, workers=0)
                self.thread = Thread(target=work, daemon=False, name="ASD-06")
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
        if not self.cached or self.cached.id != sid or self.cached.events[-1]["kind"] not in SEALED:
            self.cached = study.load(self.root, sid, True)
        return self.cached

    def request(self, action, p):
        if action == "options":
            try:
                markets = data.inventory()
            except (ValueError, OSError):
                markets = []
            return dict(defaults=deepcopy(plan.DEFAULT), hardware=hardware(self.root), grids=markets,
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
            raw = data.PUBLIC.with_name("calibration.json").read_bytes()
            if sha256(raw).hexdigest() != CALIBRATION:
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
            location(self.root).mkdir(parents=True, exist_ok=True)
            os.startfile(self.root)
            return True
        if action == "history":
            history = []
            for sid in ids(self.root):
                if self.active and self.current.get("id") == sid:
                    history.append(self.current.copy())
                    continue
                try:
                    history.append(snapshot(study.Study(study.load(self.root, sid), None, None), False))
                except study.Incompatible:
                    history.append(dict(id=sid, state="incompatible", created=""))
                except (ValueError, OSError, KeyError, TypeError):
                    history.append(dict(id=sid, state="corrupt", created=""))
            return sorted(history, key=lambda x:x["created"], reverse=True)
        log = self._read(p["id"])
        if log.events[-1]["kind"] not in SEALED:
            raise ValueError("Informe disponible al cierre.")
        if action == "export":
            with closing(acquire(self.root)):
                return report.export(study.load(self.root, log.id, True), p["full"]).name
        if action == "report":
            info = report.totals(log)
            return dict(summary=info, markdown=report.markdown(info))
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
                if p["phase"] != "inner":
                    raise ValueError("Solo se reproduce el interior.")
                detail.pop("seconds")
                config = log.meta["config"] | dict(mode="local", calls=0, consent=False, trials=1, workers=1,
                                                 rules=[], specific=False)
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
