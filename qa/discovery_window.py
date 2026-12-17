"""Ciclo de vida del ZIP de Discovery Lab. Únicamente perfiles y precios sintéticos."""
import argparse
from contextlib import contextmanager
from ctypes import wintypes as win
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

import psutil

from quant_backtest import __version__
from quant_terminal.build import check_bundle
from quant_terminal.discovery.journal import Journal
from quant_terminal.discovery.status import snapshot
from .agent import close, isolated, state as agent_state
from .agent_window import dispose_dialog, no_children, until
from .discovery import open_lab, request, tab, wait_state
from .native import smoke
from .portable import extract
from .review import inspect, stability
from .window import ROOT, launch, viewport
from .windows import _owned, user

TITLE = "Pausar la investigación y salir"


@contextmanager
def desktop(profile, exe):
    with launch(profile, exe) as p:
        app = psutil.Process(p.host_pid)
        assert Path(app.exe()).samefile(exe) and Path(app.cwd()).samefile(profile)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        open_lab(p)
        viewport(p, 1366, 768)
        assert __version__ in p.locator(".side-foot").inner_text()
        assert request(p, "status") == {"state": "idle"} and agent_state(p)["state"] == "idle"
        try:
            yield p, app
            assert not errors, errors
        except Exception:
            if app.is_running():
                s = request(p, "status")
                if s["state"] in ("running", "pausing"):
                    request(p, "cancel", id=s["id"])
                    until(lambda: not request(p, "status")["workers"])
            raise


def progress(p, minimum=0):
    p.wait_for_function("""n => {
      const r = document.querySelector('#dlRun')?.dataset;
      return r && (r.state === 'running' && Number(r.done) > n ||
          ['failed', 'limited', 'cancelled', 'completed'].includes(r.state));
    }""", arg=minimum, timeout=30000)
    s = request(p, "status")
    assert s["state"] == "running" and s["done"] > minimum, (s["state"], s["error"])
    return s


def workers(app, exe, s):
    children = app.children(recursive=True)
    assert not any("python" in p.name().lower() for p in children)
    group = [p for p in children if p.pid in s["workers"]]
    assert len(group) == len(s["workers"]) == s["budget"]["workers"]
    for p in [app, *group]:
        assert Path(p.exe()).samefile(exe)
        assert not p.net_connections(kind="inet")
    return children


def reopen(p, sid, expected):
    p.click("[data-do=dlHistory]")
    p.click(f'#dlHistory [data-value="{sid}"]')
    p.wait_for_selector(f'#dlRun[data-state="{expected}"]')
    s = request(p, "verify", id=sid)
    assert s["state"] == expected and not s["workers"]
    return s


def saved(logs, sid):
    log = Journal.load(logs, sid, verify=True)
    jobs = [e["key"] for e in log.events if e["kind"] == "finished"]
    assert len(jobs) == len(set(jobs))
    return snapshot(log), {key: log.slots[key]["sha"] for key in jobs}


def quit_while_running(profile, exe):
    with desktop(profile, exe) as (p, app):
        for value in ("NEAR", "AVAX", "LINK", "tree", "relative", "structure"):
            p.click(f'[data-do=dlPick][data-value="{value}"]')
        p.fill("#dlTrials", "24")
        p.fill("#dlSeconds", "240")
        p.fill("#dlSeed", "2721")
        p.click("#dlStart:enabled")
        first = progress(p)
        assert len(first["config"]["assets"]) == 5 and first["total"] == 75
        children = workers(app, exe, first)
        main = next(h for h, name, _ in _owned(app.pid) if name.startswith("WindowsForms"))
        dispose_dialog(app.pid, main, False, TITLE)
        assert request(p, "status")["state"] == "running"
        user.ShowWindow(win.HWND(main), 6)
        until(lambda: user.IsIconic(win.HWND(main)))
        before = request(p, "status")["done"]
        after = until(lambda: request(p, "status")["done"] > before)
        user.ShowWindow(win.HWND(main), 3)
        until(lambda: user.IsZoomed(win.HWND(main)))
        latencies = []
        for name in ("stats", "explorer", "summary"):
            start = time.perf_counter()
            tab(p, name)
            stability(p)
            latencies.append(round((time.perf_counter()-start)*1000))
        dispose_dialog(app.pid, main, True, TITLE)
        assert app.wait(timeout=15) == 0
    no_children(children)
    return first["id"], dict(processes=len(first["workers"]), children=len(children), minimized=after,
                             tab_ms=latencies, orphans=0)


def force_interruption(profile, exe, sid):
    forced = False
    try:
        with desktop(profile, exe) as (p, app):
            previous = reopen(p, sid, "paused")
            p.click("#dlResume")
            live = progress(p, previous["done"])
            children = workers(app, exe, live)
            # Verificar los procesos puede llevar más que el ensayo observado.
            baseline = request(p, "status")["done"]

            def next_dispatch():
                state = request(p, "status")
                assert state["id"] == sid and state["state"] == "running"
                if state["done"] > baseline and state["pending"]:
                    return state

            live = until(next_dispatch)
            # Solo el padre verificado de esta instancia temporal. Sus hijos deben salir solos.
            app.terminate()
            assert app.wait(timeout=12) != 0
            forced = True
    except RuntimeError as exc:
        if not forced or not str(exc).startswith("Cierre con código "):
            raise
    assert forced
    no_children(children)
    return live["done"]


def report(s):
    return {k: s[k] for k in ("done", "trained", "candidates", "abandoned", "bytes", "usage",
                               "result_hash", "match")}


def finish_and_repeat(p, app, exe, sid, output):
    end = reopen(p, sid, "interrupted")
    assert end["abandoned"] and end["done"] < end["total"] and end["usage"]["ram"] == 0
    inspect(p, "interrumpida", output)
    p.click("#dlResume")
    run = wait_state(p, "completed")
    assert run["id"] == sid and run["total"] == run["done"] == 75
    assert run["usage"]["seconds"] > end["usage"]["seconds"]
    assert run["usage"]["peak"] < run["budget"]["ram"] and not run["workers"]
    p.click("[data-do=dlRepeat]")
    p.click("[data-do=dlReplicate]")
    wait_state(p, "running")
    live = progress(p)
    assert live["parent"] == sid and live["id"] != sid
    workers(app, exe, live)
    replica = wait_state(p, "completed")
    assert replica["match"] and replica["result_hash"] == run["result_hash"]
    assert request(p, "verify", id=sid)["result_hash"] == run["result_hash"]
    assert agent_state(p)["state"] == "idle"
    return run, replica


def cancel(p, app, exe):
    p.click("[data-do=dlNew]")
    p.select_option("#dlProfile", "saving")
    p.select_option("#dlTarget", "cost")
    p.click("#dlStart")
    live = progress(p)
    workers(app, exe, live)
    assert len(live["workers"]) == 1
    assert psutil.Process(live["workers"][0]).nice() == psutil.BELOW_NORMAL_PRIORITY_CLASS
    p.click("[data-do=dlCancel]")
    p.click("[data-do=dlStop]")
    end = wait_state(p, "cancelled")
    assert 0 < end["done"] < end["total"] and not end["workers"]
    assert not p.locator("#dlResume").count()
    return end


def regression(p):
    p.click("[data-do=dlNew]")
    p.select_option("#dlTarget", "return")
    p.select_option("#dlInterval", "15m")
    p.click("[data-do=dlPick][data-value=relative]")
    p.fill("#dlTrials", "4")
    p.click("#dlStart")
    wait_state(p, "running")
    run = wait_state(p, "completed")
    assert run["config"]["models"] == ["ridge"] and run["done"] == 15
    assert run["trained"] == 24 and run["cash"] == 3
    p.click("[data-do=dlInspect][data-value=e0]")
    p.click("#dlWhy")
    assert "Ninguna de las 4 reglas" in p.locator("dialog").inner_text()
    close(p)
    assert not p.locator(".dl-importance, #dlEquity").count()
    p.click("#dlBack")
    return run


def known_signal(p):
    p.click("[data-do=dlNew]")
    p.select_option("#dlScenario", "signal")
    p.fill("#dlSeed", "26998")
    p.click("#dlStart")
    wait_state(p, "running")
    s = wait_state(p, "completed")
    assert s["candidates"] > 0
    tab(p, "explorer")
    p.select_option("#dlStage", "external")
    p.select_option("#dlFilter", "candidate")
    assert p.locator("#dlRows tr").count() == s["candidates"]
    p.locator("#dlRows [data-do=dlInspect]").first.click()
    p.wait_for_selector(".dl-importance")
    sub = p.locator(".dl-run-sub").inner_text()
    assert "Pendiente de evaluación independiente" in sub and "Datos sintéticos" in sub
    p.click("#dlWhy")
    assert "bloqueada" in p.locator("dialog").inner_text()
    close(p)
    assert agent_state(p)["state"] == "idle"
    p.click("#dlBack")
    return s


def exercise(archive, output):
    stats = {}
    with TemporaryDirectory(prefix="Laboratorio de investigación ü ") as temp:
        root = Path(temp)
        exe = extract(archive, root)
        check_bundle(exe.parent)
        profile = root/"Perfil de prueba"
        logs = profile/"QuantTerminal/discovery"
        isolated(profile)
        stats["native"] = smoke(exe)
        sid, stats["lifecycle"] = quit_while_running(profile, exe)
        paused, hashes = saved(logs, sid)
        assert paused["state"] == "paused" and 0 < paused["done"] < paused["total"]
        stats["paused"] = report(paused)
        print("Pausa al salir", paused["done"], stats["lifecycle"], flush=True)
        done = force_interruption(profile, exe, sid)
        broken, more = saved(logs, sid)
        assert broken["done"] >= done and broken["state"] == "interrupted"
        assert hashes.items() <= more.items()
        stats["interrupted"] = report(broken)
        print("Interrupción", done, "último registro íntegro", broken["done"], flush=True)
        with desktop(profile, exe) as (p, app):
            run, replica = finish_and_repeat(p, app, exe, sid, output)
            pilot = json.loads((ROOT/"results/discovery-0.27.0/summary.json").read_text(encoding="utf8"))
            assert run["versions"] == pilot["packages"] and run["protocol"] == pilot["protocol"]
            _, all_hashes = saved(logs, sid)
            _, copied = saved(logs, replica["id"])
            assert more.items() <= all_hashes.items() and all_hashes == copied
            stats["completed"], stats["replica"] = report(run), report(replica)
            print("Recuperación y réplica", stats["completed"], flush=True)
            stats["cancelled"] = report(cancel(p, app, exe))
            stats["regression"] = report(regression(p))
            stats["known_signal"] = report(known_signal(p))
            p.click("[data-do=dlHistory]")
            p.wait_for_selector("#dlHistory")
            assert p.locator("#dlHistory tbody tr").count() == 5
            info = inspect(p, "historial", output)
            assert not (info["long"] or info["missing"] or info["clipped"])
            children = app.children(recursive=True)
            assert not any(c.name() == exe.name for c in children)
        no_children(children)
        assert len(list(logs.glob("?"*32+".sqlite3"))) == 5
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    stats = exercise(args.zip.resolve(), args.output)
    (args.output/"lifecycle.json").write_text(json.dumps(stats, indent=2), encoding="utf8")
    print("Apertura, pausa, recuperación, réplica, cancelación y cuatro modelos verificados.")


if __name__ == "__main__":
    main()
