"""Pruebas de la ventana real. Usa precios sintéticos y preferencias aisladas."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .agent import close, isolated
from .review import go, inspect, ready, stability, wait_chart
from .window import launch, viewport


def request(p, action, **data):
    result = p.evaluate("([a,d])=>window.pywebview.api.request('discovery_'+a,d)", [action, data])
    assert result["ok"], result
    return result["data"]


def open_lab(p):
    ready(p)
    p.context.set_offline(True)
    assert p.locator('[data-go=discovery].nav-item').count() == 1, "Falta Discovery Lab"
    go(p, "discovery")
    p.wait_for_selector("#dlConfig")
    assert "Laboratorio de descubrimiento" in p.locator("h1").inner_text()


def wait_state(p, state):
    p.wait_for_selector(f'#dlRun[data-state="{state}"]', timeout=45000)
    return request(p, "status")


def tab(p, name):
    p.click(f"[data-do=dlTab][data-value={name}]")
    p.wait_for_selector(f"[data-do=dlTab][data-value={name}][aria-pressed=true]")


def settings(p):
    p.click("[data-do=dlHelp]")
    assert p.locator("dialog .dl-terms summary").count() == 12
    p.locator("dialog .dl-terms summary").first.press("Enter")
    assert "ruido" in p.locator("dialog details[open]").inner_text()
    close(p)
    p.select_option("#dlScenario", "signal")
    p.select_option("#dlInterval", "1d")
    assert p.locator("#dlStart").is_disabled() and "intradiarias" in p.locator("#dlWarning").inner_text()
    p.select_option("#dlInterval", "30m")
    p.select_option("#dlTarget", "return")
    assert p.locator("[data-do=dlPick][data-value=ridge]").is_disabled()
    p.click("[data-do=dlPick][data-value=ETH]")
    p.click("[data-do=dlPick][data-value=relative]")
    assert p.locator("#dlStart").is_disabled()
    p.click("[data-do=dlPick][data-value=LINK]")
    p.click("[data-do=dlPick][data-value=structure]")
    assert p.locator("#dlStart").is_enabled()
    p.click("[data-do=dlSource][data-value=asd]")
    assert p.locator("#dlStart").is_disabled() and p.locator("#dlTrials").is_disabled()
    p.click("[data-do=dlSource][data-value=synthetic]")
    p.select_option("#dlProfile", "custom")
    p.fill("#dlWorkers", "99")
    assert p.locator("#dlStart").is_disabled()
    p.fill("#dlWorkers", "1")
    p.fill("#dlThreads", "1")
    p.fill("#dlSeconds", "120")
    p.fill("#dlSeed", "2717")
    assert p.locator("#dlStart").is_enabled()


def tour(p, folder, quick=False, matrix=False, theme="dark", mode="simple", scale=1):
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda e: errors.append(e.text[:180]) if e.type == "error" else None)
    open_lab(p)
    session = viewport(p, 1366, 768, scale)
    if theme == "light":
        p.click("#bar [data-do=theme]")
    if mode == "advanced":
        p.click("#bar [data-do=mode][data-value=advanced]")
    p.wait_for_selector(f"html[data-theme={theme}][data-mode={mode}] #dlStart:enabled")
    checks = {}

    def capture(label):
        for w, h in ([(1366, 768), (1920, 1080), (2560, 1440)] if matrix else [(1366, 768)]):
            if matrix:
                session.send("Emulation.setDeviceMetricsOverride", {
                    "width": round(w / scale), "height": round(h / scale),
                    "deviceScaleFactor": scale, "mobile": False})
            name = f"{w}-{theme}-{mode}-{label}" if matrix else label
            checks[name] = inspect(p, name, folder)

    capture("01-configuracion")
    if quick:
        return checks
    settings(p)
    p.emulate_media(reduced_motion="no-preference")
    p.click("#dlStart")
    p.wait_for_function("Number(document.querySelector('#dlRun')?.dataset.done)>1")
    capture("02-activa")
    p.click("#dlPause:enabled")
    paused = wait_state(p, "paused")
    p.emulate_media(reduced_motion="reduce")
    assert 0 < paused["done"] < paused["total"] and not paused["workers"]
    capture("03-pausada")
    go(p, "home")
    go(p, "discovery")
    wait_state(p, "paused")
    p.click("#dlResume")
    result = wait_state(p, "completed")
    assert result["done"] == 51 and result["id"] == paused["id"] and result["config"]["seed"] == 2717
    capture("04-finalizada")
    tab(p, "explorer")
    p.locator("#dlRows input").nth(0).check()
    p.locator("#dlRows input").nth(1).check()
    p.click("#dlCompare:enabled")
    assert "Comparar reglas" in p.locator("dialog").inner_text()
    close(p)
    p.select_option("#dlFilter", "rejected")
    p.select_option("#dlSort", "net")
    p.wait_for_selector("[data-do=dlInspect]")
    capture("05-descartadas")
    key = p.locator("[data-do=dlInspect]").first.get_attribute("data-value")
    detail = request(p, "detail", id=result["id"], key=key)
    p.locator("[data-do=dlInspect]").first.click()
    wait_chart(p, "dlEquity")
    wait_chart(p, "dlDrawdown")
    capture("06-detalle")
    at = p.locator("#dlMoment").inner_text()
    p.locator("#dlEquity").press("ArrowLeft")
    stability(p)
    assert p.locator("#dlMoment").inner_text() != at
    p.click("#dlWhy")
    why = p.locator("dialog[open] .dialog-body").inner_text()
    assert all(f"Cerró {w['metrics']['count']} operaciones" in why for w in detail["windows"])
    capture("07-motivos")
    close(p)
    p.click('[data-do=dlPart][data-value="1"]')
    p.click("[data-do=dlStress][data-value=adverse]")
    assert p.locator(".dl-trades tbody tr").count() == len(detail["windows"][1]["stress"]["trades"])
    p.click("#dlBack")
    p.wait_for_selector("#dlFilter")
    assert p.locator("#dlFilter").input_value() == "rejected" and p.locator("#dlSort").input_value() == "net"
    p.select_option("#dlFilter", "all")
    p.select_option("#dlStage", "external")
    assert p.locator("#dlRows tr").count() == 3
    assert request(p, "status")["result_hash"] == result["result_hash"]
    p.locator("[data-do=dlInspect]").first.click()
    p.click("#dlWhy")
    assert "Exterior" in p.locator("dialog").inner_text() and "Interior 2" in p.locator("dialog").inner_text()
    close(p)
    p.click("#dlBack")
    tab(p, "stats")
    capture("08-estadisticas")
    p.click("[data-do=dlHistory]")
    p.wait_for_selector("#dlHistory")
    capture("09-historial")
    p.locator("[data-do=dlReview]").first.click()
    p.click("[data-do=dlVerify]")
    p.wait_for_selector("#dlDigest")
    assert p.locator("#dlDigest").inner_text() == result["result_hash"]
    close(p)
    p.click("[data-do=dlExport]")
    p.wait_for_selector("#dlSaved")
    with ZipFile(p.locator("#dlSaved").inner_text()) as report:
        assert report.testzip() is None and len(report.namelist()) >= result["total"]
    close(p)
    assert not errors, errors
    session.send("Emulation.clearDeviceMetricsOverride")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--matrix", action="store_true")
    parser.add_argument("--light", action="store_true")
    parser.add_argument("--advanced", action="store_true")
    parser.add_argument("--accessible", action="store_true")
    parser.add_argument("--scale", type=float, choices=(1, 1.25, 1.5), default=1)
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="QA laboratorio ") as profile:
        isolated(Path(profile), accessible=args.accessible)
        with launch(profile, args.exe) as p:
            try:
                checks = tour(p, folder, args.quick, args.matrix, "light" if args.light else "dark",
                              "advanced" if args.advanced else "simple", args.scale)
            except Exception:
                p.screenshot(path=folder/"failure.png")
                print(p.locator("#toast").text_content(), flush=True)
                if request(p, "status")["state"] in ("running", "pausing"):
                    request(p, "cancel", id=request(p, "status")["id"])
                    p.wait_for_function("async()=>!['running','stopping'].includes((await window.pywebview.api.request('discovery_status',{})).data.state)")
                raise
    (folder/"report.json").write_text(json.dumps(checks, indent=2), encoding="utf8")
    assert all(not (i["long"] or i["missing"] or i["clipped"]) for i in checks.values()), checks
    assert all(d <= 2 for i in checks.values() for _, _, _, d in i["canvases"]), checks
    print(len(checks), "capturas sin controles desbordados ni etiquetas ausentes.")


if __name__ == "__main__":
    main()
