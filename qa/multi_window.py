"""ASD-05 en Windows. Solo demo sintética y perfil nuevo sin archivos de mercado."""
import argparse
from ctypes import wintypes
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import psutil

from quant_backtest import __version__
from quant_terminal.discovery.alpha.runtime import ACTIVE
from quant_terminal.discovery.journal import Journal, location
from quant_terminal.discovery.multi.runtime import Multi
from .agent import close, isolated
from .agent_window import until as native_wait
from .alpha_window import check
from .discovery import open_lab
from .night import click, until
from .review import ready, wait_chart
from .window import LOCAL, _close, launch, viewport
from .windows import user, _owned


def prepare(p,args,checks,errors):
    ready(p)
    p.context.set_offline(True)
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("console",lambda e:errors.append(e.text[:200]) if e.type=="error" else None)
    assert __version__ in p.inner_text(".side-foot small")
    if args.exe:
        assert Path(psutil.Process(p.host_pid).exe()).samefile(args.exe)
    p.emulation = viewport(p,1366,768)
    p.checks = checks
    if args.light and p.locator("html").get_attribute("data-theme")!="light":
        click(p,"theme")
    if args.advanced:
        click(p,"mode","advanced")
    open_lab(p)


def start(p,folder):
    click(p,"multiSetup")
    p.wait_for_selector("#multiCheck .note")
    assert p.is_disabled("#multiStart")
    p.select_option("#fpMultiMode","synthetic")
    p.wait_for_selector("#multiStart:enabled")
    check(p,folder,"plan",True)
    if (p.input_value("#fpMultiMode")!="synthetic" or p.input_value("#fpMultiPreset")!="test"
            or p.input_value("#fpMultiScenario")!="positive" or "60" not in p.inner_text("#multiCheck")
            or p.inner_text("#multiStart")!="Iniciar demostración"):
        raise ValueError("La prueba solo admite la demostración sintética de 60 ensayos.")
    click(p,"multiStart")
    p.wait_for_selector("#multiRun")
    assert not p.locator("#multiReport").count()
    check(p,folder,"progreso")


def workers(app,sid):
    e = next(e for e in reversed(Journal.load(app.root,sid).events) if e["kind"]=="running")
    owner = psutil.Process(e["pid"])
    assert owner.create_time()==e["birth"]
    children = owner.children(recursive=True)
    assert children
    return [owner,*children]


def verify_export(p,app,full):
    if full:
        click(p,"msFull")
        p.wait_for_selector("dialog[open]")
    click(p,"msExport","full" if full else "report")
    p.wait_for_selector("#msSaved",timeout=30000)
    path = Path(p.inner_text("#msSaved"))
    assert path.parent.samefile(app.root)
    with ZipFile(path) as archive:
        checksums = dict(line.split("  ",1)[::-1] for line in archive.read("SHA256SUMS").decode().splitlines())
        assert set(checksums)==set(archive.namelist())-{"SHA256SUMS"}
        assert all(sha256(archive.read(key)).hexdigest()==h for key,h in checksums.items())
        assert ("trials.jsonl" in checksums)==full and len(archive.read("summary.csv").splitlines())==61
    close(p)
    return path.stat().st_size


def inspect_report(p,folder,app,sid):
    p.wait_for_selector("#multiReport",timeout=30000)
    wait_chart(p,"msEquity")
    assert "Datos ficticios" in p.inner_text("#multiReport")
    check(p,folder,"informe",True)
    click(p,"msAxis","drop")
    wait_chart(p,"msEquity")
    report = app.request("report",dict(id=sid))
    fold = next(f["fold"] for f in report["folds"] if f["window"]["base"]["count"]>1)
    click(p,"msFold",fold)
    click(p,"msTab","rule")
    check(p,folder,"seleccion",True)
    click(p,"msTab","trials")
    p.wait_for_selector("#msTrials [data-do=msInspect]")
    assert "Sin evaluar" in p.inner_text("#msTrials")
    check(p,folder,"reglas",True)
    click(p,"msInspect")
    p.wait_for_selector("dialog[open]")
    assert "undefined" not in p.inner_text("dialog[open]")
    check(p,folder,"detalle")
    close(p)
    click(p,"msTab","trade")
    wait_chart(p,"msChart")
    check(p,folder,"operacion",True)
    p.screenshot(path=folder/"operacion.png",animations="disabled",scale="css")
    p.select_option("#fpMsLine","bands")
    p.select_option("#fpMsZone","block")
    p.locator("#msChart").press("ArrowLeft")
    click(p,"msTrade",1)
    p.wait_for_selector("#msIndex[value='2']")
    wait_chart(p,"msChart")
    assert "undefined" not in p.inner_text("#msTrades")
    click(p,"msTab","evidence")
    assert "34 campañas ficticias" in p.inner_text("#msPanel")
    check(p,folder,"auditoria",True)
    p.checks["zip_bytes"] = [verify_export(p,app,full) for full in (False,True)]
    # Emular solo presentación de una fase adicional. El diario sigue cerrado.
    click(p,"multiHistory")
    p.wait_for_selector("#multiHistory")
    p.evaluate("""id=>{
      const api=window.pywebview.api, request=api.request.bind(api);
      api.request=async(action,p)=>{
        const reply=await request(action,p);
        if(action==='multi_status'&&p.id===id&&reply.data.config.source==='synthetic'){
          api.request=request;
          Object.assign(reply.data,{state:'paused',phase:'supplement',finished:true,total:101100,done:101100,
                        supplement_done:650,supplement_limit:3400});
        }
        return reply;
      }
    }""",sid)
    click(p,"multiReview",sid)
    p.wait_for_selector('#multiRun[data-state="paused"]')
    assert "Búsqueda ficticia completada" in p.inner_text("#multiNotice")
    assert abs(float(p.get_attribute("#multiProgress","value"))-650/3400)<1e-8
    check(p,folder,"fase-adicional")


def secondary(p,folder,app,mode):
    click(p,"multiSetup")
    p.wait_for_selector("#multiCheck .note")
    source = "calibration" if mode=="calibration" else "synthetic"
    p.select_option("#fpMultiMode",source)
    if source=="synthetic":
        p.select_option("#fpMultiScenario",mode)
    p.wait_for_selector("#multiStart:enabled")
    assert p.input_value("#fpMultiMode")==source and p.input_value("#fpMultiPreset")=="test"
    click(p,"multiStart")
    p.wait_for_selector("#multiRun")
    sid = app.request("status",{})["id"]
    if mode=="calibration":
        until(app,sid,lambda s:s["supplement_done"]>0)
        p.wait_for_function("document.querySelector('#multiProgress')?.value>0")
        check(p,folder,"calibrando")
    status = until(app,sid,lambda s:s["state"]=="completed",timeout=400)
    p.wait_for_selector("#multiReport",timeout=30000)
    report = app.request("report",dict(id=sid))
    if mode=="calibration":
        assert status["supplement_done"]==len(report["calibration"])==17
        assert "Calibración de esta sesión" in p.inner_text("#msPanel")
    elif mode=="iid":
        assert not report["decision"]["candidate"] and "0 candidaturas" in p.inner_text("#msPanel")
    check(p,folder,"cierre",True)
    print(mode,status["done"],status["supplement_done"],report["decision"],flush=True)


def run(args):
    folder = location(LOCAL/"qa-0310"/("Multi "+uuid4().hex[:12]))
    print(folder,flush=True)
    profile = folder/"perfil aislado"
    isolated(profile)
    app = Multi(profile/"QuantTerminal"/"discovery")
    checks,errors = {},[]
    if args.mode=="preflight":
        with launch(profile,exe=args.exe) as p:
            prepare(p,args,checks,errors)
            click(p,"multiSetup")
            p.wait_for_selector("#multiStart:enabled, #multiCheck .note",timeout=120000)
            print(p.inner_text("#multiCheck"),flush=True)
            assert p.input_value("#fpMultiMode")=="asd05" and p.input_value("#fpMultiPreset")=="night"
            assert p.is_enabled("#multiStart") and "600 registros" in p.inner_text("#multiCheck")
            check(p,folder,"listo",True)
        assert not errors and not list(app.root.glob("[0-9a-f]"*32+".sqlite3"))
        return
    with launch(profile,exe=args.exe,missing=True) as p:
        prepare(p,args,checks,errors)
        if args.mode in ("calibration","iid","gap"):
            secondary(p,folder,app,args.mode)
            assert not errors,errors
            return
        start(p,folder)
        status = app.request("status",{})
        sid = status["id"]
        assert status["config"]["source"]=="synthetic" and status["total"]==60
        if args.mode=="continue":
            hwnd = wintypes.HWND(next(h for h,c,_ in _owned(p.host_pid) if c.startswith("WindowsForms")))
            click(p,"nightMinimize")
            native_wait(lambda:user.IsIconic(hwnd))
            until(app,sid,lambda s:s["done"]>0)
            user.ShowWindow(hwnd,3)
            native_wait(lambda:user.IsZoomed(hwnd))
            checks["minimized"] = True
        until(app,sid,lambda s:s["done"]>0)
        processes = workers(app,sid)
        if args.mode=="finish":
            until(app,sid,lambda s:s["state"]=="completed")
            inspect_report(p,folder,app,sid)
        else:
            _close(p.host_pid)
            p.wait_for_selector("dialog.night-close[open]")
            with p.expect_event("close",timeout=20000):
                click(p,"multiExit",args.mode)
    if args.mode!="finish":
        s = until(app,sid,lambda s:s["state"] not in ACTIVE)
        assert s["state"]==("paused" if args.mode=="pause" else "completed"),s
        checks["closed_after"] = s["done"]
        assert not psutil.wait_procs(processes,timeout=12)[1]
        with launch(profile,exe=args.exe,missing=True) as p:
            prepare(p,args,checks,errors)
            click(p,"multiHistory")
            click(p,"multiReview",sid)
            if args.mode=="pause":
                click(p,"multiResume")
                p.wait_for_selector("#multiRun[data-state=running],#multiReport",timeout=30000)
                until(app,sid,lambda new:new["done"]>s["done"])
                processes.extend(workers(app,sid))
                until(app,sid,lambda new:new["state"]=="completed")
            inspect_report(p,folder,app,sid)
    final = app.request("verify",dict(id=sid))
    assert final["state"]=="completed" and final["done"]==final["total"]==60
    assert not errors,errors
    assert not psutil.wait_procs(processes,timeout=12)[1]
    checks.update(mode=args.mode,stopped=len(processes),done=final["done"],seconds=final["usage"]["seconds"])
    (folder/"checks.json").write_text(json.dumps(checks,indent=2),encoding="utf8")
    print("OK",checks["done"],"ensayos",checks["stopped"],"procesos cerrados",flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode",choices=["pause","continue","finish","preflight","calibration","iid","gap"],default="pause")
    parser.add_argument("--exe",type=Path)
    parser.add_argument("--light",action="store_true")
    parser.add_argument("--advanced",action="store_true")
    run(parser.parse_args())
