"""Recorridos sobre la ventana de Quant Terminal. Perfiles temporales, sin capturas de mercado."""
import argparse
from contextlib import closing
import csv
from decimal import Decimal, localcontext
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_terminal.agent.execution import Settings
from quant_terminal.agent.journal import TradeJournal
from quant_terminal.agent.session import Session

from .agent_stress import CASES
from .review import SIZES, go, inspect, ready, stability, wait_chart
from .window import launch, viewport


def isolated(profile, accessible=False, welcome=False):
    folder = profile / "QuantTerminal"
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "preferences.json").write_text(json.dumps({
        "prefs": {"welcomed": not welcome, "mode": "simple", "motion": True,
                  "large": accessible, "contrast": accessible},
        "folders": {key: str(profile) for key in ("local", "project", "storage", "external")},
        "recent": [],
    }), encoding="utf8")
    return folder / "agente" / "agent.sqlite3"


def open_agent(p):
    ready(p)
    go(p, "agent")
    p.wait_for_selector("#agentStart:enabled", timeout=7000)
    wait_chart(p, "agentChart")


def request(p, name, **args):
    return p.evaluate("([action,args]) => window.pywebview.api.request('agent_'+action,args)", [name, args])


def state(p):
    response = request(p, "state")
    assert response["ok"], response
    return response["data"]


def tab(p, name):
    p.click(f"[data-do=agentTab][data-value={name}]")
    p.wait_for_selector(f"[data-do=agentTab][data-value={name}][aria-pressed=true]")


def close(p):
    p.keyboard.press("Escape")
    p.wait_for_selector("dialog[open]", state="detached")


def configure(p, **options):
    p.click(".agent-actions [data-do=agentConfig]")
    for key, value in options.items():
        loc = p.locator(f"#agentConfig [name={key}]")
        if key in ("speed", "scenario", "model"):
            loc.select_option(str(value))
        else:
            loc.fill(str(value))
    p.click("[data-do=agentApply]")
    p.wait_for_selector("#quickModel")


def start(p):
    p.click("#agentStart:enabled")
    p.wait_for_selector("#agentPause:enabled")
    p.wait_for_selector("#agentPanel[data-active=true]")
    assert not p.locator("#toast.on", has_text="Sesión detenida").count()


def stop(p):
    p.click("#agentStop:enabled")
    p.wait_for_selector("#agentStop:disabled")
    p.wait_for_selector("#agentStatus.stopped")


def pause(p):
    p.click("#agentPause:enabled")
    p.wait_for_selector("#agentStatus.paused")


def wait_seq(p, n):
    p.wait_for_function("n=>Number(document.querySelector('#agentPanel')?.dataset.seq)>=n", arg=n)


def verify_exports(p, db, s=None):
    s = s or state(p)
    p.click("[data-do=agentVerify]")
    p.wait_for_selector("dialog .ai-copy")
    digest = p.locator("dialog .ai-copy").inner_text()
    with closing(sqlite3.connect(db)) as conn, conn:
        stored = conn.execute("SELECT digest FROM frames WHERE sid=? AND seq=?", (s["id"], s["seq"])).fetchone()[0]
    assert digest == stored.hex()
    close(p)
    files = {}
    for fmt in ("csv", "json"):
        p.click(f"[data-do=agentExport][data-value={fmt}]")
        p.wait_for_selector("dialog .ai-copy")
        path = Path(p.locator("dialog .ai-copy").inner_text())
        assert path.is_relative_to(db.parent) and path.is_file()
        files[fmt] = path
        close(p)
    export = json.loads(files["json"].read_text(encoding="utf8"))
    frames = export["frames"]
    assert export["session"] == s["id"]
    assert [f["seq"] for f in frames] == list(range(s["seq"]+1))
    with files["csv"].open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [(int(r["seq"]), int(r["index"]), r["action"]) for r in rows] == [
        (f["seq"], e["index"], e["action"]) for f in frames for e in f["events"]]
    assert all(e["session"] == s["id"] and e["source"] == "synthetic" for e in rows)
    exits = [e for e in rows if e["action"] == "EXIT"]
    assert len({e["trade"] for e in exits}) == len(exits) == s["account"]["closed"]
    assert all(bool(e["net"]) == (e["action"] == "EXIT") for e in rows)
    with localcontext(ACCOUNTING_CONTEXT):
        realized = sum((Decimal(e["net"]) for e in exits), Decimal(0))
        assert realized == Decimal(frames[-1]["account"]["realized"])
        assert float(realized) == float(s["account"]["realized"])
    print("Exportación, cadena y conciliación", len(frames), "cortes,", len(rows), "eventos", flush=True)


def check_motion(p):
    p.emulate_media(reduced_motion="no-preference")
    p.wait_for_function("""() => document.querySelectorAll('.fresh').length > 0 &&
        getComputedStyle(document.querySelector('.fresh')).animationName === 'appear'""")
    p.emulate_media(reduced_motion="reduce")
    p.wait_for_function("""() => getComputedStyle(document.querySelector('.fresh')).animationName === 'none'""")


def integration(p, db, shot):
    open_agent(p)
    assert not db.exists()
    p.click("[data-do=agentGuide]")
    p.wait_for_selector("dialog tbody")
    assert "Brier" in p.locator("dialog").inner_text()
    p.click("dialog [data-doc='quant-terminal-user-guide.md']")
    p.wait_for_selector("dialog article.prose")
    assert "Iniciar y detener el Agente IA" in p.locator("dialog article.prose").inner_text()
    close(p)
    p.select_option("#agentMode", "observer")
    p.wait_for_selector("#observerStart")
    assert p.locator("#qualityBTC").inner_text() == "Sin conexión"
    shot("observador")
    p.click("#observerStart")
    p.wait_for_selector("dialog.confirm-live")
    p.click("[data-do=cancelLive]")
    assert request(p, "observe")["data"]["state"] == "idle"
    assert not db.exists()
    p.select_option("#agentMode", "paper")
    p.wait_for_selector(".ai-locked")
    assert not p.locator("#agentStart").count()
    assert not request(p, "start", mode="paper", config={})["ok"]
    assert not db.exists()
    shot("paper-bloqueado")
    p.click("[data-do=agentDemo]")
    p.wait_for_selector("#quickSpeed")
    p.select_option("#quickSpeed", "4")
    p.wait_for_function("document.querySelector('.agent-sub').textContent.includes('4 min/s')")
    start(p)
    assert p.is_disabled("#agentMode")
    assert not request(p, "start", mode="demo", config={})["ok"]
    wait_seq(p, 3)
    check_motion(p)
    p.click("#riskState")
    assert p.is_disabled("#agentConfig [name=capital]")
    close(p)
    pause(p)
    before = state(p)
    assert before["positions"]
    for asset in ("BTC", "ETH", "NEAR", "AVAX", "LINK"):
        p.click(f".agent-markets [data-value={asset}]")
        p.wait_for_function("a=>document.querySelector('#aiPair')?.innerText.includes(a)", arg=asset)
    p.click("[data-do=allMarkets]")
    assert p.locator("dialog tbody tr").count() == 5
    close(p)
    p.click("[data-do=agentContext]")
    assert p.locator("dialog tbody").first.locator("tr").count() == 6
    close(p)
    for key in ("5m", "15m", "1h", "4h", "1d", "1m"):
        p.select_option("#agentInterval", key)
        if key in ("4h", "1d"):
            p.wait_for_selector("#aiCanvas .empty")
        else:
            wait_chart(p, "agentChart")
        stability(p)
    p.click("[data-do=agentLayers]")
    p.check("input[name=agentLayer][value=vwap]")
    p.click("[data-do=agentApplyLayers]")
    p.wait_for_selector("dialog[open]", state="detached")
    p.click("[data-do=agentMore]")
    chart = p.locator("#agentChart")
    box = chart.bounding_box()
    assert box and box["height"] >= 150
    x, y = box["x"]+75, box["y"]+48
    p.mouse.move(x, y)
    stability(p)
    cursor = p.locator("#aiQuote").inner_text()
    p.mouse.move(x+320, y)
    stability(p)
    assert p.locator("#aiQuote").inner_text() != cursor
    p.mouse.down()
    p.mouse.move(x+410, y, steps=8)
    p.mouse.up()
    chart.press("ArrowLeft")
    p.click("[data-do=agentLess]")
    p.click("[data-do=agentFit]")
    tab(p, "positions")
    p.click("[data-do=agentLocate]")
    wait_chart(p, "agentChart")
    assert state(p)["seq"] == before["seq"]
    start(p)
    wait_seq(p, before["seq"]+3)
    go(p, "settings")
    p.wait_for_selector("#aiBadgeLink")
    assert p.locator("#aiBadgeLink").inner_text().startswith("Demo")
    shot("segundo-plano")
    p.click("#aiBadgeLink")
    wait_seq(p, max(15, before["seq"]+6))
    pause(p)
    go(p, "lab")
    p.click("#aiBadge [data-do=agentStop]")
    p.wait_for_selector("#aiBadge", state="hidden")
    assert state(p)["state"] == "stopped"
    open_agent(p)
    tab(p, "journal")
    p.click("[data-do=agentNext]:enabled")
    p.wait_for_function("document.querySelector('.ai-pager')?.innerText.includes('Página 2')")
    p.click("[data-do=agentPrevious]")
    p.wait_for_function("document.querySelector('.ai-pager')?.innerText.includes('Página 1')")
    verify_exports(p, db)
    tab(p, "history")
    p.click("[data-do=tradeDetail]")
    wait_chart(p, "tradeChart")
    p.click("dialog [data-do=agentWhy]")
    p.wait_for_selector(".ai-proof")
    assert "Beneficio esperado" in p.locator("dialog").inner_text()
    assert "Sin estimar" in p.locator("dialog").inner_text()
    p.click(".ai-data details:first-of-type summary")
    p.wait_for_selector("#signalChart:visible")
    p.wait_for_function("document.querySelector('#signalCursor')?.innerText.includes('Cierre')")
    origin = p.locator("#signalCursor").inner_text().split(" UTC")[0].split()[-1]
    assert origin in p.locator("dialog .label").first.inner_text()
    shot("grafico-al-decidir")
    close(p)
    configure(p, speed=30, scenario="volatile", model="logistic", latency=1, capital=8000)
    start(p)
    wait_seq(p, 30)
    stop(p)
    s = state(p)
    assert s["id"] != before["id"] and s["account"]["initial"] == 8000
    tab(p, "journal")
    p.click("tr.WAIT [data-do=agentWhy]")
    p.wait_for_selector(".ai-proof")
    assert "probabilidad" in p.locator("dialog").inner_text()
    shot("explicacion-estadistica")
    close(p)
    tab(p, "sessions")
    p.wait_for_selector("[data-do=agentOpen]")
    assert p.locator("[data-do=agentOpen]").count() == 2
    p.click(f"[data-do=agentOpen][data-value='{before['id']}']")
    wait_chart(p, "aiCurve0")
    assert before["id"] in p.locator("#aiResultMeta").inner_text()
    assert not p.locator("#agentStart").count()
    p.click("[data-do=agentReturn]")
    p.wait_for_selector("#agentStart")
    assert state(p)["id"] == s["id"]
    print("Control, navegación, reloj, animación, gráficos, modelos y archivo verificados", flush=True)


def failure(p, db, shot):
    # Fallo de escritura en la base temporal de QA, tras dos cortes válidos.
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("""CREATE TRIGGER qa_fault BEFORE INSERT ON frames WHEN NEW.seq >= 2
                        BEGIN SELECT raise(ABORT,'solo QA'); END;""")
    try:
        configure(p, speed=4, scenario="mixed", model="rules", fee=4)
        start(p)
        p.wait_for_selector(".agent-state.error")
        assert "diario" in p.locator(".agent-alert").inner_text()
        s = state(p)
        assert s["seq"] == 1 and s["time"] == s["bars"][-1]["t"]+60000
        assert not request(p, "resume")["ok"]
        shot("error")
    finally:
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.execute("DROP TRIGGER qa_fault")
    start(p)
    wait_seq(p, 3)
    stop(p)
    tab(p, "sessions")
    p.wait_for_selector("[data-do=agentOpen]")
    assert "Interrumpida" in p.locator(".ai-scroll").inner_text()
    assert len({x["id"] for x in request(p, "sessions")["data"]}) == 4
    print("Fallo SQLite y sesión independiente verificados", flush=True)


def visual(p, shot):
    ready(p)
    p.wait_for_selector("dialog.welcome")
    shot("00-bienvenida")
    p.click("[data-do=finishWelcome][data-value=agent]")
    wait_chart(p, "agentChart")
    # Misma caja CSS en dos densidades. No alcanza con esperar a ResizeObserver.
    screen = viewport(p, 1708, 960, 1.25)
    p.wait_for_function("""() => {
        const c = document.querySelector('#agentChart');
        return innerWidth===1366 && devicePixelRatio===1.25 && Math.abs(c.width/1.25-c.clientWidth)<1;
    }""")
    screen.send("Emulation.clearDeviceMetricsOverride")
    shot("01-detenido")
    p.click(".agent-actions [data-do=agentConfig]")
    # Cambio rápido de densidad y vuelta a la inicial, sin cambiar el tamaño CSS.
    screen = viewport(p, 1745, 1000, 1.25)
    p.wait_for_function("""() => {
        const c = document.querySelector('#agentChart');
        return innerWidth===1396 && Math.abs(c.width/1.25-c.clientWidth)<1;
    }""")
    screen.send("Emulation.setDeviceMetricsOverride", {
        "width": 1396, "height": 800, "deviceScaleFactor": 1, "mobile": False})
    p.wait_for_function("""() => {
        const c = document.querySelector('#agentChart');
        return devicePixelRatio===1 && c.width===c.clientWidth && c.height===c.clientHeight;
    }""", timeout=3000)
    screen.send("Emulation.clearDeviceMetricsOverride")
    shot("02-limites")
    close(p)
    start(p)
    wait_seq(p, 1)
    shot("03-analizando")
    p.wait_for_function("Number(document.querySelector('#agentPanel')?.dataset.positions)>0")
    pause(p)
    assert state(p)["positions"]
    shot("04-abierta")
    tab(p, "positions")
    shot("05-posiciones")
    tab(p, "panel")
    p.click("[data-do=agentContext]")
    shot("06-contexto")
    close(p)
    start(p)
    wait_seq(p, 9)
    stop(p)
    tab(p, "history")
    p.wait_for_selector("[data-do=tradeDetail]")
    p.wait_for_selector("#toast.on", state="detached")
    shot("07-historial")
    p.click("[data-do=tradeDetail]")
    wait_chart(p, "tradeChart")
    shot("08-cerrada")
    p.click("dialog [data-do=agentWhy]")
    p.wait_for_selector(".ai-proof")
    shot("09-explicacion")
    close(p)
    configure(p, speed=30, scenario="quiet")
    start(p)
    wait_seq(p, 12)
    assert not state(p)["positions"] and not state(p)["trades"]
    p.wait_for_selector(".ai-event.WAIT")
    shot("10-esperando")
    stop(p)
    configure(p, speed=4, scenario="mixed", fee=100)
    start(p)
    p.wait_for_selector(".ai-event.REJECT")
    pause(p)
    tab(p, "journal")
    p.click("[data-do=agentFilter][data-value=rejects]")
    p.wait_for_selector("tr.REJECT")
    p.click("tr.REJECT [data-do=agentWhy]")
    p.wait_for_selector(".ai-proof.REJECT")
    assert "costos" in p.locator(".ai-proof").inner_text().lower()
    shot("11-rechazo")
    close(p)
    assert not state(p)["trades"]
    stop(p)
    configure(p, speed=30, scenario="mixed", model="logistic", fee=4)
    start(p)
    wait_seq(p, 240)
    stop(p)
    s = state(p)
    assert s["account"]["closed"] > 0 and s["stats"]["average_loss"] < 0
    tab(p, "journal")
    p.wait_for_selector("tr.WAIT")
    p.wait_for_selector("#toast.on", state="detached")
    shot("12-diario")
    tab(p, "results")
    wait_chart(p, "aiCurve1")
    shot("13-estadisticas")
    p.locator("#aiResultMeta").scroll_into_view_if_needed()
    shot("14-distribucion")
    p.evaluate("document.querySelector('#main').scrollTop=0")
    tab(p, "sessions")
    p.wait_for_selector("[data-do=agentOpen]")
    shot("15-sesiones")
    p.click("#bar [data-do=theme]")
    p.wait_for_selector("html[data-theme=light]")
    p.click("#bar [data-do=mode][data-value=advanced]")
    p.wait_for_selector("html[data-mode=advanced]")
    tab(p, "panel")
    wait_chart(p, "agentChart")
    shot("16-claro")
    tab(p, "journal")
    p.wait_for_selector(".ai-code")
    p.click("tr.WAIT [data-do=agentWhy]")
    p.wait_for_selector(".ai-data details[open]")
    shot("17-avanzado")
    close(p)
    tab(p, "results")
    wait_chart(p, "aiCurve0")
    shot("18-resultados-claros")
    tab(p, "history")
    p.click("tr:has(.negative) [data-do=tradeDetail]")
    wait_chart(p, "tradeChart")
    assert p.locator("dialog h3 .negative").count() == 1
    shot("19-perdida")
    close(p)
    print("Recorrido visual completado", flush=True)


def seed_archive(db):
    _, minutes, cfg = next(c for c in CASES if c[0] == "estadistico")
    with closing(TradeJournal(db.parent)) as ledger:
        session = Session(ledger, Settings(**cfg))
        for _ in range(minutes):
            session.step()
        last = session.stop()
        assert last["account"]["closed"] == 337 and last["account"]["net"] < 0
        return last | {"id": session.id, "seal": ledger.verify(session.id)}


def archive(p, db, saved, shot):
    open_agent(p)
    assert state(p)["state"] == "idle"
    tab(p, "sessions")
    p.click(f"[data-do=agentOpen][data-value='{saved['id']}']")
    wait_chart(p, "aiCurve1")
    assert saved["id"] in p.locator("#aiResultMeta").inner_text()
    assert "48,98" in p.locator("#aiPerformance").inner_text()
    assert "254" in p.locator("#aiRejectCount").inner_text()
    assert p.locator("#aiByAsset tbody tr").count() == 5
    shot("sesion-con-perdida")
    verify_exports(p, db, saved)
    p.click("[data-do=agentRejects]")
    p.wait_for_selector("tr.REJECT")
    for page in (2, 3):
        p.click("[data-do=agentNext]:enabled")
        p.wait_for_function("n=>document.querySelector('.ai-pager')?.innerText.includes('Página '+n)", arg=page)
    p.click("tr.REJECT [data-do=agentWhy]")
    p.wait_for_selector(".ai-proof")
    close(p)
    tab(p, "history")
    p.wait_for_selector("[data-do=tradeDetail]")
    p.click("[data-do=agentNext]:enabled")
    p.wait_for_function("document.querySelector('.ai-pager')?.innerText.includes('Página 2')")
    p.click("tr:has(.negative) [data-do=tradeDetail]")
    wait_chart(p, "tradeChart")
    p.click("dialog [data-do=agentWhy]")
    p.wait_for_selector(".ai-proof")
    close(p)
    p.click("[data-do=agentReturn]")
    p.wait_for_selector("#agentStart")
    # Con 10 % por intento y un techo de 10 %, la comisión ya genera exceso al abrir.
    configure(p, concentration=10, spread=0, slippage=0)
    start(p)
    p.wait_for_selector(".ai-event.REJECT")
    pause(p)
    s = state(p)
    assert s["stats"]["rejections"]["concentration"] and not s["positions"]
    assert s["account"]["equity"] == 10000 and not s["account"]["exposure"]
    shot("limite-con-costos")
    stop(p)
    assert request(p, "verify", id=saved["id"])["data"] == saved["seal"]
    assert len(request(p, "sessions")["data"]) == 2
    print("Archivo en lectura, paginación, pérdida, rechazo por concentración e integridad verificados", flush=True)


def run(args):
    report, errors = {}, []
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="Agente QA ") as tmp:
        profile = Path(tmp)
        db = isolated(profile, args.accessible, args.cycle == "visual")
        saved = seed_archive(db) if args.cycle == "archive" else None
        with launch(profile, args.exe) as p:
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.on("console", lambda m: errors.append(m.text[:250]) if m.type == "error" else None)
            screen = viewport(p, 1366, 768)

            def shot(label):
                sizes = SIZES if args.scales else [(1366, 768, 1), (1920, 1080, 1), (2560, 1440, 1)]
                for w, h, scale in sizes:
                    screen.send("Emulation.setDeviceMetricsOverride", {
                        "width": round(w/scale), "height": round(h/scale),
                        "deviceScaleFactor": scale, "mobile": False})
                    target = args.output / f"{w}x{h}-{round(scale*100)}"
                    target.mkdir(exist_ok=True)
                    key = target.name+"/"+label
                    try:
                        p.wait_for_function("""dpr=>devicePixelRatio === dpr &&
                            [...document.querySelectorAll('canvas')].every(c=>!c.clientWidth ||
                            (Math.abs(c.width/dpr-c.clientWidth)<1 && Math.abs(c.height/dpr-c.clientHeight)<1))""",
                                            arg=scale, timeout=3000)
                    except Exception:
                        print(key, p.evaluate("""() => [innerWidth, innerHeight, devicePixelRatio, document.hidden,
                            [...document.querySelectorAll('canvas')].map(c=>
                              [c.id,c.clientWidth,c.clientHeight,c.width,c.height])]"""), flush=True)
                        raise
                    report[key] = inspect(p, label, target)
                screen.send("Emulation.setDeviceMetricsOverride", {
                    "width": 1366, "height": 768, "deviceScaleFactor": 1, "mobile": False})
                print(label, flush=True)

            try:
                if args.cycle == "integration":
                    integration(p, db, shot)
                    failure(p, db, shot)
                elif saved:
                    archive(p, db, saved, shot)
                else:
                    visual(p, shot)
            except Exception:
                p.screenshot(path=args.output / "fallo.png")
                raise
            finally:
                if request(p, "status")["data"]["state"] in ("paused", "running"):
                    request(p, "stop")
                (args.output / "mediciones.json").write_text(json.dumps(
                    dict(views=report, errors=errors), indent=2, ensure_ascii=False), encoding="utf8")
    assert not errors, errors
    failures = [k for k, v in report.items() if v["long"] or v["missing"] or v["clipped"]
                or any(d > 2 for _, _, _, d in v["canvases"])]
    assert not failures, failures
    print(len(report), "capturas sin desbordamientos ni controles sin nombre", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cycle", choices=("integration", "visual", "archive"), default="integration")
    parser.add_argument("--scales", action="store_true")
    parser.add_argument("--accessible", action="store_true")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
