"""Pruebas de recuperación ASD-04 en perfiles temporales, sin acceso al mercado."""
from contextlib import closing
from shutil import copyfile
import sys
from time import monotonic, sleep
from types import SimpleNamespace

import psutil
import pytest

from quant_terminal.discovery.alpha import campaign, contract, runtime as rt
from quant_terminal.discovery.alpha.runner import Runner
from quant_terminal.discovery.journal import Journal, acquire
from quant_terminal.discovery.status import usage_of


HW = dict(physical=2, logical=4, ram=32768, available=12000, free=20000)
QUICK = dict(config=dict(source="synthetic", scenario="iid", seed=3049173),
             budget=dict(preset="test", accepted=True))
HISTORY = dict(config=dict(source="asd04"), budget=dict(preset="night", accepted=True, trials=54000))


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    first, second = (rt.Alpha(tmp_path/name) for name in ("primer perfil", "otro perfil"))
    first.shared = second.shared = tmp_path/"coordinador"
    fake = SimpleNamespace(preflight=lambda: dict(months=360))
    monkeypatch.setattr(sys,"frozen",True,raising=False)
    monkeypatch.setitem(sys.modules, "quant_terminal.discovery.alpha.inputs", fake)
    monkeypatch.setattr(rt, "hardware", lambda root: HW)
    launches = []
    monkeypatch.setattr(rt, "launch", lambda sid,token: launches.append(sid))
    return first, second, fake, launches


def test_no_primary_from_python_or_with_changed_preflight(isolated,monkeypatch):
    app, _, _, launches = isolated
    with pytest.raises(ValueError,match="capacidad"):
        app.request("start",HISTORY|dict(budget=HISTORY["budget"]|dict(trials=108000)))
    monkeypatch.setattr(sys,"frozen",False)
    with pytest.raises(ValueError,match="EXE"):
        app.request("start",HISTORY)
    assert not app.history() and not launches and not app.shared.exists()


def test_source_must_still_match_after_preview_and_before_spending_primary(isolated):
    one, _, fake, calls = isolated
    check = one.request("check", HISTORY | dict(budget={"preset":"night"}))
    assert check["proof"]["months"] == 360 and not one.shared.exists()

    def changed():
        raise ValueError("Cambió la entrada")

    fake.preflight = changed
    with pytest.raises(ValueError, match="entrada"):
        one.request("start", HISTORY)
    assert not calls and not one.history() and not (one.shared/"primary.ref").exists()


def test_only_one_primary_and_one_replica_even_in_another_profile(isolated,monkeypatch):
    one, two, _, calls = isolated
    sid = one.request("start", HISTORY)["id"]
    assert (one.shared/"primary.ref").read_text() == sid
    with pytest.raises(ValueError):
        two.request("start", HISTORY)
    assert not two.history()
    # Cabecera ficticia sin precios, órdenes ni métricas, para ejercer solo la reserva.
    log = Journal.load(one.root, sid)
    log.append("prepared", key="panel", identity={"fixture": True})
    log.append("report", key="report", detail={})
    log.append("completed", fingerprint=campaign.fingerprint(log), match=None, usage=usage_of(log))
    two.root.mkdir(exist_ok=True)
    copyfile(log.path, two.root/log.path.name)
    repeat = dict(id=sid, accepted=True)
    monkeypatch.setattr(rt, "hardware", lambda root: HW|dict(physical=1))
    replica = one.request("repeat", repeat)
    assert replica["id"] != sid and replica["parent"] == sid
    assert replica["budget"]["workers"] == 1
    assert replica["budget"]["scale"] == log.meta["budget"]["scale"] == 2
    assert replica["total"] == log.meta["budget"]["trials"] == 54000
    assert (one.shared/"replica.ref").read_text() == replica["id"]
    for app in (one,two):
        with pytest.raises(ValueError):
            app.request("repeat", repeat)
        with pytest.raises(ValueError):
            app.request("start", HISTORY)
    assert calls == [sid,replica["id"]]
    copy = Journal.load(one.root, replica["id"])
    copy.append("paused", usage=dict(seconds=900, cpu=900, peak=500, ram=0))
    monkeypatch.setattr(rt, "hardware", lambda root: HW|dict(physical=4,logical=8))
    resumed = one.request("resume", dict(id=copy.id))
    assert resumed["total"] == replica["total"] and resumed["budget"]["scale"] == 2
    assert resumed["usage"]["seconds"] >= 900 and resumed["usage"]["cpu"] >= 900


def test_manual_intensive_confirmation_and_exclusive_owner(isolated):
    app, _, _, launches = isolated
    opts = dict(preset="intensive", accepted=True)
    with closing(acquire(app.profile)), pytest.raises(ValueError):
        app.request("start", QUICK)
    with pytest.raises(ValueError):
        app.request("start", QUICK | dict(budget=opts))
    assert not launches
    result = app.request("start", QUICK | dict(budget=opts | dict(confirmed=True)))
    assert result["budget"]["seconds"] == 86400 and launches == [result["id"]]
    assert rt.coordinate(app, result["id"], "b"*32) != 0


def test_irreversible_cancel_after_interruption_never_exposes_a_partial_exterior(isolated):
    app, _, _, launches = isolated
    sid = app.request("start", QUICK)["id"]
    log = Journal.load(app.root, sid)
    log.append("running", pid=1, birth=-1, usage=usage_of(log))
    log.append("training", stage="internal", trial="i0-1", phase="explore", fold=0)
    rt.command(log, rt._last(log,"queued")["token"], "cancel")
    row = app.request("status", dict(id=sid))
    assert row["state"] == "cancelled" and row["attempts"] == row["abandoned"] == 1
    assert not row["pending"] and "decision" not in row and "result_hash" not in row
    for action in ("report","resume","repeat","export","trials","window"):
        with pytest.raises(ValueError):
            app.request(action, dict(id=sid))
    assert launches == [sid]


def test_pause_does_not_refill_or_extend_a_budget(isolated):
    app, _, _, calls = isolated
    log = rt.create(app.root, contract.experiment(QUICK["config"],"test"), HW)
    rt._commands(log)
    log.append("paused", usage=dict(seconds=899, cpu=1000, peak=500, ram=0))
    with pytest.raises(ValueError):
        app.request("resume", dict(id=log.id, budget=dict(preset="night")))
    with pytest.raises(ValueError, match="tiempo"):
        app.request("resume", dict(id=log.id))
    row = app.request("status", dict(id=log.id))
    assert row["state"] == "limited" and row["usage"]["seconds"] >= 899 and not calls


def test_changed_panel_stops_before_any_new_work(isolated,monkeypatch):
    app, _, _, _ = isolated
    sid = app.request("start", QUICK)["id"]
    log = Journal.load(app.root, sid)
    runner = Runner(log, monotonic())
    log.append("prepared", key="panel", identity={"hashes": {"BTCUSDT":"a"*64}})
    monkeypatch.setattr(campaign,"assemble",lambda spec: SimpleNamespace(hashes={"BTCUSDT":"b"*64}))
    with pytest.raises(ValueError, match="prefijo"):
        runner._campaign(log.meta["config"], "", {})
    assert not any(e["kind"]=="training" for e in log.events)


@pytest.mark.parametrize("stage", ["internal","external"])
def test_freeze_is_one_way(stage):
    job = dict(kind="training", trial="i0-1" if stage=="internal" else "e0", stage=stage, task_sha="abc")
    seal = dict(kind="frozen", key="freeze")
    with pytest.raises(ValueError, match="secuencia"):
        campaign.verify(SimpleNamespace(events=[seal,job] if stage=="internal" else [job]))


def _wait(app, sid, ready):
    deadline = monotonic()+120
    while monotonic()<deadline:
        row = app.request("status", dict(id=sid))
        if ready(row):
            return row
        assert row["state"] in rt.ACTIVE, (row["state"],row["error"])
        sleep(.05)
    pytest.fail("Se agotó el tiempo de prueba del coordinador ASD-04.")


def test_crash_recovery(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(rt, "hardware", lambda root: HW)
    app = rt.Alpha(rt.default_profile())
    assert app.root.is_relative_to(tmp_path)
    sid = app.request("start", QUICK)["id"]
    try:
        first = _wait(app, sid, lambda r: r["done"] and r["pending"])
        assert "decision" not in first
        with pytest.raises(ValueError):
            app.request("report", dict(id=sid))
        log = Journal.load(app.root,sid)
        running = rt._last(log,"running")
        proc = psutil.Process(running["pid"])
        assert proc.create_time() == running["birth"] and sid in proc.cmdline()
        assert "--alpha-worker" in proc.cmdline() and log.path.is_relative_to(tmp_path)
        workers = proc.children(recursive=True)
        assert workers
        proc.kill()
        proc.wait(10)
        assert not psutil.wait_procs(workers,10)[1]
        lost = _wait(app, sid, lambda r: r["state"]=="interrupted")
        app.request("resume",dict(id=sid))
        _wait(app, sid, lambda r: r["done"]>lost["done"])
        app.request("pause",dict(id=sid))
        paused = _wait(app, sid, lambda r: r["state"]=="paused")
        assert paused["usage"]["seconds"] >= lost["usage"]["seconds"]+30
        assert paused["usage"]["cpu"] >= lost["usage"]["cpu"]+60
        assert paused["attempts"] >= lost["attempts"]
        app = rt.Alpha(rt.default_profile())
        app.request("resume",dict(id=sid))
        done = _wait(app,sid,lambda r:r["state"]=="completed")
        assert done["done"] == 60 and done["abandoned"] == done["attempts"]-60
        assert done["usage"]["seconds"] >= paused["usage"]["seconds"]
        log = Journal.load(app.root,sid,verify=True)
        campaign.verify(log,complete=True)
        for fold in range(3):
            assert log.slots[f"s{fold}"]["seq"] < log.slots["freeze"]["seq"] < log.slots[f"e{fold}"]["seq"]
            assert log.detail(f"e{fold}")["rule"] == log.slots[f"s{fold}"]["rule"]
        rejected = next(k for k,e in log.slots.items() if e.get("rank") and not e["rank"]["eligible"])
        with pytest.raises(ValueError):
            app.request("window",dict(id=sid,key=rejected,period=0))
        monkeypatch.setattr(rt, "hardware", lambda root: HW|dict(physical=1))
        other = app.request("repeat",dict(id=sid,accepted=True))["id"]
        replica = _wait(app,other,lambda r:r["state"]=="completed")
        assert replica["budget"]["workers"] == 1 and replica["match"]
        assert other!=sid and replica["result_hash"] == done["result_hash"]
        assert app.request("report",dict(id=sid))["decision"] == replica["decision"]
        stopped = app.request("start", QUICK)["id"]
        _wait(app,stopped,lambda r:r["pending"])
        running = rt._last(Journal.load(app.root,stopped),"running")
        coordinator = psutil.Process(running["pid"])
        pool = coordinator.children(recursive=True)
        app.request("cancel",dict(id=stopped))
        cancelled = _wait(app,stopped,lambda r:r["state"]=="cancelled")
        assert "decision" not in cancelled and not cancelled["pending"]
        assert not psutil.wait_procs([coordinator,*pool],10)[1]
        with pytest.raises(ValueError):
            app.request("resume",dict(id=stopped))
    finally:
        for item in app.history():
            if item["state"] in rt.ACTIVE:
                app.request("cancel",dict(id=item["id"]))
                _wait(app,item["id"],lambda r:r["state"] not in rt.ACTIVE)
