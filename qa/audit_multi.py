"""ASD-05. Verificación de recuperación y conciliación de ZIP ficticios en perfil temporal."""
from collections import Counter
from decimal import Decimal as D, localcontext
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest.mock import patch
from zipfile import ZipFile

import psutil

from quant_terminal.discovery.journal import Journal
from quant_terminal.discovery.multi import runtime
from .audit_night import rows, same

base = runtime.base
DEMO = dict(config=dict(source="synthetic", scenario="positive", seed=3050100),
            budget=dict(preset="test", accepted=True))


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                             separators=(",", ":")).encode()).hexdigest()


def reconcile(metrics, trades, scenario, rule):
    rates = {"base": (5, 1, 1, 100), "delay": (5, 1, 1, 100),
             "adverse": (8, 2, 4, 150), "free": (0, 0, 0, 0)}
    fee, half, slip, penalty = rates[scenario]
    if rule and rule["step"] < 60 and scenario != "free":
        half, slip = (4, 8) if scenario == "adverse" else (2, 3)
    totals = Counter()
    last = {}
    for t in trades:
        q = D(t["qty"])
        assert q and last.get(t["asset"], 0) <= t["entry"] < t["exit"]
        assert t["signal"] < t["entry"]
        last[t["asset"]] = t["exit"]
        a, b = D(t["entry_ref"]), D(t["exit_ref"])
        friction = D(half+slip)/(10000 if q > 0 else -10000)
        entry, exit_price = a*(1+friction), b*(1-friction)
        same(t["entry_fill"], entry)
        same(t["exit_fill"], exit_price)
        leverage = int(re.search(r"\d+$",rule["profile"])[0])
        same(t["initial_margin"], abs(q)*entry/leverage)
        funding = D(0)
        at = t["entry"]*1000
        for payment in t["payments"]:
            assert at < payment["at_ms"] <= t["exit"]*1000
            at = payment["at_ms"]
            flow = -q*D(payment["rate"])*D(payment["mark"])
            same(payment["cash"], flow)
            funding += flow
        parts = dict(gross=q*(b-a), funding=funding, fees=abs(q)*(entry+exit_price)*fee/10000,
                     spread=abs(q)*(a+b)*half/10000, slippage=abs(q)*(a+b)*slip/10000,
                     liquidation_fee=abs(q)*exit_price*penalty/10000 if t["reason"]=="liquidación" else 0)
        parts["net"] = q*(exit_price-entry)+funding-parts["fees"]-parts["liquidation_fee"]
        for k,v in parts.items():
            same(t[k], v)
        totals.update(parts)
    assert metrics["count"] == len(trades)
    for k in ("gross","fees","spread","slippage","funding","liquidation_fee","net"):
        same(metrics[k+"_usdt"], totals[k])
    same(metrics["capital_end_usdt"], 10000+totals["net"])
    return len(trades)


def fills(archive, detail):
    if "trades" in detail:
        return detail["trades"]
    trades = []
    for k in sorted(detail["chunks"],key=lambda x:int(x.split("-")[-1])):
        block = archive.read(f"detail/{k}.json")
        assert sha256(block).hexdigest() == detail["chunks"][k]
        trades.extend(json.loads(block))
    return trades


def check(log, info, full):
    assert log.meta["config"]["source"] == "synthetic"
    path = Path(info["path"])
    blob = path.read_bytes()
    signature = sha256(blob).hexdigest()
    assert signature[:24] in path.name and len(blob) == info["bytes"]
    counts = Counter()
    with ZipFile(path) as archive, localcontext() as ctx:
        ctx.prec = 48
        pending = set(archive.namelist())
        assert len(pending) == len(archive.namelist())
        pending.remove("SHA256SUMS")
        for entry in archive.read("SHA256SUMS").decode("ascii").splitlines():
            expected, name = entry.split("  ", 1)
            pending.remove(name)
            assert sha256(archive.read(name)).hexdigest() == expected
        assert not pending
        manifest = json.loads(archive.read("manifest.json"))
        report = json.loads(archive.read("report.json"))
        assert manifest["chain"] == log.head and manifest["full"] is full
        assert manifest["result_hash"] == report["result_hash"] == info["result_hash"]
        assert manifest["inputs"] == log.slots["panel"]["identity"]
        sums = {k: e.get("sha") or fingerprint(e["rule"]) for k,e in log.slots.items()
                if e["kind"] in ("finished","proposed","selected")}
        assert fingerprint(sums) == info["result_hash"]
        selected = {f["selected"] for f in report["folds"]}
        trials = {k:e for k,e in log.slots.items() if e.get("rank")}
        for row in rows(archive, "summary.csv"):
            rank = trials.pop(row["key"])["rank"]
            assert rank["number"] == row["rule"]
            assert str(row["key"] in selected) == row["selected"]
            assert str(rank["eligible"]) == row["eligible"]
            counts["trials"] += 1
        assert not trials and counts["trials"] == log.meta["budget"]["trials"]
        if full:
            chain = log.id
            for raw, event in zip(archive.read("events.jsonl").splitlines(), log.events, strict=True):
                public = json.loads(raw)
                assert not {"pid","birth","token","pids"} & public.keys()
                assert public["seq"] == event["seq"] and public.items() <= event.items()
                chain = fingerprint([chain, public])
            assert chain == manifest["export_chain"]
            for raw in archive.read("trials.jsonl").splitlines():
                item = json.loads(raw)
                key = item.pop("key")
                assert fingerprint(item) == sums[key]
                counts["details"] += 1
            assert counts["details"] == counts["trials"]
            for k,e in log.slots.items():
                if not e.get("rank") and "sha" in e and k != "report":
                    raw = archive.read(f"detail/{k}.json")
                    assert sha256(raw).hexdigest() == e["sha"]
                    if k[0] in ("f","a") and e["kind"]=="finished":
                        audit = json.loads(raw)
                        for w, detail in zip(audit["periods"], audit["details"], strict=True):
                            for scenario in ("base","adverse"):
                                counts["audit"] += reconcile(w[scenario], fills(archive,detail[scenario+"_detail"]),
                                                             scenario, audit["rule"])
        else:
            assert {"events.jsonl","trials.jsonl"}.isdisjoint(archive.namelist())
        assert len(report["folds"]) == 3
        for fold in report["folds"]:
            i = fold["fold"]
            assert log.slots[f"s{i}"]["seq"] < log.slots["freeze"]["seq"] < log.slots[f"e{i}"]["seq"]
            assert fold["rule"] == log.slots[f"s{i}"]["rule"]
            if full:
                window = json.loads(archive.read(f"detail/e{i}.json"))["window"]
            for scenario in (("base","adverse","delay","free") if full else ("base",)):
                if full:
                    trades = fills(archive,window[scenario+"_detail"])
                else:
                    trades = json.loads(archive.read(f"trades/e{i}.json"))
                counts[scenario] += reconcile(fold["window"][scenario], trades, scenario, fold["rule"])
    return dict(counts=counts, sha256=signature, bytes=len(blob))


def wait(app, sid, ready):
    deadline = monotonic()+120
    while monotonic() < deadline:
        row = app.request("status", dict(id=sid))
        if ready(row):
            return row
        assert row["state"] in base.ACTIVE, (row["state"], row["error"])
        sleep(.01)
    raise TimeoutError("Sesión de prueba ASD-05 sin respuesta.")


def processes(app, sid, folder):
    log = Journal.load(app.root,sid)
    running = base._last(log,"running")
    process = psutil.Process(running["pid"])
    args = process.cmdline()
    expected = DEMO["config"] | dict(preset="test", design="demo", quota=4)
    if (not log.path.is_relative_to(folder) or log.meta["config"] != expected
            or process.create_time() != running["birth"] or args[-3:] != ["--multi-worker",sid,running["token"]]):
        raise RuntimeError("No se pudo identificar el coordinador ficticio de este perfil.")
    return [process, *process.children(recursive=True)]


def run(folder):
    app = runtime.Multi(base.default_profile())
    if not __debug__ or not app.root.is_relative_to(folder) or app.root.exists():
        raise RuntimeError("Se requiere un perfil temporal nuevo y comprobaciones activas.")

    def pending(r):
        return r["stats"]["internal_dispatches"] > r["done"]

    sid = app.request("start", DEMO)["id"]
    context = dict(id=sid)
    try:
        wait(app, sid, pending)
        owner, *workers = processes(app, sid, folder)
        assert workers
        owner.kill()
        owner.wait(10)
        assert not psutil.wait_procs(workers, 10)[1]
        lost = wait(app, sid, lambda r:r["state"]=="interrupted")
        assert pending(lost) and not lost["result_hash"]
        app.request("resume", context)
        wait(app, sid, lambda r:r["done"]>lost["done"])
        pool = processes(app, sid, folder)
        app.request("pause", context)
        paused = wait(app, sid, lambda r:r["state"]=="paused")
        assert not psutil.wait_procs(pool, 10)[1]
        assert paused["usage"]["seconds"] >= lost["usage"]["seconds"]+30
        assert paused["usage"]["cpu"] >= lost["usage"]["cpu"]+60
        app = runtime.Multi(base.default_profile())
        app.request("resume", context)
        done = wait(app, sid, lambda r:r["state"]=="completed")
        assert done["usage"]["cpu"] >= paused["usage"]["cpu"]
        assert done["done"] == 60 and done["stats"]["internal_dispatches"] > done["done"]
        log = Journal.load(app.root, sid, verify=True)
        report = app.request("report", context)
        for fold in report["folds"]:
            if fold["window"]["base"]["count"]:
                example = app.request("trade", dict(id=sid, fold=fold["fold"], index=0))
                assert example["trade"] == log.detail("e"+str(fold["fold"]))["window"]["base_detail"]["trades"][0]
                assert any(b["at"]+60*fold["rule"]["step"] == example["trade"]["signal"] for b in example["bars"])
                break
        result = dict(fingerprint=done["result_hash"], done=done["done"],
                      attempts=done["stats"]["internal_dispatches"], usage=done["usage"])
        for full in (False,True):
            info = app.request("export", dict(id=sid, full=full))
            assert app.request("export", dict(id=sid,full=full)) == info
            result["full" if full else "report"] = check(log, info, full)
        replica = app.request("repeat", dict(id=sid,accepted=True))["id"]
        other = wait(app, replica, lambda r:r["state"]=="completed")
        assert replica != sid and other["match"] and other["result_hash"] == done["result_hash"]
        assert other["stats"]["internal_dispatches"] == 60
        stopped = app.request("start", DEMO)["id"]
        wait(app, stopped, pending)
        pool = processes(app, stopped, folder)
        app.request("cancel",dict(id=stopped))
        cancelled = wait(app, stopped, lambda r:r["state"]=="cancelled")
        assert not cancelled["result_hash"] and not psutil.wait_procs(pool,10)[1]
        return result
    finally:
        for r in app.history():
            if r["state"] in base.ACTIVE:
                app.request("cancel", dict(id=r["id"]))
                wait(app, r["id"], lambda row:row["state"] not in base.ACTIVE)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="ASD05 QA ") as temp, patch.dict("os.environ", LOCALAPPDATA=temp):
        print(json.dumps(run(Path(temp)), allow_nan=False))
