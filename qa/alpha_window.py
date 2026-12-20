"""QA Windows de ASD-04. Solo inicia demostraciones ficticias, en perfiles propios."""
import argparse
from ctypes import wintypes
import json
from pathlib import Path
import re
from uuid import uuid4
from zipfile import ZipFile

import psutil

from quant_backtest import __version__
from quant_terminal.discovery.alpha.runtime import Alpha, ACTIVE
from quant_terminal.discovery.journal import Journal, location
from .agent import close, isolated
from .agent_window import until as native_wait
from .discovery import open_lab
from .night import click, contrast, until
from .review import inspect, ready, wait_chart
from .window import LOCAL, _close, launch, viewport
from .windows import user, _owned


def check(p, folder, label, matrix=False):
    dimensions = [(1366,768,1)]
    if matrix:
        dimensions = [(w,h,s) for w,h in ((1366,768),(1920,1080)) for s in (1,1.25,1.5)]
    for width,height,scale in dimensions:
        p.emulation.send("Emulation.setDeviceMetricsOverride",dict(width=round(width/scale),
                         height=round(height/scale),deviceScaleFactor=scale,mobile=False))
        key = f"{label}-{width}-{scale}"
        save = scale==1 and width==1366 and label in ("plan","listo","informe","seleccion","progreso","detalle")
        row = inspect(p,key,folder if save else None)
        assert not row["missing"] and not row["clipped"] and not row["long"],row
        assert not any(n>2 for *_,n in row["canvases"]),row
        if scale==1 and width==1366:
            row["contrast"] = contrast(p)
            assert not row["contrast"]["low"],row["contrast"]["low"]
        p.checks[key]=row
    p.emulation.send("Emulation.setDeviceMetricsOverride",dict(width=1366,height=768,deviceScaleFactor=1,mobile=False))


def setup(p, folder, mode):
    if mode not in ("verify","missing"):
        open_lab(p)
        click(p,"alphaSetup")
    p.wait_for_selector("#alphaCheck .note,#alphaStart:enabled",timeout=90000)
    assert p.input_value("#fpAlphaMode")=="asd04" and p.input_value("#fpAlphaPreset")=="night"
    if mode=="verify":
        assert p.is_enabled("#alphaStart") and "360" in p.inner_text("#alphaCheck")
        check(p,folder,"listo",True)
        return
    if mode=="missing":
        assert p.is_disabled("#alphaStart") and "manifest.json" in p.inner_text("#alphaCheck")
        check(p,folder,"bloqueado")
        return
    p.select_option("#fpAlphaMode","synthetic")
    p.select_option("#fpAlphaPreset","intensive")
    p.wait_for_selector("#alphaStart:enabled")
    assert p.input_value("#fpAlphaMode")=="synthetic"
    click(p,"alphaStart")
    p.wait_for_selector("dialog[open] [data-do=alphaConfirm]")
    close(p)
    p.select_option("#fpAlphaPreset","test")
    p.wait_for_selector("#alphaStart:enabled")
    check(p,folder,"plan",True)
    click(p,"alphaHelp")
    check(p,folder,"ayuda")
    p.locator("dialog [data-doc='alpha-discovery-v2-user-guide.md']").press("Enter")
    p.wait_for_selector("article.prose")
    assert "Iniciar Deep Research" in p.inner_text("article.prose")
    close(p)
    if mode in ("noise","change"):
        p.select_option("#fpAlphaScenario","iid" if mode=="noise" else "break")
    p.wait_for_selector("#alphaStart:enabled")
    assert p.input_value("#fpAlphaMode")=="synthetic" and p.input_value("#fpAlphaPreset")=="test"
    assert p.locator("#alphaStart").inner_text()=="Iniciar demostración"
    click(p,"alphaStart")
    p.wait_for_selector("#alphaRun")
    assert p.locator("#fpEquity,#alphaTable,#alphaReport").count()==0


def exit_dialog(p,mode):
    _close(p.host_pid)
    p.wait_for_selector("dialog.night-close[open]")
    assert p.locator("dialog [data-do=alphaExit]").count()==3
    with p.expect_event("close",timeout=20000):
        click(p,"alphaExit",mode)


def inspect_report(p,folder,app,sid):
    p.wait_for_selector("#alphaReport",timeout=30000)
    wait_chart(p,"fpEquity")
    assert "Demostración sintética" in p.inner_text("#alphaReport")
    assert "undefined" not in p.inner_text("#alphaReport")
    check(p,folder,"informe",True)
    for fold in (1,2,0):
        click(p,"fpFold",fold)
        p.wait_for_selector(f'#fpPanel[data-fold="{fold}"]')
        wait_chart(p,"fpEquity")
        click(p,"fpAxis","drop")
        wait_chart(p,"fpEquity")
    click(p,"fpTab","rules")
    p.wait_for_selector("#fpPanel .night-bars")
    check(p,folder,"seleccion",True)
    click(p,"fpTab","explore")
    p.wait_for_selector("#alphaTable [data-do=alphaInspect]")
    p.select_option("#fpSort","score")
    p.wait_for_selector("#alphaTable [data-do=alphaInspect]")
    assert "No evaluado" in p.inner_text("#alphaTable")
    check(p,folder,"reglas",True)
    click(p,"alphaInspect")
    p.wait_for_selector("dialog[open]")
    assert "undefined" not in p.inner_text("dialog[open]")
    check(p,folder,"detalle")
    close(p)
    click(p,"fpTab","decisions")
    p.wait_for_selector("#fpReveal")
    click(p,"fpReveal")
    p.wait_for_selector("#fpOutcome")
    wait_chart(p,"fpPrice")
    assert "undefined" not in p.inner_text("#fpDecision")
    check(p,folder,"decision",True)
    click(p,"fpTab","funded")
    p.wait_for_selector("#fpFunding[data-target='8']")
    p.fill("#fpTarget","5")
    click(p,"fpApply")
    p.wait_for_selector("#fpFunding[data-target='5']")
    check(p,folder,"fondeo")
    click(p,"fpTab","calibration")
    p.wait_for_selector("#fpPanel table")
    assert "undefined" not in p.inner_text("#fpPanel")
    check(p,folder,"calibracion",True)
    click(p,"alphaVerify")
    p.wait_for_selector("dialog[open]")
    close(p)
    click(p,"alphaHistory")
    p.wait_for_selector("#alphaHistory")
    click(p,"alphaReview",sid)
    wait_chart(p,"fpEquity")
    for kind in ("report","full"):
        click(p,"alphaExports")
        click(p,"alphaExport",kind)
        p.wait_for_selector("#alphaSaved",timeout=90000)
        path = Path(p.inner_text("#alphaSaved")).resolve()
        assert path.is_relative_to(app.root)
        with ZipFile(path) as z:
            assert z.testzip() is None
            assert "informe.md" in z.namelist()
            assert b"<script" not in z.read("informe.html").lower()
            assert json.loads(z.read("report.json"))["id"]==sid
        p.checks[kind] = path.stat().st_size
        close(p)
    # Estados de presentación sin escribir campañas falsas ni cambiar los diarios de prueba.
    for state in ("limited","failed","interrupted"):
        click(p,"alphaHistory")
        p.wait_for_selector("#alphaHistory")
        p.evaluate("""([state,id])=>{
          const api=window.pywebview.api, request=api.request.bind(api);
          api.request=async (action,p)=>{
            const reply=await request(action,p);
            if(action==='alpha_status'&&p.id===id&&reply.data.config.source==='synthetic'){
              api.request=request;
              Object.assign(reply.data.budget,{preset:'night',seconds:28800,cpu:86400,trials:120000});
              reply.data.usage.seconds=state==='limited'?28800:28785;
              Object.assign(reply.data,{state,done:119999,total:120000,progress:119999/120000,error:'Límite ficticio'});
            }
            return reply;
          }
        }""",[state,sid])
        click(p,"alphaReview",sid)
        p.wait_for_selector(f'#alphaRun[data-state="{state}"]')
        assert "120.000" in p.inner_text("#alphaCounters") and not p.locator("#fpVerdict").count()
        assert "99,9 %" in p.inner_text("#alphaCounters")
        assert "8 h 0 min" in p.inner_text("#alphaUsage")
        check(p,folder,state)
    click(p,"alphaHistory")
    click(p,"nightHistory")
    p.wait_for_selector("#nightHistory")


def run(args):
    if not re.fullmatch("[a-z0-9-]{2,40}",args.label):
        raise ValueError("Etiqueta privada inválida.")
    root = location(LOCAL/"qa-0300"/("Alpha "+args.label))
    profile = root/"perfil aislado"
    if not (profile/"QuantTerminal"/"preferences.json").exists():
        isolated(profile)
    folder = root/(args.mode+"-"+uuid4().hex[:6])
    folder.mkdir(exist_ok=False,parents=True)
    print(folder,flush=True)
    app = Alpha(profile/"QuantTerminal"/"discovery")
    runs = app.history()
    assert all(s["config"]["source"]=="synthetic" for s in runs)
    sid = runs[0]["id"] if runs else None
    errors,checks,processes = [],{},[]
    no_start = args.mode in ("verify","missing")
    with launch(profile,exe=args.exe,alpha=no_start,missing=args.mode=="missing") as p:
        ready(p)
        p.context.set_offline(True)
        p.on("pageerror",lambda e:errors.append(str(e)))
        p.on("console",lambda e:errors.append(e.text[:200]) if e.type=="error" else None)
        assert __version__ in p.inner_text(".side-foot small")
        checks["native"] = p.evaluate("({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,online:navigator.onLine})")
        assert not checks["native"]["online"]
        p.emulation=viewport(p,1366,768)
        p.checks=checks
        if args.exe:
            assert Path(psutil.Process(p.host_pid).exe()).samefile(args.exe)
        if args.light and p.locator("html").get_attribute("data-theme")!="light":
            click(p,"theme")
        if args.advanced:
            click(p,"mode","advanced")
        try:
            if no_start or args.mode in ("pause","cancel","continue","finish","noise","change"):
                setup(p,folder,args.mode)
                if not no_start:
                    item = app.request("status",{})
                    assert item["config"]["source"]=="synthetic" and "decision" not in item
                    sid = item["id"]
                    if args.mode!="continue":
                        until(app,sid,lambda s:s["done"]>0)
                        running = next(e for e in Journal.load(app.root,sid).events if e["kind"]=="running")
                        coordinator = psutil.Process(running["pid"])
                        assert coordinator.create_time()==running["birth"]
                        processes = [coordinator,*coordinator.children(recursive=True)]
                        assert len(processes)>1
                    if args.mode in ("pause","cancel","continue"):
                        if args.mode=="continue":
                            hwnd=wintypes.HWND(next(h for h,c,_ in _owned(p.host_pid) if c.startswith("WindowsForms")))
                            click(p,"nightMinimize")
                            native_wait(lambda:user.IsIconic(hwnd))
                            until(app,sid,lambda s:s["done"]>0)
                            user.ShowWindow(hwnd,3)
                            native_wait(lambda:user.IsZoomed(hwnd))
                        check(p,folder,"progreso")
                        exit_dialog(p,args.mode)
            else:
                open_lab(p)
                click(p,"alphaHistory")
                p.wait_for_selector("#alphaHistory")
                click(p,"alphaReview",sid)
                if args.mode=="resume":
                    p.wait_for_selector("[data-do=alphaResume]")
                    click(p,"alphaResume")
                    p.wait_for_selector("#alphaRun[data-state=queued],#alphaRun[data-state=running],#alphaReport")
            if args.mode in ("resume","finish","noise","change","report"):
                s = until(app,sid,lambda r:r["state"]=="completed",timeout=240)
                assert s["done"]==s["total"]==60
                approved = json.loads((Path(__file__).parents[1]/"results/discovery-0.30.0/eligibility.json").read_bytes())
                assert Journal.load(app.root,sid).slots["panel"]["identity"]["versions"]==approved["versions"]
                checks["seconds"]=s["usage"]["seconds"]
                checks["returns"]=[m["net"] for m in app.request("report",dict(id=sid))["outer"]]
                inspect_report(p,folder,app,sid)
        except BaseException:
            if not p.is_closed():
                print("UI",p.inner_text("main")[:900],p.inner_text("#toast")[:300],flush=True)
                p.screenshot(path=folder/"error.png")
                if app.request("status",{})["state"] in ACTIVE:
                    exit_dialog(p,"pause")
            raise
    if no_start:
        assert not app.history()
    else:
        if args.mode=="continue":
            s=app.request("status",dict(id=sid))
            assert s["state"] in ACTIVE
            until(app,sid,lambda x:x["done"]>s["done"] or x["state"]=="completed")
        else:
            s=until(app,sid,lambda x:x["state"] not in ACTIVE)
            assert s["state"]==dict(cancel="cancelled",pause="paused").get(args.mode,"completed"),s
        print(s["state"],s["done"],s["usage"],flush=True)
    assert not errors,errors
    if processes:
        stopped,alive = psutil.wait_procs(processes,timeout=12)
        assert not alive,alive
        checks["stopped"]=len(stopped)
    (folder/"checks.json").write_text(json.dumps(checks,indent=2),encoding="utf8")
    print("OK",len(checks),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("mode",choices=["verify","missing","pause","resume","cancel","continue","finish","noise","change","report"])
    parser.add_argument("--exe",type=Path)
    parser.add_argument("--light",action="store_true")
    parser.add_argument("--advanced",action="store_true")
    run(parser.parse_args())
