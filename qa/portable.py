"""Confirma que el ZIP funciona fuera del proyecto, sin Python y sin capturas reales."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def extract(source, root):
    hash_file = source.with_suffix(".zip.sha256")
    with source.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != hash_file.read_text().split()[0]:
            raise ValueError("SHA-256 del ZIP incorrecto.")
        stream.seek(0)
        with ZipFile(stream) as z:
            paths = set()
            for name in z.namelist():
                parts = name.split("/")
                if (parts[0] != "QuantTerminal" or len(parts) < 2 or "\\" in name or ":" in name
                        or any(not p or p.rstrip(". ") != p for p in parts) or name.casefold() in paths):
                    raise ValueError("El ZIP contiene una ruta inesperada.")
                paths.add(name.casefold())
            if z.testzip() is not None or "quantterminal/quantterminal.exe" not in paths:
                raise ValueError("Archivo dañado o sin ejecutable.")
            (root/"QuantTerminal").mkdir()
            z.extractall(root)
    return root/"QuantTerminal/QuantTerminal.exe"


def verify_portable(source):
    from .agent import close, configure, open_agent, start, state, stop, tab, wait_seq
    from .review import go, ready, wait_chart
    from .window import LOCAL, ROOT, launch
    from .windows import resize, select_folder

    with TemporaryDirectory(prefix="Quant Terminal sin desarrollo ") as folder:
        root = Path(folder)
        exe = extract(source, root)
        profile = root / "Perfil personal"
        config = profile / "QuantTerminal/preferences.json"
        with launch(profile, exe) as p:
            ready(p)
            p.wait_for_selector("dialog.welcome")
            assert not config.exists()
            p.click("[data-do=welcomeAsset][data-value=LINK]")
            p.click("[data-do=finishWelcome][data-value=lab]")
            p.click("#runDemo")
            wait_chart(p, "curve")
            assert "-362,45" in p.locator("#labOutput").inner_text()
            open_agent(p)
            configure(p, speed=30, scenario="volatile", model="logistic")
            start(p)
            wait_seq(p, 60)
            stop(p)
            session = state(p)
            assert session["account"]["closed"] > 0
            print("Agente sin proyecto, cierres", session["account"]["closed"], flush=True)
            go(p, "home")
            p.wait_for_selector("#homeChart .empty")
            assert p.locator(".watch-item").count() == 4
            p.click("#homeChart [data-do=demoMarket]")
            wait_chart(p, "candles")
            assert p.locator(".candle-meta .tag.demo").is_visible()
            go(p, "research")
            p.wait_for_selector("#studyDetail")
            assert p.locator("[data-do=selectStudy]").count() == 37
            go(p, "settings")
            p.click('[data-doc="quant-terminal-user-guide.md"]')
            p.wait_for_selector("article.prose")
            p.keyboard.press("Escape")
            resize(p)
            go(p, "data")
            p.click("[data-do=localize]")
            select_folder(p, "project")
            assert "project" not in json.loads(config.read_text(encoding="utf8"))["folders"]
            select_folder(p, "project", ROOT)
            select_folder(p, "local", LOCAL)
            p.keyboard.press("Escape")
            p.wait_for_function("document.querySelector('#dataSummary').innerText.includes('15 de 15')")
            p.click("[data-do=theme]")
            p.wait_for_selector("html[data-theme=light]")
            p.click("[data-do=mode][data-value=advanced]")
            p.wait_for_selector("html[data-mode=advanced]")
            print("Ejemplos y biblioteca sin proyecto. Selección nativa, cancelación y 15 fuentes locales.", flush=True)
        with launch(profile, exe) as p:
            ready(p)
            assert p.locator("dialog[open]").count() == 0
            assert p.locator("html[data-theme=light][data-mode=advanced]").count() == 1
            wait_chart(p, "overview")
            assert p.locator(".watch-item").count() == 4
            assert "-362,45" in p.locator("#recent").inner_text()
            open_agent(p)
            assert state(p)["state"] == "idle"
            tab(p, "sessions")
            p.click("[data-do=agentOpen]")
            wait_chart(p, "aiCurve0")
            tab(p, "history")
            p.click("[data-do=tradeDetail]")
            wait_chart(p, "tradeChart")
            close(p)
            go(p, "settings")
            p.click("[data-do=confirmReset]")
            p.click("[data-do=resetPrefs]")
            p.wait_for_selector("html[data-theme=dark][data-mode=simple]")
            assert not json.loads(config.read_text(encoding="utf8"))["folders"]
        print("Reapertura, persistencia y restablecimiento comprobados.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip", type=Path)
    verify_portable(parser.parse_args().zip.resolve())
