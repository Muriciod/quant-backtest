"""Abrir nuestra ventana Windows con un perfil temporal y conectar Playwright solo durante QA."""
import ctypes
import json
import os
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

import psutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "dist" / "QuantTerminal" / "QuantTerminal.exe"
LOCAL = Path(os.environ["LOCALAPPDATA"]) / "QuantBacktest"


def _close(pid):
    user32 = ctypes.windll.user32
    pids = {pid} | {p.pid for p in psutil.Process(pid).children() if p.name().lower() == "python.exe"}

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def check(hwnd, _):
        process_id = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(process_id))
        if process_id.value in pids and user32.IsWindowVisible(ctypes.c_void_p(hwnd)):
            user32.PostMessageW(ctypes.c_void_p(hwnd), 0x0010, 0, 0)  # WM_CLOSE
        return True

    user32.EnumWindows(check, 0)


def viewport(page, width, height, scale=1):
    session = page.context.new_cdp_session(page)
    session.send("Emulation.setDeviceMetricsOverride", {
        "width": round(width / scale), "height": round(height / scale),
        "deviceScaleFactor": scale, "mobile": False,
    })
    page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    return session


@contextmanager
def launch(profile, exe=None, fixture=False, alpha=False, missing=False, research=False):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    profile = Path(profile).resolve()
    profile.mkdir(exist_ok=True, parents=True)
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env.pop("VIRTUAL_ENV", None)
    env["LOCALAPPDATA"] = str(profile)
    if missing:
        # Perfil del proceso hijo sin el inventario histórico. No se mueven ni renombran los originales.
        home = profile.parent / "usuario"
        for role in ("Roaming", "Local"):
            (home / "AppData" / role).mkdir(exist_ok=True, parents=True)
        env["USERPROFILE"] = str(home)
        env["APPDATA"] = str(home / "AppData" / "Roaming")
    env["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (
        f"--remote-debugging-address=127.0.0.1 --remote-debugging-port={port} --disable-background-networking"
    )
    if exe:
        env["PATH"] = os.pathsep.join([os.environ["SystemRoot"], os.environ["SystemRoot"] + r"\System32"])
        command = [str(Path(exe).resolve())]
    else:
        env["PYTHONPATH"] = os.pathsep.join([str(ROOT), str(ROOT / "src")])
        command = [sys.executable, str(ROOT / "qa" / "fake_live.py")] if fixture else [
            sys.executable, "-m", "quant_terminal"]
    if alpha:
        command.append("--alpha")
    if research:
        command.append("--research")
    with (profile / "run.log").open("w", encoding="utf8") as log, sync_playwright() as pw:
        start = time.monotonic()
        proc = subprocess.Popen(command, env=env, cwd=profile, stdout=log, stderr=log)
        try:
            url = f"http://127.0.0.1:{port}"
            while proc.poll() is None and time.monotonic() - start < (100 if research else 25):
                failure = profile / "QuantTerminal" / "inicio.log"
                if failure.exists() and failure.stat().st_mtime >= time.time() - (time.monotonic() - start):
                    raise RuntimeError(failure.read_text(encoding="utf8"))
                try:
                    with urlopen(url + "/json/list", timeout=.3) as r:
                        if any(t.get("type") == "page" for t in json.load(r)):
                            break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError(f"No apareció la ventana. Salida {proc.poll()}. Ver {profile / 'run.log'}")
            browser = pw.chromium.connect_over_cdp(url, timeout=45000 if research else 10000)
            page = browser.contexts[0].pages[0]
            page.host_pid = proc.pid
            page.set_default_timeout(15000)
            page.on("pageerror", lambda x: print("JS", x, flush=True))
            page.on("console", lambda m: print(m.type, m.text[:300], flush=True) if m.type == "error" else None)
            try:
                page.wait_for_function("window.pywebview?.api?.request && document.title === 'Quant Terminal'",
                                       timeout=30000 if research else 5000)
            except Exception:
                print([(p.url[:100], p.title()) for p in browser.contexts[0].pages])
                print(page.evaluate("({html:document.documentElement.outerHTML.slice(0,300),api:typeof window.pywebview, methods:Object.keys(window.pywebview?.api||{})})"))
                print(proc.pid, [(p.pid, p.name()) for p in psutil.Process(proc.pid).children()])
                raise
            print(f"Ventana {proc.pid} en {time.monotonic()-start:.2f} s desde {command[0]}", flush=True)
            yield page
        finally:
            if proc.poll() is None:
                _close(proc.pid)
            try:
                proc.wait(timeout=18)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=10)
                raise
            if proc.returncode:
                raise RuntimeError(f"Cierre con código {proc.returncode}")


if __name__ == "__main__":
    with launch(ROOT / "build/qa-window", EXE if "--exe" in sys.argv else None) as window:
        window.wait_for_selector("main[data-ready=true]", timeout=7000, state="attached")
        print(window.evaluate("({w:innerWidth,h:innerHeight,state:document.readyState})"))
        window.screenshot(path=ROOT / "build" / "boot.png")
