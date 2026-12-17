"""Inicio de distribución sin depuración, con un perfil aislado y sin Python en PATH."""
import ctypes
from ctypes import wintypes as win
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

import psutil

from .window import EXE, _close
from .windows import _owned, user


def open_default(exe, profile, env):
    # La acción predeterminada del Explorador no devuelve un identificador de proceso.
    exe = exe.resolve()
    parent = psutil.Process()
    previous = {p.pid for p in parent.children()}
    with patch.dict(os.environ, env, clear=True):
        os.startfile(exe, cwd=profile)
    end = time.monotonic()+10
    while time.monotonic() < end:
        for p in parent.children():
            try:
                if p.pid not in previous and Path(p.exe()).samefile(exe) and Path(p.cwd()).samefile(profile):
                    return p
            except psutil.NoSuchProcess:
                continue
        time.sleep(.05)
    raise AssertionError("No se identificó la instancia iniciada por el Explorador.")


def smoke(exe):
    from .agent import isolated
    with TemporaryDirectory(prefix="Ventana Quant Terminal ") as profile:
        isolated(Path(profile), welcome=True)
        env = os.environ.copy()
        for key in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"):
            env.pop(key, None)
        env["LOCALAPPDATA"] = profile
        env["PATH"] = os.pathsep.join([os.environ["SystemRoot"], os.environ["SystemRoot"] + r"\System32"])
        start = time.monotonic()
        app = open_default(exe, profile, env)
        try:
            while time.monotonic() - start < 20:
                assert app.is_running()
                windows = [h for h, cls, _ in _owned(app.pid) if cls.startswith("WindowsForms")]
                if windows and app.children():
                    break
                time.sleep(.1)
            else:
                raise AssertionError("No se encontró la ventana principal.")
            title = ctypes.create_unicode_buffer(64)
            user.GetWindowTextW(win.HWND(windows[0]), title, len(title))
            assert title.value == "Quant Terminal"
            elapsed = round(time.monotonic()-start, 2)
            print("Ventana nativa en", elapsed, "s")
            time.sleep(4)
            assert user.IsZoomed(win.HWND(windows[0]))
            assert not (Path(profile)/"QuantTerminal"/"inicio.log").exists()
            children = app.children(recursive=True)
            assert any(c.name().lower() == "msedgewebview2.exe" for c in children)
            assert not any("python" in c.name().lower() for c in children)
            for p in [app, *children]:
                try:
                    assert not any(c.status == psutil.CONN_LISTEN for c in p.net_connections(kind="tcp"))
                except psutil.NoSuchProcess:
                    pass
            ram = round(app.memory_info().rss/2**20, 1)
            print("Sin puertos TCP en escucha. Proceso principal", ram, "MiB")
        finally:
            if app.is_running():
                _close(app.pid)
                assert app.wait(timeout=20) == 0
        _, alive = psutil.wait_procs(children, timeout=10)
        assert not alive, alive
        print("Cierre normal. Ningún proceso hijo quedó activo.")
        return dict(start_seconds=elapsed, app_mib=ram, children=len(children), orphans=0)


if __name__ == "__main__":
    smoke(EXE)
