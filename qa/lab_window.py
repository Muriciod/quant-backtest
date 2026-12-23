"""Verificación de escritorio de ASD-07 en un perfil nuevo. Solo inicia mercados ficticios."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
from uuid import uuid4

import psutil

from quant_terminal.discovery.journal import Journal, ids, location
from quant_terminal.discovery.lab import report
from .agent import isolated
from .night import click, contrast
from .review import go, inspect, ready, stability
from .window import LOCAL, launch, viewport


def journal_folder(profile, parent=None):
    local = profile / "QuantTerminal/discovery/lab"
    if parent is None:
        return local
    target = location(parent.resolve(strict=True) / profile.parent.name / "QuantTerminal-ASD-07")
    target.mkdir(parents=True, exist_ok=False)
    token = uuid4().hex
    (target / ".profile").write_text(token, encoding="ascii")
    local.mkdir(parents=True, exist_ok=True)
    with (local / "asd-07.json").open("x", encoding="ascii") as stream:
        json.dump(dict(folder=str(target), profile=token), stream)
    return target


def request(p, action, **kwargs):
    value = p.evaluate("([a,b])=>window.pywebview.api.request('lab_'+a,b)", [action,kwargs])
    assert value["ok"], value
    return value["data"]


def screen(p, title, all_sizes=False):
    sizes = [(w,h,s) for w,h in ((1366,768),(1920,1080)) for s in (1,1.25,1.5)] if all_sizes else [(1366,768,1)]
    for w,h,s in sizes:
        p.view.send("Emulation.setDeviceMetricsOverride",
                    dict(width=round(w/s), height=round(h/s), deviceScaleFactor=s, mobile=False))
        key = f"{title}-{w}-{s}"
        # WebView2 puede notificar la densidad después del cambio de tamaño.
        p.wait_for_function("""()=>[...(document.querySelector('dialog[open]')||document)
            .querySelectorAll('canvas')].every(e=>!e.clientWidth || !e.clientHeight ||
             (Math.abs(e.width/devicePixelRatio-e.clientWidth)+Math.abs(e.height/devicePixelRatio-e.clientHeight)<=2))""",
            timeout=5000)
        row = inspect(p,key,p.folder if s == 1 else None)
        # Los botones dentro de tablas tienen su propia barra horizontal.
        clipped = p.evaluate("""()=>[...document.querySelectorAll('button,input,select,canvas')]
            .filter(x=>x.clientWidth&&x.clientHeight&&!x.closest('.scroll-table'))
            .filter(x=>x.getBoundingClientRect().right>innerWidth+2||x.getBoundingClientRect().left<-2)
            .map(x=>x.id||x.tagName)""")
        assert not row["missing"] and not clipped and not row["long"],(key,clipped,row)
        assert not any(r[-1]>2 for r in row["canvases"]),row
        if w==1366 and s==1:
            row["contrast"] = contrast(p)
            assert not row["contrast"]["low"], (key,row["contrast"]["low"])
        p.checks[key]=row
    p.view.send("Emulation.setDeviceMetricsOverride",dict(width=1366,height=768,deviceScaleFactor=1,mobile=False))
    print(title,"OK",flush=True)


def tab(p, name):
    p.locator(f'.rl-nav [data-value="{name}"]').press("Enter")


def prepare(p, folder, checks, errors, exe):
    p.set_default_timeout(60000)
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("console",lambda e:errors.append(e.text[:160]) if e.type=="error" else None)
    ready(p)
    p.context.set_offline(True)
    if exe:
        assert Path(psutil.Process(p.host_pid).exe()).samefile(exe)
    p.folder,p.checks=folder,checks
    p.view=viewport(p,1366,768)
    p.wait_for_selector("[data-do=rlLaunch], main .empty")
    assert p.locator("[data-do=rlLaunch]").count(),p.inner_text("main")[:500]
    p.wait_for_function("!document.querySelector('#rlCliLine')?.textContent.includes('Comprobando')", timeout=90000)


def tour(p,root,local,missing):
    opts=request(p,"options")
    assert opts["drive"]==root.drive and opts["localDrive"]==local.drive and not opts["storageError"]
    assert f"RAM · Disco {root.drive}" in p.text_content(".rl-launch")
    assert p.text_content("#rlWorkers")==str(opts["defaults"]["workers"])
    assert ("SSD local" if root.drive==local.drive else "HDD secundario") in p.text_content(".rl-rail")
    assert "INICIAR INVESTIGACIÓN ADAPTATIVA" in p.inner_text("[data-do=rlLaunch]")
    assert p.input_value('[data-setting=duration]')=="deep"
    assert "60 %" in p.inner_text("#rlWeights") and "40 %" in p.inner_text("#rlWeights")
    assert p.is_disabled('[data-do=rlPick][data-value=scalp]')
    assert p.is_disabled('[data-do=rlPick][data-value="5"]')
    assert "Human Strategy Lab" in p.inner_text(".rl-options-source")
    if missing:
        assert p.is_disabled("[data-do=rlLaunch]")
        assert not request(p,"cli")["installed"]
    else:
        assert p.is_enabled("[data-do=rlLaunch]")
        click(p,"rlLaunch")
        assert "2024" in p.inner_text("dialog[open]") and "ASD-07" in p.inner_text("dialog[open]")
        assert "08:00:00" in p.inner_text("dialog[open]")
        assert f"RAM · Disco {root.drive}" in p.text_content("dialog[open]")
        screen(p,"confirmacion")
        p.locator("dialog [data-do=close]").last.press("Enter")
    assert not ids(root)
    screen(p,"inicio",True)
    for duration, clock in (("quick","00:15:00"),("explore","02:00:00"),("intensive","24:00:00"),("deep","08:00:00")):
        p.select_option('[data-setting="duration"]',duration)
        assert p.inner_text("#rlTime")==clock
    click(p,"rlChoose","calibration")
    click(p,"rlChoose","evaluation")
    assert "24:00:00" in p.inner_text(".rl-launch")
    assert f"RAM · Disco {local.drive}" in p.text_content(".rl-launch")
    assert "CAL-034 usa un solo proceso" in p.text_content(".rl-rail")
    click(p,"rlLaunch")
    p.wait_for_selector("dialog[open] #rlIntensive")
    assert not p.is_checked("#rlIntensive")
    p.keyboard.press("Escape")
    click(p,"rlChoose","development")
    assert "00:30:00" in p.inner_text(".rl-launch")
    click(p,"rlChoose","historical")
    assert p.inner_text("#rlTime")=="08:00:00"
    assert not ids(root)
    # Mover el foco antes de que termine el guardado reproduce el uso rápido del teclado.
    p.evaluate("""()=>{
        document.querySelector('#bar [data-do=theme]').click()
        document.querySelector('#bar [data-do=mode][data-value=advanced]').focus()
    }""")
    p.wait_for_selector("html[data-theme=light] #bar [data-do=theme][aria-label='Tema oscuro']")
    assert p.locator('#bar [data-value=advanced]:focus').count() == 1, "El cambio de tema robó el foco al modo"
    p.keyboard.press("Enter")
    p.wait_for_selector("html[data-mode=advanced] .rl-launch")
    screen(p,"claro",True)
    choices = '[data-do=rlPick][aria-pressed=true]'
    def selected():
        return p.locator(choices).evaluate_all("xs=>xs.map(x=>x.dataset.group+'='+x.dataset.value)")
    click(p,"rlPick","NEAR")
    click(p,"rlPick","15")
    before = selected()
    tab(p,"cli")
    p.wait_for_selector("#rlConsent")
    p.wait_for_function("!document.querySelector('.rl-body').textContent.includes('Verificando compatibilidad local')", timeout=90000)
    assert p.is_disabled("#rlConsent") and p.is_disabled("[data-do=rlConnect]")
    if missing:
        assert "No se encontró Codex CLI" in p.inner_text(".rl-body")
    print("Diagnóstico",p.locator(".rl-summary").first.inner_text().splitlines(),flush=True)
    screen(p,"codex",True)
    p.select_option("#rlPreset","balanced")
    click(p,"rlApply")
    p.wait_for_selector(".rl-launch")
    assert selected()==before and p.get_attribute('[data-do=rlChoose][data-value=codex]','aria-pressed')=="true"
    assert "Gasto adicional cero" in p.inner_text(".rl-launch")
    click(p,"rlChoose","local")
    assert selected()==before and p.get_attribute('[data-do=rlChoose][data-value=local]','aria-pressed')=="true"
    click(p,"rlPick","NEAR")
    click(p,"rlPick","15")
    assert not ids(root)
    tab(p,"science")
    p.wait_for_selector("[data-do=rlDevelopment]")
    assert p.locator(".rl tbody tr").count()==18
    assert "CAL-034" in p.inner_text(".rl-body")
    screen(p,"diagnostico",True)
    click(p,"rlSwitchPilot")
    p.get_by_text("CAL-033 · Evaluación sintética cerrada").wait_for()
    click(p,"rlSwitchPilot")
    p.wait_for_selector("[data-do=rlDevelopment]")
    click(p,"theme")
    tab(p,"templates")
    p.wait_for_selector(".rl-catalog")
    assert p.locator(".rl-catalog [data-do=rlEdit]").count()==14
    screen(p,"biblioteca",True)
    click(p,"rlGo","pending")
    p.fill('[data-note="market"]',"Sin verificar")
    click(p,"rlSavePending")
    p.wait_for_function("document.querySelector('#toast').textContent.includes('Ficha guardada')")
    assert request(p,"pending")["market"]=="Sin verificar"
    tab(p,"templates")
    click(p,"rlEdit","0")
    p.wait_for_selector(".rl-node")
    screen(p,"editor",True)
    click(p,"rlSide","short")
    p.select_option('[data-op="short.trigger"]',"cross_down")
    click(p,"rlReview")
    p.wait_for_selector("dialog[open].rl-wide")
    p.keyboard.press("Escape")
    click(p,"rlMode","text")
    p.fill("#rlIdea","Tendencia horaria y recuperación del VWAP")
    click(p,"rlPacket")
    assert "strategies" in p.input_value("#rlPacket")
    click(p,"rlMode","json")
    raw=p.input_value("#rlJson")
    p.fill("#rlJson","{}")
    click(p,"rlJsonApply")
    p.wait_for_selector("#toast.bad")
    p.fill("#rlJson",raw)
    click(p,"rlJsonApply")
    p.wait_for_selector(".rl-node")
    click(p,"rlRuleExport")
    p.wait_for_function("document.querySelector('#toast').textContent.includes('Regla guardada')")
    exported,=local.glob("regla-*.json")
    click(p,"rlImport")
    p.set_input_files("#rlFile",exported)
    click(p,"rlReadFile")
    p.wait_for_selector("dialog[open]",state="hidden")
    click(p,"rlStore")
    p.wait_for_function("document.querySelector('#toast').textContent.includes('Versión 1')")
    p.fill('[data-node="name"]',"Variante privada")
    click(p,"rlStore")
    p.wait_for_function("document.querySelector('#toast').textContent.includes('Versión 2')")
    tab(p,"mine")
    p.wait_for_selector("[data-do=rlArchive]")
    assert p.locator("[data-do=rlEdit]").count()==2
    click(p,"rlArchive","0")
    p.wait_for_function("document.querySelector('[data-do=rlArchive]')?.textContent.includes('Restaurar')")
    click(p,"rlArchive","0")
    p.wait_for_selector("[data-do=rlAdd]")
    assert not ids(root)
    go(p,"discovery")
    p.wait_for_selector(".rl-legacy")
    p.locator(".rl-legacy [data-go=researcher]").press("Enter")
    p.wait_for_selector(".rl-launch")


def synthetic(p, pause=False):
    tab(p,"templates")
    click(p,"rlEdit","11")
    p.wait_for_selector('[data-node="name"]')
    assert "FLOW" in p.input_value('[data-node="name"]')
    p.fill('[data-node="name"]',"Flujo de prueba")
    threshold = p.locator('[aria-label="Umbral"]').first
    value = threshold.input_value()
    threshold.fill("")
    threshold.press("Tab")
    click(p,"rlReview")
    p.wait_for_function("document.querySelector('#toast').textContent.includes('campos de la regla')")
    assert not p.locator("dialog[open]").count()
    click(p,"rlSide","short")
    click(p,"rlSide","long")
    assert threshold.input_value() == "", "Un umbral borrado no debe reaparecer con el valor anterior."
    threshold.fill(value)
    threshold.press("Tab")
    for key in ("ETH","NEAR","AVAX","LINK"):
        click(p,"rlRulePick",key)
    click(p,"rlBacktest")
    click(p,"rlChoose","synthetic")
    if not p.locator("#rlAdvanced[open]").count():
        p.locator("#rlAdvanced summary").press("Enter")
    for key,val in {"seconds":600,"trials":15,"workers":1,"ram":1024,"storage":96}.items():
        x=p.locator(f'[data-setting="{key}"]')
        x.fill(str(val))
        x.press("Tab")
    assert "INICIAR INVESTIGACIÓN ADAPTATIVA" in p.inner_text("[data-do=rlLaunch]")
    click(p,"rlLaunch")
    assert "ficticio" in p.inner_text("dialog[open]")
    click(p,"rlConfirm")
    p.wait_for_selector("[data-do=rlPause]")
    if pause:
        click(p,"rlPause")
        p.wait_for_selector("[data-do=rlResume]",timeout=120000)
        s=request(p,"status")
        assert not s["active"] and s["state"]=="paused" and s["source"]=="synthetic"
        print("Pausa",s["trials"],flush=True)
        return s["id"]


def finish(p,root):
    p.wait_for_selector("[data-do=rlReport]",timeout=630000)
    state=request(p,"status")
    assert state["state"]=="completed" and state["trials"]<=15 and state["source"]=="synthetic",state
    assert "package" in state,state
    s=Journal.load(root,state["id"],True)
    assert not any(e.get("stage")=="outer" for e in s.events)
    screen(p,"progreso")
    click(p,"rlReport")
    p.wait_for_selector("#rlRows table")
    screen(p,"informe",True)
    p.select_option("#rlAxis","side")
    assert "Long" in p.inner_text("#rlGroup") and "Short" in p.inner_text("#rlGroup")
    assert "Tiempo expuesto" in p.inner_text(".rl-body")
    click(p,"rlInteriorPacket")
    p.wait_for_selector("#rlTransfer")
    assert "ASD-07" in p.input_value("#rlTransfer") and "Flujo de prueba" not in p.input_value("#rlTransfer")
    p.keyboard.press("Escape")
    for key in ("controls","skipped","all"):
        p.select_option("[data-filter=filter]",key)
        p.wait_for_selector("#rlRows table")
    p.locator("#rlFilters summary").press("Enter")
    p.select_option("[data-filter=status]", "control")
    p.wait_for_function("document.querySelectorAll('#rlRows [data-compare]').length===11")
    p.select_option("[data-filter=status]", "")
    p.wait_for_function("document.querySelectorAll('#rlRows [data-compare]').length===12")
    p.locator("[data-compare]").first.check()
    p.locator("[data-compare]").nth(1).check()
    click(p,"rlContrast")
    p.wait_for_selector("dialog[open] .rl-bars")
    p.keyboard.press("Escape")
    for full in (False,True):
        click(p,"rlExport","full" if full else "compact")
        expected = "-privado-" if full else "-resumen-"
        field = p.locator("dialog[open] #rlExportName").filter(has_text=expected)
        field.wait_for(state="visible")
        name=field.inner_text()
        assert report.verify(root/name)["full"] is full
        with (root/name).open("rb") as f:
            assert file_digest(f,"sha256").hexdigest().startswith(Path(name).stem.split("-")[-1])
        p.locator("dialog[open] .dialog-foot [data-do=close]").press("Enter")
        p.wait_for_selector("dialog[open]",state="hidden")
    click(p,"rlDetail","inner-1")
    p.wait_for_selector("#rlEquity")
    screen(p,"detalle",True)
    p.locator("#rlEquity").press("ArrowLeft")
    p.locator("#rlEquity").press("Enter")
    p.wait_for_selector("dialog[open] table")
    p.wait_for_selector("#rlCandles canvas")
    p.wait_for_function("""()=>document.querySelector('#rlCandles small')?.textContent.includes('UTC')""")
    p.locator("#rlCandles canvas").press("ArrowLeft")
    assert "Stop" in p.inner_text("#rlCandles") and "Objetivo" in p.inner_text("#rlCandles")
    screen(p,"operacion",True)
    p.keyboard.press("Escape")
    click(p,"rlReplay")
    p.wait_for_selector("[data-do=rlReplayYes]")
    p.keyboard.press("Escape")
    tab(p,"history")
    p.wait_for_selector("[data-do=rlReport]")
    screen(p,"historial")
    print("Ensayos",state["trials"],"huella",s.result_hash,flush=True)


def development_panel(p,root):
    click(p,"rlChoose","calibration")
    assert p.locator('[data-value=development][aria-pressed=true]').count()==1
    if not p.locator("#rlAdvanced[open]").count():
        p.locator("#rlAdvanced summary").press("Enter")
    trials=p.locator('[data-setting="trials"]')
    trials.fill("180")
    trials.press("Tab")
    click(p,"rlLaunch")
    assert "mercados ficticios de desarrollo" in p.inner_text("dialog[open]")
    assert not p.locator("#rlIntensive").count()
    click(p,"rlConfirm")
    p.wait_for_selector("[data-do=rlReport]", timeout=360000)
    status=request(p,"status")
    assert status["state"]=="limited" and status["stage"]=="development" and status["done"]==1,status
    log=Journal.load(root,status["id"],True)
    assert status["trials"]==180 and not status["calls"] and len(ids(root))==1
    assert log.slots["f0"]["seq"]<log.slots["r0"]["seq"]
    assert log.slots["f0"]["seal"]==log.slots["r0"]["summary"]["seal"]
    assert report.verify(root/status["package"])["hash"]==log.result_hash
    click(p,"rlReport")
    p.wait_for_selector(".rl-body pre")
    assert "1 de 18" in p.inner_text(".rl-body pre")
    screen(p,"calibracion",True)
    print("Desarrollo CAL-034",status["trials"],"cargos, una elección congelada",flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--exe",type=Path)
    parser.add_argument("--journal-parent",type=Path)
    parser.add_argument("--missing",action="store_true")
    parser.add_argument("--only",choices=["tour","campaign","both","calibration"],default="both")
    args=parser.parse_args()
    folder=location(LOCAL/"qa-034"/("lab-"+uuid4().hex[:10]))
    profile=folder/"profile"
    isolated(profile)
    local=profile/"QuantTerminal/discovery/lab"
    root=journal_folder(profile,args.journal_parent)
    print(folder,flush=True)
    checks,errors={},[]
    try:
        with launch(profile,args.exe,missing=args.missing,research=True) as p:
            prepare(p,folder,checks,errors,args.exe)
            if args.only in ("tour","both"):
                tour(p,root,local,args.missing)
            if args.only=="calibration":
                development_panel(p,local)
                if root!=local:
                    assert not ids(root)
            if args.only in ("campaign","both"):
                sid=synthetic(p,True)
        if args.only in ("campaign","both"):
            with launch(profile,args.exe,missing=args.missing,research=True) as p:
                prepare(p,folder,checks,errors,args.exe)
                tab(p,"history")
                click(p,"rlResume",sid)
                p.wait_for_selector("[data-do=rlPause]")
                finish(p,root)
                if root!=local:
                    assert not ids(local)
        assert not errors,errors
        print("OK",len(checks),flush=True)
    finally:
        (folder/"checks.json").write_text(json.dumps(dict(checks=checks,errors=errors),ensure_ascii=False),encoding="utf8")


if __name__=="__main__":
    main()
