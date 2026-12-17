"""Puente y ciclo de vida de la aplicación con perfiles temporales y sin red."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, enumerate as threads
import time

import pytest

from quant_terminal.agent.journal import TradeJournal
from quant_terminal.agent.session import Session
from quant_terminal.service import Terminal
from research import live

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def app(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("La demostración no admite conexiones públicas ni privadas.")
    monkeypatch.setattr(live, "connect", forbidden)
    monkeypatch.setattr(live, "urlopen", forbidden)
    terminal = Terminal(ROOT, tmp_path/"preferences.json")
    yield terminal
    terminal.close()


def call(app, action, **params):
    result = app.call("agent_"+action, params)
    assert result["ok"], result
    assert json.dumps(result, allow_nan=False)
    return result["data"]


def wait(app, check):
    end = time.monotonic()+4
    while time.monotonic() < end:
        state = call(app, "state")
        if check(state):
            return state
        time.sleep(.025)
    pytest.fail(str(state.get("state")))


@pytest.mark.parametrize("action,params", [
    ("start", {"mode": "paper", "config": {}}), ("start", {"mode": "observer", "config": {}}),
    ("start", {"mode": "live", "config": {"apiKey": "xx"}}),
    ("start", {"mode": "demo", "config": {"path": "2025.csv"}}),
    ("start", {"mode": "demo", "config": {"risk": 101}}),
    ("start", {"mode": "demo", "config": {"source": "real"}}),
    ("start", {"mode": "demo", "config": {"model": "custom"}}),
    ("order", {"symbol": "BTCUSDT"}), ("withdraw", {}), ("trade", {}), ("train", {}),
    ("export", {"id": "../cache", "format": "json"}), ("state", {"asset": "DOGE"}),
    ("state", {"interval": "1s"}), ("observe", {"start": True}),
    ("preview", {"config": {}, "path": "2025"}), ("resume", {}),
])
def test_boundaries(app, action, params):
    assert not app.call("agent_"+action, params)["ok"]
    assert not app.agent.active and not list(app.config.parent.rglob("*.csv"))


def test_preview_is_offline_reproducible_and_does_not_start_or_write(app):
    initial = call(app, "state")
    assert initial["state"] == "idle" and initial["config"]["capital"] == 10000
    assert call(app, "status") == {"state": "idle"}
    preview = call(app, "preview", config={"seed": 29}, asset="ETH", interval="5m")
    assert len(preview["bars"]) == 14 and not app.agent.active
    assert not list(app.config.parent.rglob("*.sqlite3"))
    started = call(app, "start", mode="demo", config={"seed": 29})
    assert started["state"] == "running"
    assert call(app, "state", asset="ETH", interval="5m")["bars"] == preview["bars"]
    assert call(app, "observe")["rows"]["BTC"]["quality"] == "offline"


def test_concurrent_starts_only_one_worker_and_clean_shutdown(app):
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda _: app.call("agent_start", {"mode": "demo", "config": {"speed": 12}}),
                                range(4)))
    assert sum(r["ok"] for r in results) == 1
    assert len([t for t in threads() if t.name == "QuantTerminal-agent"]) == 1
    time.sleep(.55)
    assert call(app, "state")["seq"] >= 2
    paused = call(app, "pause")
    accent = call(app, "status")
    assert accent == {"state": "paused", "positions": len(paused["positions"]),
                      "drawdown": paused["account"]["drawdown"], "problem": None}
    time.sleep(.25)
    assert call(app, "state")["seq"] == paused["seq"]
    call(app, "resume")
    state = wait(app, lambda s: s["seq"] > paused["seq"]+2)
    assert state["account"] and state["events"] and state["bars"]
    app.close()
    assert not any(t.name == "QuantTerminal-agent" for t in threads())
    fresh = Terminal(ROOT, app.config)
    try:
        assert call(fresh, "state")["state"] == "idle"
        listing = call(fresh, "sessions")
        assert len(listing) == 1 and not listing[0]["interrupted"]
        archived = call(fresh, "archive", id=state["id"], asset="BTC")
        assert archived["state"] == "stopped" and not archived["positions"]
        assert archived["id"] == state["id"] and archived["curve"]
    finally:
        fresh.close()


def test_pause_committed_across_clock_timeout_keeps_worker(app, monkeypatch):
    ticking, expired = Event(), Event()
    original = app.agent.cv.wait

    def watch(timeout=None):
        ticking.set()
        notified = original(timeout)
        if not notified and app.agent.session.state == "paused":
            expired.set()
        return notified

    monkeypatch.setattr(app.agent.cv, "wait", watch)
    call(app, "start", mode="demo", config={"speed": 12})
    assert ticking.wait(4)
    with app.agent.cv:
        time.sleep(.2)  # La pausa retiene el bloqueo más de un intervalo del reloj.
        paused = call(app, "pause")
    assert expired.wait(4)
    resumed = call(app, "resume")
    assert resumed["id"] == paused["id"]
    assert wait(app, lambda s: s["seq"] > resumed["seq"])["state"] == "running"


def test_pause_persists_and_export_checks_survive_restoring_preferences(app):
    first = call(app, "start", mode="demo", config={"speed": 12, "scenario": "volatile"})
    s = wait(app, lambda r: r["account"]["closed"] > 0 or r["seq"] > 25)
    stopped = call(app, "stop")
    sid = s["id"]
    assert first["id"] == sid and stopped["state"] == "stopped"
    assert not app.agent.active
    assert app.call("reset", {})["ok"]
    assert call(app, "verify", id=sid)["frames"] == stopped["seq"]+1
    for fmt in ("csv", "json"):
        path = Path(call(app, "export", id=sid, format=fmt))
        assert path.is_file() and app.config.parent in path.parents
    page = call(app, "page", id=sid, kind="events")
    row = page["rows"][0]
    assert call(app, "detail", id=sid, seq=row["seq"], index=row["index"], trade=False)["event"]
    assert call(app, "sessions")[0]["config"]["scenario"] == "volatile"


def test_storage_failure_is_visible_and_cannot_retry_mutated_state(app, monkeypatch):
    committed = call(app, "start", mode="demo", config={"speed": 4})
    original = TradeJournal.append
    def fail(*args):
        raise OSError("sin espacio")
    monkeypatch.setattr(TradeJournal, "append", fail)
    error = wait(app, lambda s: s["state"] == "error")
    assert "diario" in error["warning"] and not app.agent.active
    for key in ("bars", "sparks", "account", "positions", "contexts", "curve", "seq", "events"):
        assert error[key] == committed[key], key
    assert not app.call("agent_resume", {})["ok"]
    monkeypatch.setattr(TradeJournal, "append", original)
    assert call(app, "start", mode="demo", config={})["id"] != error["id"]


def test_model_error_yields_technical_pause_without_losing_session(app, monkeypatch):
    original = Session._analyze
    monkeypatch.setattr(Session, "_analyze", lambda *_: False)
    call(app, "start", mode="demo", config={"speed": 4})
    s = wait(app, lambda x: x["state"] == "paused")
    assert s["problem"] == "model"
    monkeypatch.setattr(Session, "_analyze", original)
    assert call(app, "resume")["id"] == s["id"]
    assert wait(app, lambda x: x["seq"] >= s["seq"]+2)["state"] == "running"


def test_last_account_always_appears_at_the_end_of_decimated_charts(app):
    call(app, "start", mode="demo", config={})
    with app.agent.cv:
        app.agent.session.analytics.stride = 16
        app.agent.session.step()
        app.agent.session.step()
    stopped = call(app, "stop")
    assert stopped["curve"][-1] == [
        stopped["time"], stopped["account"]["equity"], stopped["account"]["drawdown"]]
    archived = call(app, "archive", id=stopped["id"], asset="BTC")
    assert archived["curve"][-1] == stopped["curve"][-1]


def test_reopen_checks_even_unsampled_early_frames(app):
    with app.agent.cv:
        sid = call(app, "start", mode="demo", config={"scenario": "quiet"})["id"]
        for _ in range(125):
            app.agent.session.step()
        call(app, "stop")
    with app.agent.journal.db as db:
        db.execute("DROP TRIGGER no_update")
        db.execute("UPDATE frames SET equity=14 WHERE sid=? AND seq=2", (sid,))
    damaged = app.call("agent_archive", {"id": sid, "asset": "ETH"})
    assert not damaged["ok"] and "integridad" in damaged["error"]
