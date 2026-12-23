"""Prueba de corte de un EXE propio en un perfil desechable y sin históricos."""
import argparse
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import psutil

from quant_terminal.discovery.journal import Journal, ids, location
from quant_terminal.discovery.lab import report
from .agent import isolated
from .agent_window import dispose_dialog
from .windows import _owned
from .lab_window import journal_folder, prepare, request, synthetic, tab
from .night import click
from .window import LOCAL, launch


def interrupt(p, root, exe):
    host = psutil.Process(p.host_pid)
    assert Path(host.exe()).samefile(exe)
    sid, = ids(root)
    deadline = monotonic() + 180
    while monotonic() < deadline:
        log = Journal.load(root, sid)
        assert log.meta["config"]["source"] == "synthetic" and log.meta["config"]["trials"] == 15
        charged = sum(e["size"] for e in log.events if e["kind"] == "charge")
        done = [e for e in log.events if e["kind"] == "finished"]
        if charged > len(done) and done:
            children = host.children(recursive=True)
            workers = [c for c in children if c.is_running() and c.name().lower() == "quantterminal.exe"]
            assert len(workers) == 1
            # Se corta solo el host recién iniciado con el perfil temporal propio.
            host.kill()
            host.wait(timeout=20)
            print("Interrupción", charged, "cargos,", len(done), "resultados", flush=True)
            return sid, charged, done, children
        sleep(.04)
    raise AssertionError("No se encontró un cargo pendiente de resultado.")


def check(exe, journal_parent=None):
    folder = location(LOCAL/"qa-034"/("cut-"+uuid4().hex[:10]))
    profile = folder/"profile"
    isolated(profile)
    root = journal_folder(profile, journal_parent)
    print(folder, flush=True)
    errors = []
    killed = False
    try:
        with launch(profile, exe, research=True, missing=True) as page:
            prepare(page, folder, {}, errors, exe)
            synthetic(page)
            sid, charged, done, children = interrupt(page, root, exe)
            killed = True
    except RuntimeError as exc:
        if not killed or not str(exc).startswith("Cierre con código "):
            raise
    assert killed
    _, alive = psutil.wait_procs(children, timeout=30)
    assert not alive, alive
    stored = Journal.load(root, sid, True)
    prior = sum(e["size"] for e in stored.events if e["kind"] == "charge")
    assert prior >= charged
    with launch(profile, exe, research=True, missing=True) as page:
        prepare(page, folder, {}, errors, exe)
        tab(page, "history")
        page.wait_for_selector("[data-do=rlResume]")
        record, = request(page, "history")
        assert record["state"] == "interrupted" and record["trials"] == prior, record
        click(page, "rlResume", sid)
        page.wait_for_selector("[data-do=rlReport]", timeout=620000)
        state = request(page, "status")
        assert state["state"] == "completed" and prior < state["trials"] <= 15, state
        log = Journal.load(root, sid, True)
        assert log.events[:len(stored.events)] == stored.events
        assert all(log.slots[e["key"]] == e for e in done)
        keys = [e["key"] for e in log.events if e["kind"] == "finished"]
        assert len(set(keys)) == len(keys) == state["done"]
        assert state["trials"] == sum(e["size"] for e in log.events if e["kind"] == "charge")
        assert report.verify(root/state["package"])["hash"] == log.result_hash
        assert not errors, errors
        print("Reanudada", state["trials"], "cargos,", len(keys), "resultados únicos, ZIP válido", flush=True)
        tab(page, "start")
        synthetic(page)
        click(page, "rlCancel")
        click(page, "rlCancelYes")
        page.wait_for_selector("[data-do=rlReport]", timeout=90000)
        state = request(page, "status")
        assert state["id"] != sid and state["state"] == "cancelled" and state["source"] == "synthetic", state
        assert report.verify(root/state["package"])["full"] is False
        assert len(ids(root)) == 2
        print("Cancelación normal", flush=True)
        tab(page, "start")
        synthetic(page)
        host = psutil.Process(page.host_pid)
        current = request(page, "status")
        assert current["source"] == "synthetic" and current["active"]
        main = next(h for h, name, _ in _owned(host.pid) if name.startswith("WindowsForms"))
        dispose_dialog(host.pid, main, False, "Guardar y cerrar Research Lab")
        assert request(page, "status")["active"]
        remaining = host.children(recursive=True)
        dispose_dialog(host.pid, main, True, "Guardar y cerrar Research Lab")
        assert host.wait(timeout=60) == 0
    assert not psutil.wait_procs(remaining, timeout=30)[1]
    assert Journal.load(root, current["id"], True).events[-1]["kind"] == "paused"
    assert len(ids(root)) == 3 and not errors, errors
    print("Cierre activo con guardado y sin procesos huérfanos", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--journal-parent", type=Path)
    args = parser.parse_args()
    check(args.exe.resolve(strict=True), args.journal_parent)
