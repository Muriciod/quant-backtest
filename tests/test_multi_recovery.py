"""Recuperación de ASD-05. Solo perfiles locales temporales y precios sintéticos."""
from contextlib import closing
import sys

import pytest

from qa.audit_multi import DEMO, run
from quant_terminal.discovery.alpha import runtime as base
from quant_terminal.discovery.journal import Journal, Limit, acquire
from quant_terminal.discovery.multi import campaign, contract as c, data, runtime

HW = dict(physical=4, logical=8, ram=16384, available=12000, free=20000)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    client = runtime.Multi(base.default_profile())
    client.shared = tmp_path/"coordinador"
    monkeypatch.setattr(base, "hardware", lambda root:HW)
    monkeypatch.setattr(client, "_launch", lambda *args:pytest.fail("No se autorizó un proceso."))
    monkeypatch.setattr(client, "_preflight", lambda:pytest.fail("No debe leer históricos."))
    monkeypatch.setattr(data, "load", lambda:pytest.fail("No debe cargar originales."))
    return client


def test_source_cannot_run_history_even_with_budget(app, monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    spec = c.experiment({"source":"asd05"}, "night")
    budget = dict(preset="night", accepted=True, trials=c.limits(HW,spec)["trials"])
    with pytest.raises(ValueError, match="EXE"):
        app.request("start", dict(config=spec, budget=budget))
    with pytest.raises(ValueError, match="ejecutable"):
        campaign.assemble(spec)
    assert not app.history() and not app.shared.exists()


@pytest.mark.parametrize("changes", [
    dict(assets=["BTC"]), dict(calendar="2025"), dict(start="2023-01-01"), dict(seed=22),
    dict(frequency=1), dict(source="oi"), dict(source="l2"), dict(symbol="BTCUSDT"),
    dict(scenario="positive"), dict(quota=65), dict(rule="custom"), dict(design="demo"),
])
def test_no_free_parameters_or_calendar(app, changes):
    with pytest.raises(ValueError):
        app.request("check", dict(config={"source":"asd05"} | changes, budget=dict(preset="night")))
    assert not app.shared.exists()


def test_lock_and_separate_acceptance(app):
    with closing(acquire(app.profile)), pytest.raises(ValueError, match="Otra ventana"):
        app.request("start", DEMO)
    with pytest.raises(ValueError, match="24 horas"):
        app.request("start", DEMO | dict(budget=dict(preset="intensive",accepted=True)))
    with pytest.raises(ValueError, match="capacidad"):
        app.request("start", DEMO | dict(budget=DEMO["budget"] | dict(trials=61)))
    assert not app.history()


def session(app):
    log = base.create(app.root, c.experiment(DEMO["config"],"test"), HW, c=c)
    base._commands(log)
    return log


def test_paused_session_cannot_be_extended_or_read_early(app):
    log = session(app)
    log.append("paused", usage=dict(seconds=899,cpu=50,peak=400,ram=0))
    for action in ("report","trade","trials","export","repeat"):
        with pytest.raises(ValueError):
            app.request(action,dict(id=log.id))
    with pytest.raises(ValueError):
        app.request("resume",dict(id=log.id, budget=dict(preset="night")))
    with pytest.raises(ValueError, match="tiempo"):
        app.request("resume",dict(id=log.id))
    row = app.request("status",dict(id=log.id))
    assert row["state"] == "limited" and row["usage"]["seconds"] >= 899


@pytest.mark.parametrize("change", [
    dict(cpu=2700),dict(age=301),dict(seconds=780),dict(ram=8193),dict(available=1023),dict(free=8192),
])
def test_monitor_limits(change):
    budget = c.limits(HW,c.experiment(DEMO["config"],"test"))
    usage = dict(cpu=10,age=0,seconds=2,ram=100,available=1024,free=13000)
    c.guard(usage,budget,"explore")
    with pytest.raises(Limit):
        c.guard(usage | change,budget,"explore")


def test_low_memory_or_disk_blocks_launch():
    spec = c.experiment(DEMO["config"],"test")
    for change in (dict(free=12287),dict(available=1400)):
        with pytest.raises(ValueError):
            c.limits(HW | change,spec)


def test_interruption_costs_are_never_refunded():
    events = [dict(kind="proposed",fold=1,count=80000),dict(kind="training",stage="internal",fold=1),
              dict(kind="queued"),dict(kind="training",stage="internal",fold=1)]
    charges = campaign.Charges(events)
    assert charges.attempts == [0,2,0]
    charges.charge(1,39998,0)
    for fold in (0,2):
        charges.charge(fold,40000,80000)
    assert sum(charges.attempts) == 120000 and sum(charges.proposals) == 240000
    for fold in range(3):
        for attempt,proposal in ((1,0),(0,1)):
            with pytest.raises(Limit):
                charges.charge(fold,attempt,proposal)


def test_stale_writer_and_altered_journal(app):
    log = session(app)
    stale = Journal.load(app.root, log.id)
    log.append("paused", usage=dict(seconds=3,cpu=3,peak=400,ram=0))
    with pytest.raises(ValueError, match="Otra sesión"):
        stale.append("queued")
    payload = log.path.read_bytes()
    assert log.head.encode() in payload
    log.path.write_bytes(payload.replace(log.head.encode(), b"0"*64))
    with pytest.raises(ValueError):
        app.request("verify",dict(id=log.id))
    assert app.history()[0]["state"] == "corrupt"


def test_actual_process_recovery_repeat_export_and_cancel(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    result = run(tmp_path)
    assert result["attempts"] > result["done"] == 60
    assert result["report"]["counts"]["base"] == result["full"]["counts"]["base"] > 0
    assert result["full"]["counts"]["audit"] > 0
    app = runtime.Multi(base.default_profile())
    stopped = next(r for r in app.history() if r["state"] == "cancelled")
    with pytest.raises(ValueError):
        app.request("resume",dict(id=stopped["id"]))
    path, = app.root.glob("*.report.*.zip")
    with path.open("ab") as stream:
        stream.write(b"x")
    with pytest.raises(ValueError, match="alterada"):
        app.request("export",dict(id=path.name.split(".")[0],full=False))
    assert path.stat().st_size == result["report"]["bytes"]+1
