"""Inicio de distribución sin depuración, con un perfil aislado y sin Python en PATH."""
import ctypes
from ctypes import wintypes as win
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

import psutil

from .window import EXE, _close
from .windows import _owned, user


def smoke(exe):
    with TemporaryDirectory(prefix="Ventana Quant Terminal ") as profile:
        env = os.environ.copy()
        for key in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"):
            env.pop(key, None)
        env["LOCALAPPDATA"] = profile
        env["PATH"] = os.pathsep.join([os.environ["SystemRoot"], os.environ["SystemRoot"] + r"\System32"])
        start = time.monotonic()
        process = subprocess.Popen([str(exe.resolve())], cwd=profile, env=env)
        app = psutil.Process(process.pid)
        try:
            while time.monotonic() - start < 20:
                assert process.poll() is None
                windows = [h for h, cls, _ in _owned(process.pid) if cls.startswith("WindowsForms")]
                if windows and app.children():
                    break
                time.sleep(.1)
            else:
                raise AssertionError("No se encontró la ventana principal.")
            title = ctypes.create_unicode_buffer(64)
            user.GetWindowTextW(win.HWND(windows[0]), title, len(title))
            assert title.value == "Quant Terminal"
            print("Ventana nativa en", round(time.monotonic()-start, 2), "s")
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
            print("Sin puertos TCP en escucha. Proceso principal", round(app.memory_info().rss/2**20, 1), "MiB")
        finally:
            if process.poll() is None:
                _close(process.pid)
                process.wait(timeout=20)
        assert process.returncode == 0
        _, alive = psutil.wait_procs(children, timeout=10)
        assert not alive, alive
        print("Cierre normal. Ningún proceso hijo quedó activo.")


if __name__ == "__main__":
    smoke(EXE)
