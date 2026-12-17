"""Ciclo nativo de la distribución en un perfil de QA. No toca otras ventanas ni procesos."""
import argparse
from contextlib import closing
import ctypes
from ctypes import wintypes as win
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time

import psutil

from quant_backtest import __version__
from quant_terminal.agent.journal import TradeJournal
from .agent import configure, isolated, open_agent, request, start, state, stop, tab, wait_seq
from .review import inspect, ready, wait_chart
from .window import launch, viewport
from .windows import _owned, user


def until(check, timeout=8):
    end = time.monotonic()+timeout
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(.08)
    raise AssertionError(f"No se cumplió {check.__name__} en {timeout} s")


def dispose_dialog(pid, main, confirm, title="Detener el agente y salir"):
    user.PostMessageW(win.HWND(main), 0x10, 0, 0)  # WM_CLOSE solo en nuestra instancia.
    def prompt():
        for handle, cls, _ in _owned(pid):
            if cls != "#32770":
                continue
            text = ctypes.create_unicode_buffer(128)
            user.GetWindowTextW(win.HWND(handle), text, len(text))
            if text.value == title:
                return handle
    dialog = until(prompt)
    controls = _owned(pid, dialog)
    code = 1 if confirm else 2
    button = next(h for h, cls, i in controls if cls == "Button" and i == code)
    user.PostMessageW(win.HWND(button), 0x00F5, 0, 0)  # BM_CLICK
    until(lambda: not user.IsWindow(win.HWND(dialog)))


def old_preferences(profile, exe):
    with launch(profile, exe) as p:
        ready(p)
        p.click("#bar [data-do=theme]")
        p.wait_for_selector("html[data-theme=light]")
        p.click("#bar [data-do=mode][data-value=advanced]")
        p.wait_for_selector("html[data-mode=advanced]")
        version = p.locator(".side-foot").inner_text()
        assert "0.25.0" in version or "0.26.0" in version


def progress(db, sid):
    with closing(sqlite3.connect(db)) as conn:
        return conn.execute("SELECT max(seq) FROM frames WHERE sid=?", (sid,)).fetchone()[0]


def no_children(children):
    _, alive = psutil.wait_procs(children, timeout=15)
    assert not alive, [(c.name(), c.pid) for c in alive]


def measure(proc):
    times = proc.cpu_times()
    return dict(wall=time.monotonic(), cpu=times.user+times.system, rss_mib=round(proc.memory_info().rss/2**20, 2))


def normal(profile, exe, db, legacy):
    with launch(profile, exe) as p:
        proc = psutil.Process(p.host_pid)
        assert Path(proc.exe()).samefile(exe)
        main = next(h for h, name, _ in _owned(proc.pid) if name.startswith("WindowsForms"))
        open_agent(p)
        if legacy:
            assert p.locator("html[data-mode=advanced][data-theme=light]").count() == 1
        assert __version__ in p.locator(".side-foot").inner_text()
        configure(p, model="logistic", speed=30, size=1, scenario="volatile")
        start(p)
        wait_seq(p, 30)
        s = state(p)
        sid = s["id"]
        assert not any("python" in c.name().lower() for c in proc.children(recursive=True))
        before = measure(proc)
        user.ShowWindow(win.HWND(main), 6)
        until(lambda: user.IsIconic(win.HWND(main)))
        initial = progress(db, sid)
        until(lambda: progress(db, sid) >= initial+180, timeout=22)
        final = progress(db, sid)
        assert user.IsIconic(win.HWND(main))
        after = measure(proc)
        user.ShowWindow(win.HWND(main), 9)
        until(lambda: not user.IsIconic(win.HWND(main)))
        wait_seq(p, final)
        assert state(p)["id"] == sid
        dispose_dialog(proc.pid, main, False)
        until(lambda: progress(db, sid) >= final+10)
        assert state(p)["state"] == "running"
        children = proc.children(recursive=True)
        dispose_dialog(proc.pid, main, True)
        assert proc.wait(timeout=15) == 0
    no_children(children)
    with closing(TradeJournal(db.parent)) as store:
        end = store.read(sid)
        assert end["state"] == "stopped" and not end["positions"] and not end["pending"]
        verified = store.verify(sid)
        assert verified["frames"] == end["seq"]+1
    return dict(first_seq=initial, last_seq=final, stopped_seq=end["seq"], closed=end["account"]["closed"],
                seconds=round(after["wall"]-before["wall"], 3), cpu=round(after["cpu"]-before["cpu"], 3),
                start_mib=before["rss_mib"], end_mib=after["rss_mib"], child_count=len(children),
                legacy_preferences=bool(legacy), orphans=0)


def interrupted(profile, exe, db, output):
    forced = False
    try:
        with launch(profile, exe) as p:
            open_agent(p)
            assert state(p)["state"] == "idle"
            start(p)
            wait_seq(p, 2)
            s = state(p)
            assert s["positions"]
            sid = s["id"]
            proc = psutil.Process(p.host_pid)
            assert Path(proc.exe()).samefile(exe) and Path(proc.cwd()).samefile(profile)
            children = proc.children(recursive=True)
            # Solo esta copia efímera de QA, lanzada sin datos ni directorio del usuario.
            proc.terminate()
            assert proc.wait(timeout=12) != 0
            forced = True
    except RuntimeError as exc:
        if not forced or not str(exc).startswith("Cierre con código "):
            raise
    assert forced
    no_children(children)
    with closing(TradeJournal(db.parent)) as store:
        last = store.read(sid)
        previous = store.verify(sid)
        assert last["state"] == "running" and last["positions"]
        assert previous["frames"] == last["seq"]+1
    with launch(profile, exe) as p:
        viewport(p, 1366, 768)
        open_agent(p)
        assert state(p)["state"] == "idle"
        assert request(p, "sessions")["data"][0]["interrupted"]
        tab(p, "sessions")
        p.click(f"[data-do=agentOpen][data-value='{sid}']")
        wait_chart(p, "aiCurve0")
        assert "Interrumpida" in p.locator("#agentStatus").inner_text()
        assert not p.locator("#agentStart").count()
        tab(p, "positions")
        assert p.locator(".ai-positions section").count() == len(last["positions"])
        assert "Último corte guardado" in p.locator(".ai-positions").inner_text()
        inspect(p, "interrumpida", output)
        p.click("[data-do=agentReturn]")
        p.wait_for_selector("#agentStart")
        start(p)
        fresh = state(p)
        assert fresh["id"] != sid and fresh["seq"] == 0
        assert fresh["account"]["equity"] == 10000 and not fresh["positions"] and not fresh["trades"]
        stop(p)
        assert request(p, "verify", id=sid)["data"] == previous
        assert len(request(p, "sessions")["data"]) == 3
    with closing(TradeJournal(db.parent)) as store:
        assert previous == store.verify(sid) and last == store.read(sid)
    return dict(frames=previous["frames"], frozen=len(last["positions"]), sessions=3, duplicates=0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--legacy", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="Ventana Agente QA ") as directory:
        profile = Path(directory)
        db = isolated(profile)
        if args.legacy:
            old_preferences(profile, args.legacy)
        stats = normal(profile, args.exe, db, args.legacy)
        print("Minimización, cancelación y cierre", stats, flush=True)
        recovery = interrupted(profile, args.exe, db, args.output)
        print("Interrupción, lectura y aislamiento", recovery, flush=True)
        (args.output/"ventana.json").write_text(json.dumps(
            dict(normal=stats, recovery=recovery), indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
