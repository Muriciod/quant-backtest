"""Acciones interactivas contra la ventana construida con los históricos locales. Sin conexión."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .review import go, ready, stability, wait_chart
from .window import EXE, LOCAL, ROOT, launch, viewport


def has(p, selector, text):
    p.wait_for_function("([s,t])=>document.querySelector(s)?.innerText.includes(t)", arg=[selector, text])


def check_canvas_labels(p):
    """Observar las llamadas reales a fillText en un solo fotograma de la mira."""
    p.locator("#candles").evaluate("""canvas=>{
      const ctx=canvas.getContext('2d');
      const draw=ctx.fillText, clear=ctx.clearRect;
      ctx.clearRect=function(...args){canvas.labels=[];return clear.apply(this,args);};
      ctx.fillText=function(text,x,y,...rest){
        const w=this.measureText(text).width;
        const l=this.textAlign==='right'?x-w:this.textAlign==='center'?x-w/2:x;
        canvas.labels.push({text,l,r:l+w,y});
        return draw.call(this,text,x,y,...rest);
      };
    }""")
    p.locator("#candles").hover(position={"x": 150, "y": 16})
    stability(p)
    labels = p.locator("#candles").evaluate("""c=>{
      const labels=c.labels;
      const ctx=c.getContext('2d');
      delete ctx.fillText;delete ctx.clearRect;delete c.labels;
      return labels;
    }""")
    assert len(labels) > 5
    for i, a in enumerate(labels):
        for b in labels[i+1:]:
            if max(a["l"], b["l"]) < min(a["r"], b["r"]):
                assert abs(a["y"]-b["y"]) > 14, (a, b)


def exercise_market(p):
    p.keyboard.press("F1")
    p.fill("#searchBox", "drawdown")
    p.keyboard.press("Enter")
    has(p, "#searchList", "Caída del capital")
    p.keyboard.press("Escape")
    p.keyboard.press("Control+k")
    p.fill("#searchBox", "AVAX")
    p.keyboard.press("Enter")
    wait_chart(p, "candles")
    assert p.input_value("#asset") == "AVAX"
    check_canvas_labels(p)
    p.click("[data-do=layers]")
    for layer in ("ema", "vwap", "oi", "funding"):
        p.check(f"[name=layer][value={layer}]")
    assert p.is_disabled("[name=layer][value=cvd]")
    p.click("[data-do=applyLayers]")
    wait_chart(p, "candles")
    p.click("[data-do=zoomIn]")
    has(p, "#rangeText", "64 velas")
    p.click("[data-do=backChart]")
    stability(p)
    before = p.inner_text("#rangeText")
    p.click("[data-do=forwardChart]")
    stability(p)
    assert before != p.inner_text("#rangeText")
    last = p.inner_text("#oStamp")
    p.locator("#candles").hover(position={"x": 150, "y": 70})
    stability(p)
    assert last != p.inner_text("#oStamp")
    p.click("[data-do=expandChart]")
    p.wait_for_selector("body.fullscreen")
    p.keyboard.press("Escape")
    p.wait_for_selector("body:not(.fullscreen)")
    p.select_option("#interval", "15m")
    wait_chart(p, "candles")
    p.fill("#marketDate", "2024-01-12")
    wait_chart(p, "candles")
    p.click("[data-do=layers]")
    p.check("[name=layer][value=delta]")
    p.check("[name=layer][value=cvd]")
    p.click("[data-do=applyLayers]")
    p.click("[data-do=marketMode][data-value=causal]")
    p.wait_for_selector("#playToggle:enabled")
    has(p, "#replayCut", "12 ene 2024")
    start = p.inner_text("#replayCut")
    p.click("[data-do=layers]")
    assert p.is_disabled("[name=layer][value=oi]")
    p.click("[data-do=applyLayers]")
    p.click("#replayNext")
    p.wait_for_selector("#replayNext:enabled")
    stepped = p.inner_text("#replayCut")
    assert start != stepped
    p.select_option("#speed", "4")
    p.click("#playToggle")
    p.wait_for_function("t=>document.querySelector('#replayCut').innerText!==t", arg=stepped)
    p.click("#playToggle")
    p.wait_for_selector("#replayNext:enabled")
    p.click("[data-do=replayReset]")
    has(p, "#replayCut", start)
    p.select_option("#asset", "BTC")
    wait_chart(p, "candles")
    p.fill("#marketDate", "2023-11-10")
    has(p, "#marketResult", "No se interpolan huecos")
    p.fill("#marketDate", "2025-01-01")
    has(p, "#marketResult", "2025 reservado")
    assert not p.locator("#candles").count()
    print("Glosario, búsqueda, gráfico, capas, replay, hueco BTC y reserva comprobados.", flush=True)


def exercise_flow(p):
    go(p, "flow")
    wait_chart(p, "flowTrend")
    p.select_option("#flowAsset", "LINK")
    p.select_option("#flowDate", "2024-02-06")
    p.select_option("#flowInterval", "15")
    wait_chart(p, "flowTrend")
    assert p.locator("#levels .poc").count() == 1
    p.click("[data-do=flowCurve][data-value=delta]")
    p.click("[data-do=flowNext]")
    has(p, "#flowStamp", "12:15")
    p.click("[data-do=flowTab][data-value=book]")
    p.select_option("#flowAsset", "ETH")
    wait_chart(p, "heatmap")
    p.select_option("#bookSpan", "60")
    p.locator("#flowSeek").press("Home")
    has(p, "#bookDetails", "Sin libro sincronizado")
    assert "—" in p.inner_text("#bookDetails")
    p.click("[data-do=flowNext]")
    has(p, "#flowStamp", "00:00:02")
    assert "Sin libro sincronizado" not in p.inner_text("#bookDetails")
    print("Detalle por precio, POC, cambio de sesión, mapa y corte sin cobertura comprobados.", flush=True)


def exercise_lab(p):
    go(p, "lab")
    p.fill("[name=position]", "10000")
    p.click("#runDemo")
    has(p, "#labError", "comisión de entrada")
    p.fill("[name=position]", "5000")
    p.click("#runDemo")
    wait_chart(p, "curve")
    has(p, "#labOutput", "-362,45")
    assert p.locator("#labOutput tbody tr").count() == 1
    p.click("[data-do=curveTab][data-value=drawdown]")
    has(p, "#curveValue", "%")
    p.click("[data-do=mode][data-value=advanced]")
    p.wait_for_selector("[name=strategy]")
    assert p.locator("[name=strategy] option").count() == 7
    p.select_option("[name=dataset]", "BTC")
    p.click("#runDemo")
    wait_chart(p, "curve")
    has(p, "#labOutput", "276,31")
    has(p, "#labOutput", "No se cerró ninguna operación")
    print("Control de capital, ambas demos, curva, caída y métricas sin denominador comprobados.", flush=True)


def exercise_library(p):
    go(p, "research")
    p.wait_for_selector("#studyDetail")
    p.select_option("[data-filter=asset]", "ETH")
    p.select_option("[data-filter=category]", "pendiente")
    has(p, "#studyDetail", "L2I-01")
    p.click("[data-do=moreFilters]")
    p.select_option("[data-filter=family]", "Libro de órdenes")
    p.select_option("[data-filter=kind]", "Eventos")
    p.select_option("[data-filter=version]", "0.20.0")
    assert p.locator("[data-do=selectStudy]").count() == 1
    p.select_option("[data-filter=horizon]", index=1)
    p.click("[data-do=resetFilters]")
    p.fill("#researchSearch", "OI-01")
    has(p, "#studyDetail", "No se calcularon retornos")
    p.click("[data-do=libraryTab][data-value=figures]")
    figures = p.locator("#libraryResults [data-doc]")
    assert figures.count() == 11
    for item in figures.all():
        name = item.get_attribute("data-doc")
        item.click()
        if name.endswith(".html"):
            frame = p.frame_locator("iframe")
            frame.locator("h1,h2,header").first.wait_for()
            assert len(frame.locator("body").inner_text()) > 120
            assert p.locator("iframe").get_attribute("sandbox") == "allow-scripts"
        else:
            p.wait_for_function("document.querySelector('dialog img')?.naturalWidth>100")
            p.click("dialog .figure")
            p.wait_for_selector(".natural")
        p.click("dialog [data-do=close]")
    print("Filtros, OI-01, L2I-01, siete SVG y cuatro paneles HTML comprobados.", flush=True)


def exercise_data(p):
    go(p, "data")
    has(p, "#dataSummary", "15 de 15")
    p.click("[data-do=dataDetails][data-value=um-minute]")
    p.click("dialog [data-do=verifyOne]")
    has(p, "dialog", "SHA-256 verificado")
    p.keyboard.press("Escape")
    p.fill("#dataSearch", "inexistente")
    has(p, "#dataRows", "Sin coincidencias")
    go(p, "live")
    p.select_option("#demoSeconds", "60")
    p.click("#preview")
    has(p, "dialog", "60 segundos")
    has(p, "dialog", "4 GiB")
    p.click("[data-do=cancelLive]")
    p.click("[data-do=refreshLive]")
    has(p, "#liveStatus", "Detenido")
    assert p.is_disabled("#stopDemo")
    print("Inventario, huella, filtro vacío y cancelación de la vista previa comprobados.", flush=True)


def check(exe):
    with TemporaryDirectory(prefix="terminal-acciones-") as directory:
        config = Path(directory) / "QuantTerminal/preferences.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"prefs": {"welcomed": True}, "folders": {"local": str(LOCAL)},
                                      "recent": []}), encoding="utf8")
        with launch(directory, exe) as p:
            errors = []
            p.on("pageerror", lambda error: errors.append(str(error)))
            p.on("console", lambda m: errors.append(m.text[:250]) if m.type == "error" else None)
            ready(p)
            viewport(p, 1366, 768)
            wait_chart(p, "overview")
            config = p.evaluate("window.pywebview.api.request('boot', {})")
            assert Path(config["data"]["folders"]["project"]) == ROOT
            for fn in (exercise_market, exercise_flow, exercise_lab, exercise_library, exercise_data):
                fn(p)
            assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", action="store_true")
    args = parser.parse_args()
    check(None if args.source else EXE)
