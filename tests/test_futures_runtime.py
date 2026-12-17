"""Coordinador de futuros ejercitado mediante los mismos procesos que usa la ventana."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from zipfile import ZipFile

import psutil
import pytest

from quant_terminal.discovery import runtime
from quant_terminal.discovery.config import digest
from quant_terminal.discovery.futures.contract import BUDGET, RECIPE_SHA
from quant_terminal.discovery.journal import Journal

CONFIG = {"source": "perpetual", "seed": 27889, "scenario": "positive"}


def request(service, action, **params):
    data = service.request(action, params, None)
    json.dumps(data, allow_nan=False)
    return data


def finish(service, state="completed"):
    service.current.thread.join(80)
    result = request(service, "status")
    assert result["state"] == state, (result["state"], result.get("error"))
    return result


def test_futures_closed_resource_schema_and_no_launch(tmp_path):
    service = runtime.DiscoveryRuntime(tmp_path)
    options = request(service, "options")["futures"]
    assert options["defaults"]["source"] == "perpetual" and options["recipe"] == RECIPE_SHA
    for b in ({"seconds": 3601}, {"storage": 769}, {"profile": "custom", "threads": 2}):
        with pytest.raises(ValueError):
            request(service, "start", config=CONFIG, budget=b)
    for opt in (dict(code="x"), dict(source="live"), dict(funding=0), dict(trials=3),
                dict(path="2025"), dict(source="asd02", scenario="iid")):
        with pytest.raises(ValueError):
            request(service, "start", config=CONFIG|opt)
    assert not list(tmp_path.glob("*.sqlite3"))


def test_repeat_of_divergent_replay_still_compares_to_publication(tmp_path, monkeypatch):
    # Sin panel ni procesos. Dos resultados ficticios iguales, distintos del publicado.
    monkeypatch.setattr(runtime.sources, "data_root", lambda: tmp_path/"data")
    monkeypatch.setattr(runtime.sources, "available", lambda history: True)
    monkeypatch.setattr(runtime.Campaign, "_loop", lambda self: "completed")
    service = runtime.DiscoveryRuntime(tmp_path/"sessions")
    published = runtime.publication.load()
    try:
        request(service, "start", config={"source": "asd02"})
        first = finish(service)
        assert first["match"] is False and first["result_hash"] != published["result_hash"]
        request(service, "repeat", id=first["id"])
        second = finish(service)
        assert second["parent"] == first["id"] and second["result_hash"] == first["result_hash"]
        assert second["match"] is False
        meta = service.current.log.meta
        assert meta["reference"] == published["result_hash"]
        assert meta["expected"] == {k:published[k] for k in ("hashes","clock_sha","versions")}
    finally:
        service.close()


def test_futures_limits_accumulate_across_launch_and_resume(tmp_path):
    service = runtime.DiscoveryRuntime(tmp_path)
    try:
        job = request(service, "start", config=CONFIG, budget={"profile":"saving"})
        sid = job["id"]
        request(service, "pause", id=sid)
        paused = finish(service, "paused")
        assert not paused["rows"] and not paused["result_hash"] and not paused["reasons"]
        for action, params in (("start", {"config": CONFIG}), ("repeat", {"id":sid})):
            with pytest.raises(ValueError, match="pendiente"):
                request(service, action, **params)
        log = Journal.load(tmp_path, sid)
        log.append("paused", usage=paused["usage"] | {"cpu": BUDGET["per_run_cpu_s"]-.5})
        request(service, "resume", id=sid)
        limited = finish(service, "limited")
        assert "CPU" in limited["error"] and limited["done"] == 0 and not limited["workers"]
        for action in ("export", "resume", "repeat"):
            with pytest.raises(ValueError):
                request(service, action, id=sid)
    finally:
        service.close()


def test_crash_after_choice_then_resume_parallel_and_replay(tmp_path):
    root = tmp_path/"estudios"
    code = """
import json, os, sys, time
from pathlib import Path
from quant_terminal.discovery.runtime import DiscoveryRuntime
r = DiscoveryRuntime(Path(sys.argv[1]))
s = r.request("start", {"config":json.loads(sys.argv[2]),"budget":{"profile":"balanced"}}, None)
while s["done"] < 18:
    assert s["state"] == "running", s.get("error")
    time.sleep(.015)
    s = r.request("status", {}, None)
    assert s["rows"] == [] and s["candidates"] == 0 and not s["result_hash"]
print(json.dumps([s["id"],s["workers"],s["usage"]]), flush=True)
os._exit(7)
"""
    result = subprocess.run([sys.executable, "-c", code, str(root), json.dumps(CONFIG)], capture_output=True,
                            text=True, timeout=60, env=dict(os.environ, PYTHONPATH=str(Path.cwd()/"src")))
    assert result.returncode == 7, result.stderr
    sid, pids, usage = json.loads(result.stdout.splitlines()[-1])
    end = time.monotonic()+8
    while any(psutil.pid_exists(p) for p in pids) and time.monotonic() < end:
        time.sleep(.05)
    assert not any(psutil.pid_exists(p) for p in pids)
    service = runtime.DiscoveryRuntime(root)
    try:
        for how in ("verify", "status"):
            data = request(service, how, id=sid)
            assert data["state"] == "interrupted" and not data["rows"] and "decision" not in data
            assert not data["reasons"]
            assert not any("state" in e for e in data["activity"] if e.get("stage") == "external")
        for action, p in (("detail", dict(key="e0")), ("detail", dict(key="i0-1")), ("export", {}),
                          ("funded",dict(key="e0",settings={})), ("decision",dict(key="e0",index=0))):
            with pytest.raises(ValueError):
                request(service, action, id=sid, **p)
        old = Journal.load(root, sid, verify=True)
        chosen = old.slots["s0"]
        assert chosen["rule_sha"] == digest(chosen["rule"]) and chosen["seq"] < old.slots["e0"]["seq"]
        request(service, "resume", id=sid)
        with pytest.raises(ValueError):
            request(runtime.DiscoveryRuntime(root), "start", config=CONFIG)
        final = finish(service)
        assert final["usage"]["cpu"] > usage["cpu"] and final["trained"] >= 96
        assert len(final["rows"]) == final["done"] == 51 and final["candidates"] in (0,1)
        assert final["decision"]["candidate"] == bool(final["candidates"])
        checked = Journal.load(root, sid, verify=True)
        from quant_terminal.discovery.futures.panel import prepare
        from research.audit_futures_0280 import audit
        tally = audit(checked, prepare(CONFIG, None))
        assert tally["result_hash"] == final["result_hash"] and tally["scenarios"] == 240
        assert all(checked.slots[k] == e for k,e in old.slots.items())
        assert len([e for e in checked.events if e["kind"] == "selected"]) == 3
        account = request(service, "window", id=sid, key="e0")
        assert account["metrics"]["count"] > 0 and "inputs" not in account
        assert len(account["curve"]) == len(account["reference_curve"])
        examples = request(service, "decisions", id=sid, key="e0", kind="trade", offset=0)
        assert 0 < len(examples["items"]) <= 40 and examples["total"] == account["metrics"]["count"]
        pick = dict(id=sid, key="e0", index=examples["items"][0]["index"])
        hidden = request(service, "decision", **pick)
        assert len(hidden["chart"]) == 24 and hidden["chart"][-1][0] == hidden["signal"]
        assert "trade" not in hidden and "outcome" not in hidden and "qty" not in hidden
        assert hidden["short_bp"] == -hidden["forecast_bp"]-16
        revealed = request(service, "decision", **pick, reveal=True)
        assert revealed["trade"]["entry"] == revealed["signal"]+3600
        assert revealed["chart"][-1][0] == revealed["signal"]+5*3600
        assert revealed["trade"]["asset"] == hidden["asset"]
        example = request(service, "decision", id=sid, key="i0-2", period=1, index=0)
        assert len(example["features"]) == 6
        assert request(service, "funded", id=sid, key="e0", settings={}) == account["funded"]
        for args in ({"reveal": 1}, {"key":"panel"}, {"index": -1}, {"period": 2}, {"index": True}):
            with pytest.raises(ValueError):
                request(service, "decision", **(pick | args))
        duplicate = request(service, "repeat", id=sid)
        assert duplicate["id"] != sid and duplicate["duplicate"] == sid
        replayed = finish(service)
        assert replayed["match"] and replayed["result_hash"] == final["result_hash"]
        assert all(checked.slots[k]["sha"] == service.current.log.slots[k]["sha"]
                   for k in checked.slots if k[0] in "ie")
        exported = Path(request(service, "export", id=sid)["path"])
        with ZipFile(exported) as archive:
            assert archive.testzip() is None
            assert len(archive.read("summary.csv").splitlines()) == 52
            assert "signal_utc" in archive.read("decisions.csv").decode("utf-8-sig")
            assert "net_usdt" in archive.read("trades.csv").decode("utf-8-sig")
            assert json.loads(archive.read("procedure.json"))["decision"] == final["decision"]
    finally:
        service.close()


def test_pause_after_commitment_does_not_rescore_or_discard_the_choice(tmp_path, monkeypatch):
    service = runtime.DiscoveryRuntime(tmp_path)
    original = Journal.append

    def stop_after_selection(log, kind, **kwargs):
        event = original(log, kind, **kwargs)
        if kind == "selected":
            service.current.state = "pausing"
        return event

    try:
        with monkeypatch.context() as m:
            m.setattr(Journal, "append", stop_after_selection)
            sid = request(service, "start", config=CONFIG)["id"]
            assert finish(service, "paused")["done"] == 16
        paused = Journal.load(tmp_path, sid)
        first = paused.slots["s0"]
        assert first["rule"] and "e0" not in paused.slots
        request(service, "resume", id=sid)
        finish(service)
        result = Journal.load(tmp_path, sid, verify=True)
        assert result.slots["s0"] == first and result.slots["e0"]["row"]["rule"] == first["rule"]
        assert len([e for e in result.events if e["kind"] == "training"]) == 51
    finally:
        service.close()


def test_expired_pilot_and_low_disk_block_before_spawn(tmp_path):
    from quant_terminal.discovery.futures.contract import limits
    hw = runtime.hardware(tmp_path) | {"free": 8900}
    with pytest.raises(ValueError):
        limits({}, hw, True)
    budget = limits({}, hw | {"free": 10000}, True)
    assert budget["storage"] == 768 and budget["seconds"] == 3600
    log = Journal.create(tmp_path, dict(budget=budget, config={"source":"asd02"}, deadline="2000-01-01T00:00:00Z"))
    task = runtime.Campaign(log, None, runtime.acquire(tmp_path))
    task.thread.start()
    task.thread.join(3)
    assert task.state == "limited" and "plazo" in task.error and not task.pool
