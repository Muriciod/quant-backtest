"""Demos breves del terminal, con transporte sintético y archivos temporales."""
import asyncio
import json
from pathlib import Path
from threading import Event, Thread
import time
from types import SimpleNamespace

import pytest

from research import live
from research.live_store import records, segments, verify
from quant_terminal.monitor import Monitor


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("La prueba no admite conexiones")

    monkeypatch.setattr(live, "connect", blocked)
    monkeypatch.setattr(live, "urlopen", blocked)
    monkeypatch.setattr(live.shutil, "disk_usage", lambda _: SimpleNamespace(free=8 * 1024**3))


@pytest.fixture
def monitor():
    controller = Monitor()
    yield controller
    controller.close()


def wait_for(monitor, condition):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        status = monitor.status()
        if condition(status):
            return status
        time.sleep(.01)
    pytest.fail(f"Estado inesperado: {monitor.status()}")


def test_preview_is_read_only_and_requires_matching_confirmation(monitor, tmp_path):
    assert monitor.status()["state"] == "idle"
    with pytest.raises(ValueError):
        monitor.start(tmp_path, 30)
    plan = monitor.preview(tmp_path, 60)
    assert Path(plan["path"]).parent == tmp_path / "QuantTerminal-demo"
    assert plan["profile"] == "RESEARCH" and plan["symbols"] == ["BTCUSDT", "ETHUSDT"]
    assert (plan["seconds"], plan["limit"], plan["reserve"], plan["free"]) == (
        60, 64 * 1024**2, 4 * 1024**3, 8 * 1024**3)
    with pytest.raises(ValueError):
        monitor.start(tmp_path, 30)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("seconds", [0, 31, 300, 86400, 30.0, "60", True])
def test_duration_allowlist(monitor, tmp_path, seconds):
    with pytest.raises(ValueError):
        monitor.preview(tmp_path, seconds)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("name", ["OneDrive - pruebas", "PROSPECTIVE", "pilot", "2025", "git"])
def test_no_cloud_repository_campaign_or_reserved_directory(monitor, tmp_path, name):
    root = tmp_path / name
    root.mkdir()
    if name == "git":
        (root / ".git").mkdir()
    with pytest.raises(ValueError):
        monitor.preview(root, 30)
    assert not (root / "QuantTerminal-demo").exists()


def test_start_rechecks_storage_and_never_reuses_a_target(monitor, tmp_path, monkeypatch):
    plan = monitor.preview(tmp_path, 30)
    path = Path(plan["path"])
    path.mkdir(parents=True)
    original = path / "original"
    original.write_bytes(b"original")
    with pytest.raises(ValueError):
        monitor.start(tmp_path, 30)
    assert list(path.iterdir()) == [original] and original.read_bytes() == b"original"
    next_plan = monitor.preview(tmp_path, 30)
    assert next_plan["path"] != plan["path"]
    monkeypatch.setattr(live.shutil, "disk_usage", lambda _: SimpleNamespace(free=4 * 1024**3))
    with pytest.raises(ValueError, match="espacio|Espacio"):
        monitor.start(tmp_path, 30)
    assert not Path(next_plan["path"]).exists()


def test_stop_closes_both_archives_and_cannot_replay_confirmation(monitor, tmp_path, monkeypatch):
    monkeypatch.setattr(live, "ROUTES", {})
    root = Path(monitor.preview(tmp_path, 30)["path"])
    assert monitor.start(tmp_path, 30)["state"] == "starting"
    wait_for(monitor, lambda s: s["state"] == "running")
    with pytest.raises(ValueError):
        monitor.start(tmp_path, 30)
    assert monitor.stop()["state"] in ("stopping", "stopped")
    final = wait_for(monitor, lambda s: s["state"] == "stopped")
    assert final["reason"] == "stop" and final["bytes"] > 0
    assert final["history"][0]["session"] == final["session"]
    assert not list(root.rglob("*.part"))
    files = segments(root, final["session"])
    assert {f.parent.name for f in files} == {"BTCUSDT", "ETHUSDT"}
    for file in files:
        start, end = list(records(file))
        assert start["data"]["planned_s"] == 30 and start["data"]["profile"] == "RESEARCH"
        assert end["kind"] == "end" and end["data"]["reason"] == "stop"
    assert verify(root)["unfinished"] == 0
    with pytest.raises(ValueError):
        monitor.start(tmp_path, 30)


def test_periodic_publication_and_close_with_synthetic_streams(monitor, tmp_path, monkeypatch):
    async def stream(self, asset, route):
        asset.online.add(route)
        event = dict(e="depthUpdate", s=asset.symbol, E=live.now()//1000, U=9, u=11,
                     pu=8, b=[["99.99","3"]], a=[])
        self.consume(asset, route, event)
        self.consume(asset, route, dict(lastUpdateId=10, E=live.now()//1000,
                     bids=[["99.99","1"],["99","1"]], asks=[["100.01","1"],["101","1"]]), True)
        for seq in range(12, 40):
            await asyncio.sleep(.2)
            self.consume(asset, route, event | dict(E=live.now()//1000, U=seq, u=seq, pu=seq-1))

    monkeypatch.setattr(live, "ROUTES", {"public": ("depth@100ms", "bookTicker")})
    monkeypatch.setattr(live.Collector, "stream", stream)
    root = Path(monitor.preview(tmp_path, 30)["path"])
    monitor.start(tmp_path, 30)
    state = wait_for(monitor, lambda s: all(a["bid"] == 99.99 for a in s["assets"]))
    assert state["received"] >= 2 and state["clock_ok"] is None
    monitor.close()
    assert monitor.status()["reason"] == "stop"
    quality = verify(root)
    assert quality["unfinished"] == quality["sequence_errors"] == 0
    assert quality["counts"]["synced"] == quality["counts"]["end"] == 2


def test_close_waits_for_startup_and_cleanup(monitor, tmp_path, monkeypatch):
    entered, stopping, release, cleaned = Event(), Event(), Event(), Event()
    run = live.run

    async def delayed(*args, **kwargs):
        entered.set()
        assert kwargs["stop_event"].wait(3)
        stopping.set()
        assert release.wait(3)
        state = await run(*args, **kwargs)
        cleaned.set()
        return state

    monkeypatch.setattr(live, "run", delayed)
    monitor.preview(tmp_path, 60)
    monitor.start(tmp_path, 60)
    assert entered.wait(2)
    closer = Thread(target=monitor.close)
    closer.start()
    try:
        assert stopping.wait(2)
        assert closer.is_alive() and monitor.status()["state"] == "stopping"
    finally:
        release.set()
        closer.join(3)
    assert not closer.is_alive() and cleaned.is_set()
    assert monitor.status()["state"] == "stopped"
    with pytest.raises(ValueError):
        monitor.preview(tmp_path, 30)


def test_startup_failure_is_visible(monitor, tmp_path, monkeypatch):
    async def failure(*args, **kwargs):
        raise SystemExit("Espacio insuficiente para la reserva")

    monkeypatch.setattr(live, "run", failure)
    monitor.preview(tmp_path, 30)
    monitor.start(tmp_path, 30)
    final = wait_for(monitor, lambda s: s["state"] == "error")
    assert "reserva" in final["message"] and final["received"] == 0
    assert not any(a["synced"] for a in final["assets"])


def test_stop_retires_unused_confirmation(monitor, tmp_path):
    monitor.preview(tmp_path, 30)
    assert monitor.stop()["state"] == "idle"
    with pytest.raises(ValueError):
        monitor.start(tmp_path, 30)
    assert not list(tmp_path.iterdir())


def test_thread_start_failure_is_terminal_and_safe_to_close(monitor, tmp_path, monkeypatch):
    def unavailable(self):
        raise RuntimeError("sin recursos")

    monkeypatch.setattr(Thread, "start", unavailable)
    monitor.preview(tmp_path, 30)
    result = monitor.start(tmp_path, 30)
    assert result["state"] == "error" and "sin recursos" in result["message"]
    monitor.close()
    assert monitor.status()["state"] == "error"


def test_book_flow_clock_gap_and_stale_state_are_independent(monitor, tmp_path, monkeypatch):
    t = 1_798_761_600_000_000
    disconnect = Event()
    monkeypatch.setattr(live, "now", lambda: t)
    monkeypatch.setattr(live, "monotonic_us", lambda: t)

    async def synthetic(root, symbols, seconds, limit, profile, reserve, *, stop_event, on_state):
        with live.Archive(root, limit, profile, reserve) as archive:
            c = live.Collector(archive, symbols)
            a = c.assets["BTCUSDT"]
            a.online.update(("public", "market"))
            a.oi, a.latest["openInterest"] = 42.5, t
            c.clock = live.measurement(t-20_000, t, t+200_000, 20_000)
            c.consume(a, "public", dict(e="depthUpdate", s=a.symbol, E=t//1000, U=9, u=11,
                                        pu=8, b=[["99.99", "3"]], a=[]))
            c.consume(a, "public", dict(lastUpdateId=10, E=t//1000,
                                        bids=[["99.99","1"],["99","1"]],
                                        asks=[["100.01","1"],["101","1"]]), True)
            a.flow_gap = False
            c.consume(a, "market", dict(e="aggTrade", s=a.symbol, E=t//1000, a=10,
                                        p="100", q="2", m=True))
            a.sample(t)
            on_state(c.status(None), {a.symbol: a.row})
            assert disconnect.wait(3)
            c.disconnected(a, "public", ValueError("Discontinuidad pu/u"))
            a.online.remove("public")
            a.sync = live.Sync()
            on_state(c.status(None), {a.symbol: a.row})
            assert stop_event.wait(3)
        return c.status("disk_limit")

    monkeypatch.setattr(live, "run", synthetic)
    monitor.preview(tmp_path, 30)
    monitor.start(tmp_path, 30)
    try:
        current = wait_for(monitor, lambda s: s["received"] == 2)
        assert current["clock_ok"] is False and current["clock"]["offset_ms"] == 210
        btc, eth = current["assets"]
        assert btc["synced"] and btc["bilateral"] and not eth["synced"]
        assert (btc["bid"], btc["ask"], btc["spread"], btc["oi"]) == (99.99, 100.01, 2, 42.5)
        assert (btc["cut"], btc["local_us"], btc["exchange_us"]) == (t, t, t)
        assert btc["depth"][1] == [3, 1] and btc["obi"] == .5
        assert (btc["buy"], btc["sell"], btc["cvd"]) == (0, 2, -2)
        assert btc["counts"]["aggTrade"] == 1 and eth["bid"] is None
        json.dumps(current, allow_nan=False)
        btc["counts"].clear()
        assert monitor.status()["assets"][0]["counts"]["aggTrade"] == 1
        monkeypatch.setattr(live, "now", lambda: t + 2_000_001)
        delayed = monitor.status()
        assert not delayed["stale"] and not delayed["assets"][0]["synced"]
        assert delayed["assets"][0]["bid"] is None
        monkeypatch.setattr(live, "now", lambda: t + 6_000_000)
        stale = monitor.status()
        assert stale["stale"] and not stale["assets"][0]["synced"]
        assert stale["clock_ok"] is None
        assert stale["assets"][0]["bid"] is None and stale["assets"][0]["cvd"] is None
        monkeypatch.setattr(live, "now", lambda: t)
    finally:
        disconnect.set()
    gap = wait_for(monitor, lambda s: s["errors"])
    assert "pu/u" in gap["errors"][0]["error"]
    assert not gap["assets"][0]["synced"] and gap["assets"][0]["bid"] is None
    assert gap["assets"][0]["cvd"] == -2
    monitor.close()
    assert monitor.status()["state"] == "error" and monitor.status()["reason"] == "disk_limit"


def test_history_is_limited_to_this_monitor_and_latest_five(monitor, tmp_path, monkeypatch):
    async def shortened(root, symbols, seconds, *args, **kwargs):
        return await run(root, symbols, .01, *args, **kwargs)

    run = live.run
    monkeypatch.setattr(live, "run", shortened)
    monkeypatch.setattr(live, "ROUTES", {})
    completed = []
    for _ in range(6):
        monitor.preview(tmp_path, 30)
        monitor.start(tmp_path, 30)
        result = wait_for(monitor, lambda s: s["state"] == "stopped")
        assert result["reason"] == "duration" and "mensajes" in result["message"]
        completed.append(result["session"])
    assert len(set(completed)) == 6
    assert [s["session"] for s in result["history"]] == completed[:0:-1]
    assert Monitor().status()["history"] == []
