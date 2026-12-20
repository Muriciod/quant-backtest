"""Recorrido, mediciones y capturas de la ventana real. No inicia el monitor público."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .window import EXE, LOCAL, ROOT, launch, viewport

SIZES = [(w, h, scale) for w, h in [(1366, 768), (1920, 1080), (2560, 1440)]
         for scale in (1, 1.25, 1.5)]


def seed(profile, *, welcome=False, project=ROOT, advanced=False, accessible=False):
    # Aislar el archivo de preferencias real. LOCALAPPDATA del proceso apunta al perfil temporal.
    folder = Path(profile) / "QuantTerminal"
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "preferences.json").write_text(json.dumps({
        "prefs": {"welcomed": not welcome, "mode": "advanced" if advanced else "simple",
                  "large": accessible, "contrast": accessible},
        "folders": {"local": str(LOCAL), "project": str(project)}, "recent": [],
    }), encoding="utf8")


def ready(p):
    p.wait_for_selector("main[data-ready=true]", state="attached")
    p.emulate_media(reduced_motion="reduce")


def go(p, view):
    p.click(f".nav-item[data-go='{view}']")
    p.wait_for_selector(f"main[data-page='{view}']")


def wait_chart(p, name):
    p.wait_for_function("id=>document.querySelector('#'+id)?.width>140", arg=name)


def stability(p):
    p.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(done))))")


def inspect(p, label, folder):
    p.mouse.move(1, 1)
    stability(p)
    info = p.evaluate("""() => {
      const visible = e=>e.clientWidth>0 && e.clientHeight>0;
      const name = e=>e.id||e.className||e.tagName;
      const root = document.querySelector('dialog[open]')||document;
      const long = [...root.querySelectorAll('main,aside,header,.panel,#page,button,select,.metric,.seg,.dialog-body,.dialog-foot,.note,.setting-row,.flow-grid,.canvas-wrap,.data-row')].filter(visible).filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>[name(e), e.scrollWidth-e.clientWidth]);
      const missing = [...root.querySelectorAll('button,input,select,canvas')].filter(visible)
        .filter(e=>!e.getAttribute('aria-label') && !e.textContent.trim() && !e.closest('label') && !e.title).map(name);
      const clipped = [...root.querySelectorAll('button,input,select,canvas')].filter(visible)
        .filter(e=>e.getBoundingClientRect().right>innerWidth+2 || e.getBoundingClientRect().left<-2).map(name);
      const canvases=[...root.querySelectorAll('canvas')].filter(visible).map(e=>[e.id,e.clientWidth,e.clientHeight,
        Math.abs(e.width/devicePixelRatio-e.clientWidth)+Math.abs(e.height/devicePixelRatio-e.clientHeight)]);
      return {width:innerWidth,height:innerHeight,dpr:devicePixelRatio,long,missing,clipped,canvases};
    }""")
    if info["long"] or info["missing"] or info["clipped"] or any(d > 2 for _, _, _, d in info["canvases"]):
        print(label, info, flush=True)
    if folder is not None:
        p.screenshot(path=folder / (label + ".png"), animations="disabled", scale="css")
    return info


def tour(p, folder, sizes, extra=False):
    report = {}
    errors = []
    p.on("pageerror", lambda error: errors.append(str(error)))
    p.on("console", lambda m: errors.append(m.text[:250]) if m.type == "error" else None)
    session = p.context.new_cdp_session(p)

    def check(label):
        for width, height, scale in sizes:
            session.send("Emulation.setDeviceMetricsOverride", {
                "width": round(width/scale), "height": round(height/scale),
                "deviceScaleFactor": scale, "mobile": False})
            target = folder / f"{width}x{height}-{round(scale*100)}"
            target.mkdir(exist_ok=True, parents=True)
            tag = f"{target.name}/{label}"
            report[tag] = inspect(p, label, target)
        session.send("Emulation.clearDeviceMetricsOverride")
        print(label, "verificado", flush=True)

    ready(p)
    if p.locator("dialog.welcome[open]").count():
        p.wait_for_function("document.querySelector('#located')?.innerText.includes('detectado')")
        check("01-bienvenida")
        p.click('[data-do=finishWelcome][data-value=home]')
    wait_chart(p, "overview")
    p.wait_for_function("document.querySelector('#homeData')?.innerText.includes('conjuntos')")
    check("02-inicio")
    go(p, "market")
    wait_chart(p, "candles")
    p.click("[data-do=layers]")
    p.check("[name=layer][value=ema]")
    p.check("[name=layer][value=vwap]")
    p.click("[data-do=applyLayers]")
    wait_chart(p, "candles")
    check("03-mercado")
    p.click("[data-do=marketMode][data-value=causal]")
    p.wait_for_selector("#playToggle:enabled")
    wait_chart(p, "candles")
    check("04-replay")
    go(p, "flow")
    wait_chart(p, "flowTrend")
    check("05-flujo")
    p.click("[data-do=flowTab][data-value=book]")
    wait_chart(p, "heatmap")
    check("06-libro")
    go(p, "lab")
    p.click("#runDemo")
    wait_chart(p, "curve")
    check("07-simulacion")
    go(p, "research")
    p.wait_for_selector("#studyDetail")
    check("08-investigaciones")
    p.fill("#researchSearch", "OI-01")
    p.click('[data-doc="informe-0.22.0.md"]')
    p.wait_for_selector(".prose")
    check("09-informe")
    p.keyboard.press("Escape")
    go(p, "data")
    p.wait_for_selector("button.data-row")
    check("10-datos")
    go(p, "live")
    p.wait_for_selector("#preview:enabled")
    check("11-monitor")
    p.click("#viewer")
    check("12-visor")
    go(p, "settings")
    check("13-configuracion")
    if extra:
        p.click("[data-do=theme]")
        p.wait_for_selector("html[data-theme=light]")
        p.click("[data-do=mode][data-value=advanced]")
        p.wait_for_selector("html[data-mode=advanced]")
        go(p, "lab")
        p.select_option('[name=dataset]', 'BTC')
        p.click("#runDemo")
        wait_chart(p, "curve")
        check("14-avanzado")
        go(p, "market")
        p.select_option("#interval","15m")
        wait_chart(p, "candles")
        p.click("[data-do=layers]")
        p.check("[name=layer][value=delta]")
        p.click("[data-do=applyLayers]")
        wait_chart(p, "candles")
        check("15-minutos")
        go(p,"settings")
        for key in ["large", "contrast", "motion"]:
            p.click(f"[data-do=switch][data-value={key}]")
        p.wait_for_selector("html.large.contrast.still")
        check("16-accesibilidad")
        go(p, "home")
        wait_chart(p, "overview")
        check("17-claro")
    assert not errors, errors
    (folder / "dimensiones.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", default=EXE, type=Path)
    parser.add_argument("--source", action="store_true")
    parser.add_argument("--all", action="store_true")
    presentation = parser.add_mutually_exclusive_group()
    presentation.add_argument("--extra", action="store_true")
    presentation.add_argument("--accessible", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    folder = args.output.resolve()
    if folder.is_relative_to(ROOT) or any("onedrive" in s.lower() for s in folder.parts):
        raise SystemExit("Guardá las capturas locales del piloto fuera del repositorio y OneDrive.")
    with TemporaryDirectory(prefix="terminal-inspeccion-") as tmp:
        seed(tmp, welcome=True, advanced=args.accessible, accessible=args.accessible)
        with launch(tmp, None if args.source else args.exe) as p:
            report = tour(p, folder, SIZES if args.all else SIZES[:3], args.extra)
    print("Vistas inspeccionadas", len(report))
    assert all(not any(i[k] for k in ("long", "missing", "clipped")) for i in report.values())
    assert all(d<=2 for i in report.values() for _, _, _, d in i["canvases"])


if __name__ == "__main__":
    main()
