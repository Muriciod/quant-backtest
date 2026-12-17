"""QA del ZIP en Windows. Solo ejercicios ficticios en copias y perfiles desechables."""
import argparse
from contextlib import contextmanager
import ctypes
from ctypes import wintypes as win
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from quant_terminal.build import check_bundle, check_futures
from .agent import close, isolated, state as agent_state
from .agent_window import dispose_dialog, no_children, until
from .discovery import request, wait_state
from .discovery_window import (TITLE, desktop, force_interruption, progress, reopen, report,
                               saved, workers)
from .native import open_default, smoke
from .portable import extract
from .review import go, inspect, ready, wait_chart
from .window import launch
from .windows import _owned, user


def start(p):
    p.click("[data-do=dlMarket][data-value=futures]")
    p.wait_for_selector("#fpSetup")
    for asset in ("NEAR", "AVAX", "LINK"):
        p.click(f"[data-do=fpAsset][data-value={asset}]")
    p.select_option("#fpProfile", "saving")
    p.fill("#fpSeed", "28003")
    p.click("#fpTrial:enabled")
    s = progress(p)
    assert len(s["config"]["assets"]) == 5 and s["total"] == 51 and not s["rows"]
    assert s["config"]["source"] == "perpetual" and s["config"]["seed"] == 28003
    return s


def exit_during_search(profile, exe, output):
    with desktop(profile, exe) as (p, app):
        first = start(p)
        children = workers(app, exe, first)
        main = next(h for h, name, _ in _owned(app.pid) if name.startswith("WindowsForms"))
        assert not p.locator("#fpVerdict, #fpPrice, #fpEquity").count()
        check = inspect(p, "calculando", output)
        assert not check["long"] and not check["missing"] and not check["clipped"]
        t = perf_counter()
        p.click("[data-do=fpHelp]")
        p.wait_for_selector("dialog[open]")
        ms = round((perf_counter()-t)*1000)
        close(p)
        dispose_dialog(app.pid, main, False, TITLE)
        assert request(p, "status")["state"] == "running"
        user.ShowWindow(win.HWND(main), 6)
        until(lambda: user.IsIconic(win.HWND(main)))
        before = request(p, "status")["done"]
        until(lambda: request(p, "status")["done"] > before)
        after = request(p, "status")["done"]
        user.ShowWindow(win.HWND(main), 3)
        until(lambda: user.IsZoomed(win.HWND(main)))
        dispose_dialog(app.pid, main, True, TITLE)
        assert app.wait(timeout=15) == 0
    no_children(children)
    return first["id"], dict(minimized=[before, after], help_ms=ms, children=len(children), orphans=0)


def complete(p, app, exe, sid, output):
    stop = reopen(p, sid, "interrupted")
    assert stop["abandoned"] and not stop["rows"] and stop["done"] < 51
    inspect(p, "recuperacion", output)
    p.click("#dlResume")
    run = wait_state(p, "completed")
    assert run["id"] == sid and run["done"] == 51 and run["usage"]["seconds"] > stop["usage"]["seconds"]
    assert run["usage"]["cpu"] >= stop["usage"]["cpu"] and run["usage"]["peak"] < run["budget"]["ram"]
    assert not run["workers"] and len(run["rows"]) == len({r["key"] for r in run["rows"]}) == 51
    p.click("[data-do=dlRepeat]")
    p.click("[data-do=dlReplicate]")
    wait_state(p, "running")
    second = progress(p)
    assert second["parent"] == sid and second["id"] != sid
    workers(app, exe, second)
    replica = wait_state(p, "completed")
    assert replica["match"] and replica["result_hash"] == run["result_hash"]
    assert request(p, "verify", id=sid)["result_hash"] == run["result_hash"]
    assert agent_state(p)["state"] == "idle"
    wait_chart(p, "fpEquity")
    inspect(p, "replica", output)
    return run, replica


def cancel(p, app, exe):
    p.click("[data-do=fpNew]")
    p.select_option("#fpProfile", "balanced")
    p.select_option("#fpScenario", "common")
    p.click("#fpTrial")
    live = progress(p)
    children = workers(app, exe, live)
    p.click("[data-do=dlCancel]")
    p.click("[data-do=dlStop]")
    s = wait_state(p, "cancelled")
    assert 0 < s["done"] < 51 and not s["workers"] and not s["rows"]
    assert not p.locator("#dlResume, #fpEquity, [data-do=dlExport]").count()
    no_children([proc for proc in children if proc.pid in live["workers"]])
    return s


@contextmanager
def isolated_home(profile):
    # WebView2 requiere el perfil real o USERPROFILE ausente. Path.home usa el par HOME de prueba.
    with patch.dict(os.environ, HOMEDRIVE=profile.drive, HOMEPATH=str(profile)[2:]):
        os.environ.pop("USERPROFILE", None)
        assert Path.home() == profile
        yield


def offline(profile, exe, output):
    with isolated_home(profile), launch(profile, exe) as p:
        ready(p)
        p.context.set_offline(True)
        dimensions = p.evaluate("({w:screen.width,h:screen.height,dpr:devicePixelRatio,width:innerWidth,height:innerHeight})")
        errors = []
        p.on("pageerror", lambda message: errors.append(str(message)))
        assert "0.28.0" in p.locator(".side-foot").inner_text()
        p.click("[data-do=demoMarket]")
        wait_chart(p, "candles")
        for page in ("agent", "flow", "lab", "research", "data", "live", "settings", "discovery"):
            go(p, page)
            ready(p)
            p.wait_for_selector("main h1")
            if page == "lab":
                p.click("#runDemo")
                wait_chart(p, "curve")
                assert "-362,45" in p.locator("#labOutput").inner_text()
            if page == "settings":
                p.click("[data-doc='quant-terminal-user-guide.md']")
                p.wait_for_selector(".prose")
                assert "Reproducir estudio registrado" in p.locator(".prose").inner_text()
                close(p)
        p.click("[data-do=dlMarket][data-value=futures]")
        assert p.locator("#fpReplay").is_disabled()
        inspect(p, "sin-originales", output)
        p.click("#fpStudy")
        wait_chart(p, "fpEquity")
        assert request(p, "history")["total"] == 0
        assert not errors, errors
        p.click("[data-do=fpNew]")
        p.click("#fpTrial")
        result = wait_state(p, "completed")
        assert result["config"]["source"] == "perpetual" and result["done"] == 51
        return dict(dimensions=dimensions, trial=report(result))


def damaged_copy(profile, exe):
    # Se altera únicamente el informe de la extracción efímera, después de toda la QA.
    path = exe.parent/"_internal/results/discovery-0.28.0/summary.json"
    assert path.resolve().is_relative_to(profile.parent.resolve()) and path.stat().st_nlink == 1
    path.write_bytes(b"{}")
    with desktop(profile, exe) as (p, _):
        p.click("[data-do=dlMarket][data-value=futures]")
        p.click("#fpStudy")
        p.wait_for_function("document.querySelector('#toast')?.innerText.includes('Cambió el informe')")
        assert request(p, "status")["state"] == "idle" and not p.locator("#fpVerdict").count()
        assert p.is_enabled("#fpTrial")


def damaged_recipe(profile, exe):
    path = exe.parent/"_internal/quant_terminal/discovery/futures/recipe.json"
    assert path.resolve().is_relative_to(profile.parent.resolve()) and path.stat().st_nlink == 1
    path.write_bytes(b"{}")
    app = open_default(exe, profile, dict(os.environ, LOCALAPPDATA=str(profile)))
    try:
        dialog = until(lambda: next((h for h,cls,_ in _owned(app.pid) if cls == "#32770"), None), 15)
        title = ctypes.create_unicode_buffer(128)
        user.GetWindowTextW(win.HWND(dialog), title, len(title))
        user.PostMessageW(win.HWND(dialog), 0x10, 0, 0)
        assert app.wait(timeout=15) != 0
        assert title.value == "Quant Terminal", title.value
        assert "La receta de ASD-02 cambió" in (profile/"QuantTerminal/inicio.log").read_text(encoding="utf8")
    finally:
        if app.is_running():
            app.kill()
            app.wait(timeout=10)


def exercise(archive, output):
    with TemporaryDirectory(prefix="Prueba de futuros á ") as temp:
        root = Path(temp).resolve()
        exe = extract(archive, root)
        check_bundle(exe.parent)
        check_futures(exe.parent)
        distributed = archive.parent/"QuantTerminal"
        files = {p.relative_to(exe.parent) for p in exe.parent.rglob("*") if p.is_file()}
        assert files == {p.relative_to(distributed) for p in distributed.rglob("*") if p.is_file()}
        for file in files:
            assert sha256((exe.parent/file).read_bytes()).digest() == sha256((distributed/file).read_bytes()).digest()
        profile = root/"Perfil aislado"
        logs = profile/"QuantTerminal/discovery"
        isolated(profile)
        stats = dict(files=len(files), native=smoke(exe))
        sid, stats["lifecycle"] = exit_during_search(profile, exe, output)
        paused, hashes = saved(logs, sid)
        assert paused["state"] == "paused" and 0 < paused["done"] < 51
        stats["paused"] = report(paused)
        print("Pausa al salir", paused["done"], stats["lifecycle"], flush=True)
        done = force_interruption(profile, exe, sid)
        broken, more = saved(logs, sid)
        assert broken["done"] >= done and broken["state"] == "interrupted" and hashes.items() <= more.items()
        stats["interrupted"] = report(broken)
        print("Interrupción", done, "último registro íntegro", broken["done"], flush=True)
        with desktop(profile, exe) as (p, app):
            run, replica = complete(p, app, exe, sid, output)
            _, all_hashes = saved(logs, sid)
            _, copies = saved(logs, replica["id"])
            assert more.items() <= all_hashes.items() and all_hashes == copies and len(copies) == 51
            stats.update(completed=report(run), replica=report(replica), cancelled=report(cancel(p, app, exe)))
            assert request(p, "history")["total"] == 3
        print("Réplica sintética verificada", stats["completed"]["result_hash"], flush=True)
        empty = root/"Sin datos"
        isolated(empty)
        stats["offline"] = offline(empty, exe, output)
        damaged_copy(profile, exe)
        stats["damaged_report_blocked"] = True
        damaged_recipe(profile, exe)
        stats["damaged_recipe_blocked"] = True
        return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=False, parents=True)
    stats = exercise(args.archive.resolve(), output)
    (output/"results.json").write_text(json.dumps(stats, indent=2), encoding="utf8")
    print("ZIP y ciclo de vida verificados", stats["files"], "archivos", stats["offline"]["dimensions"])


if __name__ == "__main__":
    main()
