"""Proyección de lectura. Ordenar las filas de la ventana no interviene en la selección."""
from collections import Counter

import psutil

from .config import digest
from .evaluation import CANDIDATE, EVALUATED
from .futures.contract import applies
from .futures.search import decision
from .journal import SEALED

INACTIVE = SEALED + ("paused", "interrupted")


def state_of(log, *, exclusive=False):
    end = log.events[-1]["kind"]
    if end in INACTIVE:
        return end
    # Con el bloqueo exclusivo del perfil, ningún coordinador anterior sigue activo.
    if exclusive:
        return "interrupted"
    owner = next((e for e in reversed(log.events) if e["kind"] == "running"), None)
    if owner:
        try:
            process = psutil.Process(owner["pid"])
            if (process.create_time() == owner["birth"] and
                    ("tid" not in owner or any(t.id == owner["tid"] for t in process.threads()))):
                return "running"
        except psutil.Error:
            pass
    return "interrupted"


def usage_of(log):
    return next((e["usage"] for e in reversed(log.events) if "usage" in e),
                dict(cpu=0, seconds=0, peak=0, ram=0))


def snapshot(log, live=None):
    events = log.events.copy()
    state = live.state if live else state_of(log)
    meta = log.meta
    panel = log.slots.get("panel", {})
    total = 3*(len(meta["grid"])+1)
    rows = []
    decisions, pending, activity = {}, {}, []
    trained = abandoned = cash = 0
    for e in events:
        kind = e["kind"]
        if kind == "training":
            pending[e["trial"]] = e
        if kind == "finished":
            pending.pop(e["key"], None)
            row = e["row"] | {"key": e["key"]}
            rows.append(row)
            rule = row["rule"]
            if rule is not None:
                decisions[(row["fold"], rule["number"])] = row.get("joint_state", row["state"])
                trained += 2 if row["stage"] == "internal" else 1
            else:
                cash += 1
        if kind in INACTIVE + ("running",):
            abandoned += len(pending)
            pending.clear()
        if kind not in ("usage", "created"):
            activity.append({k: e[k] for k in
                             ("at", "kind", "fold", "trial", "number", "model", "stage", "error", "state")
                             if k in e})
    if state == "interrupted":
        abandoned += len(pending)
        pending.clear()
    reasons = Counter(decisions.values())
    usage = live.usage.copy() if live else usage_of(log)
    if state in INACTIVE:
        usage = usage | {"ram": 0}
    eta = (0 if state == "completed" else
           round(usage["seconds"]*(total-len(rows))/len(rows)) if rows and state == "running" else None)
    result_hash = digest({r["key"]: log.slots[r["key"]]["sha"] for r in rows})
    match = (meta["reference"] == result_hash
             if state == "completed" and meta.get("reference") else None)
    report = dict(id=log.id, created=events[0]["at"], updated=events[-1]["at"], state=state,
                config=meta["config"], budget=meta["budget"], version=meta["version"],
                protocol=meta["protocol"], parent=meta["parent"], duplicate=meta["duplicate"],
                grid=meta["grid"], hardware=meta["hardware"], signature=meta["signature"],
                error=(live.error if live else events[-1].get("error", "")),
                usage=usage, bytes=log.path.stat().st_size, workers=live.pids.copy() if live else [],
                eta=eta, done=len(rows), total=total, trained=trained, cash=cash, abandoned=abandoned,
                unselected=reasons[EVALUATED], rejected=sum(n for k, n in reasons.items()
                                                          if k.startswith("Descartado")),
                candidates=reasons[CANDIDATE], reasons=dict(reasons), pending=list(pending.values()),
                rows=rows, activity=activity[-20:], hashes=panel.get("hashes", {}),
                versions=panel.get("versions", {}), result_hash=result_hash, match=match)
    if applies(meta["config"]):
        _futures(report, events)
    return report


def _futures(report, events):
    rows = report["rows"]
    inside = [r for r in rows if r["stage"] == "internal"]
    selected = {e["fold"]: e["number"] for e in events if e["kind"] == "selected"}
    invalid = Counter(code for r in inside for code in {why[-1] for why in r["reasons"]})
    beaten = sum(r["eligible"] and r["fold"] in selected and r["rule"]["number"] != selected[r["fold"]]
                 for r in inside)
    if beaten:
        invalid["outscored"] = beaten
    report.update(combinations=len(inside), unique=len({r["rule"]["number"] for r in inside}),
                  rejected=sum(not r["eligible"] for r in inside)+beaten, reasons=dict(invalid),
                  unselected=beaten, candidates=0)
    if report["state"] == "completed":
        verdict = decision([r for r in rows if r["stage"] == "external"])
        report.update(decision=verdict, candidates=int(verdict["candidate"]), selected=selected)
        return
    # Un interior posterior puede solaparse con un exterior anterior.
    report.update(rows=[], result_hash=None, cash=0, match=None, reasons={}, unselected=0)
    for key in ("activity", "pending"):
        report[key] = [{k: e[k] for k in ("at", "kind", "fold", "stage", "trial") if k in e}
                       if e.get("stage") == "external" or e.get("kind") in ("selected", "finished") else e
                       for e in report[key]]
