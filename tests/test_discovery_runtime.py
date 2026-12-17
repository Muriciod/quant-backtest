"""El mismo puente y procesos spawn que se incluyen en la distribución."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time
from zipfile import ZipFile

import psutil
import pytest

from quant_terminal.discovery import runtime
from quant_terminal.discovery.journal import Journal, location
from quant_terminal.discovery.resources import budget, hardware
from quant_terminal.service import Terminal


@pytest.fixture
def app(tmp_path):
    terminal = Terminal(tmp_path, tmp_path/"perfil"/"preferences.json")
    yield terminal
    terminal.close()


def call(app, action, **payload):
    result = app.call("discovery_"+action, payload)
    assert result["ok"], result
    assert json.dumps(result, allow_nan=False)
    return result["data"]


def wait(app, check, timeout=30):
    end = time.monotonic()+timeout
    while time.monotonic() < end:
        status = call(app, "status")
        if check(status):
            return status
        if status["state"] in ("cancelled", "completed", "failed", "limited"):
            pytest.fail(f"{status['state']}, {status.get('error')}")
        time.sleep(.025)
    pytest.fail("Tiempo agotado, "+str(status.get("activity")))


def test_options_and_history_are_lazy(app):
    data = call(app, "options")
    assert data["hardware"]["logical"] == psutil.cpu_count()
    assert data["hardware"]["available"] > 0
    assert set(data["profiles"]) == {"saving", "balanced", "intensive", "custom"}
    assert not data["local"] and not call(app, "history")["items"]
    assert call(app, "status")["state"] == "idle"
    assert not app.discovery.root.exists()
    assert not app.agent.active and call(app, "options")["defaults"]["source"] == "synthetic"


@pytest.mark.parametrize("action,payload", [
    ("start", {"config": {"path": "2025.csv"}}), ("start", {"config": {"source": "oi"}}),
    ("start", {"config": {"source": "asd", "seed": 0}}), ("start", {"config": {"source": "live"}}),
    ("start", {"config": {}, "budget": {"seconds": 1}}), ("start", {"config": {}, "code": "exec()"}),
    ("start", {"config": {}, "budget": {"workers": 64}}), ("export", {"id": "../2025"}),
    ("resume", {"id": "x"*32}), ("detail", {"id": "a"*32, "key": "../"}),
    ("paper", {}), ("order", {}), ("deploy", {}), ("confirm", {}), ("status", {"seed": 1}),
    ("start", {}), ("start", {"config": [], "budget": None}),
    ("start", {"config": {}, "budget": {"profile": []}}), ("history", {"offset": -1}),
])
def test_closed_contract_does_not_write_or_connect(app, action, payload):
    assert not app.call("discovery_"+action, payload)["ok"]
    assert not app.discovery.root.exists() and not app.agent.active


@pytest.mark.parametrize("folder", ["OneDrive - Empresa", ".git", "market-data", "datasets", "2025"])
def test_no_results_under_protected_directories(tmp_path, folder):
    with pytest.raises(ValueError):
        location(tmp_path/folder/"discovery")
    (tmp_path/".git").mkdir()
    with pytest.raises(ValueError):
        location(tmp_path/"output")


def test_hardware_budget_is_conservative_and_checks_scarcity(tmp_path):
    hw = hardware(tmp_path) | dict(logical=16, physical=8, available=12000, free=2000)
    assert [budget({"profile": p}, hw)["workers"] for p in
            ("saving", "balanced", "intensive")] == [1, 2, 4]
    custom = dict(profile="custom", workers=2, threads=3, seconds=120, ram=2048, storage=128)
    assert budget(custom, hw) == custom
    for patch in (dict(threads=8), dict(workers=0), dict(threads=True), dict(seconds=0),
                  dict(seconds=7201), dict(ram=800), dict(ram=20000), dict(storage=1025),
                  dict(cpu=99), dict(profile="saving")):
        with pytest.raises(ValueError):
            budget(custom | patch, hw)
    for reduced in (dict(free=500), dict(available=600)):
        with pytest.raises(ValueError):
            budget({}, hw | reduced)
    assert budget({}, hw | dict(logical=2, physical=1))["workers"] == 1


def test_sqlite_detects_tampering_and_does_not_overwrite(tmp_path):
    store = Journal.create(tmp_path, {"budget": {"storage": 16}})
    old = Journal.load(tmp_path, store.id)
    store.append("prepared", key="panel", detail={"clock": [[10, 20, 30]]})
    assert Journal.load(tmp_path, store.id, verify=True).detail("panel")["clock"][0][1] == 20
    with pytest.raises(ValueError):
        old.append("training")
    with pytest.raises(ValueError):
        store.append("finished", key="panel")
    with closing(sqlite3.connect(store.path)) as db, db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM events")
        db.execute("DROP TRIGGER no_update")
        db.execute("UPDATE events SET payload=x'00' WHERE seq=2")
    with pytest.raises(ValueError, match="integridad"):
        Journal.load(tmp_path, store.id, verify=True)


def test_local_pause_close_resume_replay_and_verified_export(app):
    start = call(app, "start", config={"trials": 4, "seed": 147}, budget={"profile": "saving"})
    sid = start["id"]
    assert start["state"] == "running" and start["total"] == 15 and not app.agent.active
    assert not app.call("discovery_start", {"config": {}})["ok"]
    wait(app, lambda s: s["done"] >= 1)
    call(app, "pause", id=sid)
    paused = wait(app, lambda s: s["state"] == "paused")
    assert 0 < paused["done"] < paused["total"]
    assert paused["usage"]["cpu"] > 0 and paused["usage"]["peak"] > 0 and not paused["workers"]
    assert call(app, "status")["usage"] == paused["usage"]
    app.close()
    new = Terminal(app.resources, app.config)
    try:
        assert call(new, "history")["items"][0]["state"] == "paused"
        assert call(new, "status")["state"] == "idle"
        call(new, "resume", id=sid)
        complete = wait(new, lambda s: s["state"] == "completed")
        assert complete["done"] == 15 and complete["usage"]["cpu"] > paused["usage"]["cpu"]
        assert len(complete["rows"]) == len(set(r["key"] for r in complete["rows"])) == 15
        assert len(complete["hashes"]) == 2 and complete["trained"] >= 24
        assert complete["candidates"] + complete["rejected"] + complete["unselected"] == 12
        assert complete["eta"] == 0 and complete["result_hash"]
        assert all(r in complete["rows"] for r in paused["rows"])
        assert not new.call("discovery_resume", {"id": sid})["ok"]
        row = complete["rows"][0]
        assert len(call(new, "detail", id=sid, key=row["key"])["windows"]) == 2
        assert call(new, "verify", id=sid)["result_hash"] == complete["result_hash"]
        path = Path(call(new, "export", id=sid)["path"])
        assert path.parent == app.discovery.root
        with ZipFile(path) as archive:
            manifest = json.loads(archive.read("experiment.json"))
            assert manifest["id"] == sid and manifest["result_hash"] == complete["result_hash"]
            assert len(archive.read("summary.csv").splitlines()) == 16
            assert len(json.loads(archive.read("panel.json"))["clock"]) == 1290
            assert str(app.resources) not in json.dumps(manifest)
        history = Journal.load(new.discovery.root, sid)
        from research.audit_discovery_0270 import audit
        from quant_terminal.discovery.data import prepare
        totals = audit(history, prepare(history.meta["config"], None))
        assert totals["result_hash"] == complete["result_hash"] and totals["orders"] > 0
        assert totals["decisions"] == complete["reasons"]
        for fold in range(3):
            events = [e for e in history.events if e.get("fold") == fold]
            chosen = next(i for i, e in enumerate(events) if e["kind"] == "selected")
            assert len([e for e in events[:chosen] if e["kind"] == "finished"]) == 4
            assert len([e for e in events[chosen:] if e["kind"] == "finished"]) == 1
        replica = call(new, "repeat", id=sid)
        assert replica["parent"] == sid and replica["id"] != sid
        replay = wait(new, lambda s: s["state"] == "completed")
        assert replay["result_hash"] == complete["result_hash"] and replay["match"] is True
        assert len(call(new, "history")["items"]) == 2
    finally:
        new.close()


def test_cancellation_releases_workers_and_records_abandoned_trials(app):
    start = call(app, "start", config={"trials": 16})
    state = wait(app, lambda s: len(s["workers"]) == s["budget"]["workers"] and s["pending"])
    ids = [psutil.Process(pid) for pid in state["workers"]]
    call(app, "cancel", id=start["id"])
    stopped = wait(app, lambda s: s["state"] == "cancelled")
    assert stopped["done"] < stopped["total"] and stopped["abandoned"] > 0
    assert not stopped["workers"] and all(not p.is_running() for p in ids)
    assert not app.call("discovery_resume", {"id": start["id"]})["ok"]
    assert call(app, "history")["items"][0]["state"] == "cancelled"


def test_close_during_start_and_single_owner_across_windows(app):
    competing = Terminal(app.resources, app.config)
    try:
        start = call(app, "start", config={})
        assert not competing.call("discovery_start", {"config": {}})["ok"]
        assert not competing.call("discovery_resume", {"id": start["id"]})["ok"]
        app.close()
        assert call(competing, "status", id=start["id"])["state"] == "paused"
        second = call(competing, "start", config={})
        assert second["duplicate"] == start["id"]
        call(competing, "cancel", id=second["id"])
        wait(competing, lambda s: s["state"] == "cancelled")
    finally:
        competing.close()


def test_missing_spot_is_a_saved_failure_without_fallback(app):
    run = call(app, "start", config={"source": "asd"})
    failed = wait(app, lambda s: s["state"] == "failed")
    assert failed["done"] == failed["candidates"] == 0 and "BTC" in failed["error"]
    assert call(app, "history")["items"][0]["id"] == run["id"]
    assert not app.call("discovery_resume", {"id": run["id"]})["ok"]


def test_limits_halt_and_preserve_the_ledger(app, monkeypatch):
    monkeypatch.setattr(runtime, "CPU_SECONDS", 0)
    run = call(app, "start", config={})
    result = wait(app, lambda s: s["state"] == "limited")
    assert "CPU" in result["error"]
    assert call(app, "verify", id=run["id"])["done"] == 0


def test_abrupt_shutdown_recovers_last_commit_without_replaying_done_work(tmp_path):
    import os
    import subprocess
    import sys

    root = tmp_path/"investigación"
    code = """
import json, os, sys, time
from pathlib import Path
from quant_terminal.discovery.runtime import DiscoveryRuntime
r = DiscoveryRuntime(Path(sys.argv[1]))
s = r.request("start", {"config":{"trials":8}, "budget":{"profile":"saving"}}, None)
while not (s["done"] and s["pending"]):
    assert s["state"] == "running", s.get("error")
    time.sleep(.01)
    s = r.request("status", {}, None)
print(json.dumps([s["id"], s["workers"], [row["key"] for row in s["rows"]]]), flush=True)
os._exit(7)
"""
    env = dict(os.environ, PYTHONPATH=str(Path.cwd()/"src"))
    run = subprocess.run([sys.executable, "-c", code, str(root)], capture_output=True,
                         text=True, env=env, timeout=40)
    assert run.returncode == 7, run.stderr
    sid, pids, keys = json.loads(run.stdout.splitlines()[-1])
    end = time.monotonic()+8
    while any(psutil.pid_exists(pid) for pid in pids) and time.monotonic() < end:
        time.sleep(.05)
    assert not any(psutil.pid_exists(pid) for pid in pids)
    r = runtime.DiscoveryRuntime(root)
    try:
        state = r.request("verify", {"id": sid}, None)
        assert state["state"] == "interrupted" and state["done"] >= len(keys) > 0
        assert state["usage"]["ram"] == 0 < state["usage"]["peak"] and not state["workers"]
        assert runtime.usage_of(Journal.load(root, sid))["ram"] > 0
        r.request("resume", {"id": sid}, None)
        r.current.thread.join(30)
        final = r.request("verify", {"id": sid}, None)
        assert final["state"] == "completed" and final["done"] == 27
        records = Journal.load(root, sid, verify=True).events
        attempts = [e["trial"] for e in records if e["kind"] == "training"]
        assert all(attempts.count(k) == 1 for k in keys)
        assert final["usage"]["cpu"] > state["usage"]["cpu"]
    finally:
        r.close()


def test_resume_rejects_a_different_engine_or_a_changed_fingerprint(app, monkeypatch):
    sid = call(app, "start", config={"trials": 4}, budget={"profile": "saving"})["id"]
    call(app, "pause", id=sid)
    wait(app, lambda s: s["state"] == "paused")
    with monkeypatch.context() as m:
        m.setattr(runtime, "ENGINE", "cambio")
        for action in ("resume", "repeat"):
            assert not app.call("discovery_"+action, {"id": sid})["ok"]
    log = Journal.load(app.discovery.root, sid)
    log.append("prepared", key="panel", hashes={"BTCUSDT": "incorrecto"}, clock_sha="", versions={})
    log.append("paused")
    call(app, "resume", id=sid)
    failed = wait(app, lambda s: s["state"] == "failed")
    assert "huellas" in failed["error"] and failed["done"] == 0


def test_limit_preserves_records_and_duplicate_exports_have_distinct_names(tmp_path):
    from quant_terminal.discovery.journal import Limit
    log = Journal.create(tmp_path, {"budget": {"storage": 1}})
    for i in range(3):
        log.append("training", trial=f"i0-{i}")
    with pytest.raises(Limit):
        import random
        log.append("prepared", key="panel", detail={"large": random.Random(1).randbytes(900000).hex()})
    log.append("limited")
    assert len(Journal.load(tmp_path, log.id).events) == 5 and log.path.stat().st_size < 2**20
    assert log.export()["path"] != log.export()["path"]


def test_failed_journal_is_visible_and_cannot_be_resumed_or_overwritten(app):
    root = app.discovery.root
    root.mkdir(parents=True)
    path = root/("b"*32+".sqlite3")
    path.write_bytes(b"defectuoso")
    assert call(app, "history")["items"][0]["state"] == "corrupt"
    for action in ("resume", "export", "repeat", "verify", "cancel"):
        assert not app.call("discovery_"+action, {"id": path.stem})["ok"]
    assert path.read_bytes() == b"defectuoso"


def test_profile_can_run_offline_when_cpu_cores_are_scarce(tmp_path):
    hw = hardware(tmp_path) | dict(logical=2, physical=1, available=1000, free=2000)
    with pytest.raises(ValueError):
        budget({}, hw)
    for patch in (dict(storage=257), dict(seconds=1801)):
        with pytest.raises(ValueError):
            budget(patch, hw | dict(available=12000), historical=True)


def test_paused_export_waits_and_cancel_does_not_affect_another_run(app):
    first = call(app, "start", config={"trials": 3})
    call(app, "pause", id=first["id"])
    wait(app, lambda s: s["state"] == "paused")
    assert not app.call("discovery_export", {"id": first["id"]})["ok"]
    assert call(app, "cancel", id=first["id"])["state"] == "cancelled"
    assert call(app, "verify", id=first["id"])["state"] == "cancelled"
    second = call(app, "start", config={"trials": 3})
    assert not app.call("discovery_cancel", {"id": first["id"]})["ok"]
    assert call(app, "status")["id"] == second["id"]


def test_linked_owner_database_is_not_used(app, tmp_path):
    root = app.discovery.root
    root.mkdir(parents=True)
    protected = tmp_path/"original"
    protected.write_bytes(b"original")
    (root/"owner.sqlite3-journal").hardlink_to(protected)
    assert not app.call("discovery_start", {"config": {}})["ok"]
    assert protected.read_bytes() == b"original" and not (root/"owner.sqlite3").exists()


def test_worker_failure_cleans_up_remaining_workers(tmp_path, monkeypatch):
    closed = []

    class Worker:
        def __init__(self, i):
            self.i = i

        def close(self):
            closed.append(self.i)
            if self.i == 1:
                raise OSError("primer cierre fallido")

    log = Journal.create(tmp_path, {"budget": {"storage": 16}})
    c = runtime.Campaign(log, None, runtime.acquire(tmp_path))
    c.pool.extend([Worker(1), Worker(2)])
    monkeypatch.setattr(c, "_loop", lambda: (_ for _ in ()).throw(ValueError("parada")))
    c._run()
    assert closed == [1,2]
    assert c.state == "failed" and Journal.load(tmp_path, log.id).events[-1]["kind"] == "failed"


def test_lost_pause_write_recovers_in_the_same_window(app, monkeypatch):
    record = Journal.append

    def lose_pause(log, kind, **fields):
        if kind == "paused":
            raise sqlite3.OperationalError("escritura interrumpida")
        return record(log, kind, **fields)

    monkeypatch.setattr(Journal, "append", lose_pause)
    sid = call(app, "start", config={"trials": 3}, budget={"profile": "saving"})["id"]
    wait(app, lambda s: s["done"] > 0)
    call(app, "pause", id=sid)
    app.discovery.current.thread.join(15)
    assert not app.discovery.active
    status = call(app, "status", id=sid)
    assert status["state"] == "interrupted" and not status["workers"]
    assert "cierre" in status["error"] and status["usage"]["ram"] == 0
    assert call(app, "verify", id=sid)["state"] == "interrupted"
    assert call(app, "history")["items"][0]["state"] == "interrupted"
    earlier = status["rows"]
    assert 0 < len(earlier) < status["total"]
    call(app, "resume", id=sid)
    final = wait(app, lambda s: s["state"] == "completed")
    assert final["done"] == 12 and not final["error"] and final["rows"][:len(earlier)] == earlier
    assert call(app, "verify", id=sid)["result_hash"] == final["result_hash"]


def test_duplicate_uses_effective_grid_but_preserves_requested_limits(app):
    def stopped(trials):
        cfg = {"models": ["tree"], "features": ["price"], "trials": trials}
        run = call(app, "start", config=cfg)
        call(app, "cancel", id=run["id"])
        return wait(app, lambda s: s["state"] == "cancelled")

    first = stopped(4)
    same = stopped(16)
    assert same["grid"] == first["grid"] and same["duplicate"] == first["id"]
    assert first["config"]["trials"] == 4 and same["config"]["trials"] == 16
    assert first["signature"] != same["signature"]
    shorter = stopped(3)
    assert len(shorter["grid"]) == 3 and shorter["duplicate"] is None


@pytest.mark.parametrize("profile,total,available,processes,ram", [
    ("intensive", 7900, 6000, 4, 3950),
    ("balanced", 3900, 2600, 2, 1950),
    ("intensive", 3900, 2600, 3, 1950),
    ("balanced", 7900, 1350, 1, 838),
])
def test_presets_respect_half_physical_ram(profile, total, available, processes, ram):
    hw = dict(logical=16, physical=8, available=available, ram=total, free=2000)
    selected = budget({"profile": profile}, hw)
    assert selected["workers"] == processes and selected["ram"] == ram
    assert 512*processes <= ram <= min(total//2, available-512)
