"""QA nativa, local y aislada de ASD-03. Solo inicia series ficticias."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
from time import monotonic,sleep
from zipfile import ZipFile

import psutil

from quant_backtest import __version__
from quant_terminal.discovery.adaptive.runtime import ACTIVE,Night
from quant_terminal.discovery.journal import Journal,location
from .agent import isolated,close
from .discovery import open_lab
from .review import inspect,ready,wait_chart,stability
from .window import _close,launch,viewport,LOCAL


def request(p,action,**values):
    result = p.evaluate("([k,v])=>window.pywebview.api.request('night_'+k,v)",[action,values])
    assert result["ok"],result
    return result["data"]


def click(p,name,value=None):
    selector = f'[data-do="{name}"]'+(f'[data-value="{value}"]' if value is not None else '')
    p.locator(selector).first.press("Enter")


def setup(p):
    open_lab(p)
    click(p,"dlMarket","futures")
    p.wait_for_selector("#nightLaunch")
    click(p,"nightSetup")
    p.wait_for_selector("#nightSetup")


def synthetic(p,args):
    click(p,"nightSource","fictitious")
    if args.mirror:
        p.select_option("#fpNightDesign","mirror")
        click(p,"nightBudget","night")
    p.select_option("#fpNightProfile",args.profile)
    p.wait_for_selector("#nightStart:enabled")
    assert p.locator('[data-do=nightSource][data-value=fictitious][aria-pressed=true]').count()==1
    assert p.locator("#fpNightDesign").input_value()==("mirror" if args.mirror else "demo")
    assert p.locator("#fpNightSeed").input_value()=="2903"


def start(p):
    assert p.locator('[data-do=nightSource][data-value=fictitious][aria-pressed=true]').count()==1
    click(p,"nightStart")
    p.wait_for_selector("#nightRun")
    s = request(p,"status")
    assert s["config"]["source"]=="fictitious" and "decision" not in s
    return s["id"]


def until(app,sid,predicate,timeout=180):
    end = monotonic()+timeout
    while monotonic()<end:
        s = app.request("status",dict(id=sid))
        if predicate(s):
            return s
        if s["state"] not in ACTIVE:
            raise AssertionError((s["state"],s.get("error")))
        sleep(.2)
    raise TimeoutError(s["state"])


def exit_window(p,mode):
    _close(p.host_pid)
    p.wait_for_selector("dialog.night-close[open]")
    assert p.locator("dialog [data-do=nightExit]").count()==3
    with p.expect_event("close",timeout=16000):
        click(p,"nightExit",mode)


def collect(app,sid):
    log = Journal.load(app.root,sid)
    for e in log.events:
        if e["kind"]=="workers":
            for pid in e["pids"]:
                try:
                    worker = psutil.Process(pid)
                    assert worker.create_time()>datetime.fromisoformat(e["at"]).timestamp() or not worker.is_running(),pid
                except psutil.NoSuchProcess:
                    pass
    s = app.request("status",dict(id=sid))
    if s["state"]=="completed":
        r = app.request("report",dict(id=sid))
        s.update({k:r[k] for k in ("counts","pruned","unique","fits","operations","simulations",
                                   "predictions","selected","favorable","stats")})
    return s


def group(app,sid,exe):
    log = Journal.load(app.root,sid)
    assert log.meta["config"]["source"]=="fictitious" and app.root.is_relative_to(LOCAL/"qa-0290")
    owner = next(e for e in reversed(log.events) if e["kind"]=="running")
    coordinator = psutil.Process(owner["pid"])
    assert coordinator.create_time()==owner["birth"] and "--night" in coordinator.cmdline()
    assert sid in coordinator.cmdline()
    children = next(e["pids"] for e in reversed(log.events) if e["kind"]=="workers")
    pool = [p for p in coordinator.children() if p.pid in children]
    assert len(pool)==len(children)
    for p in (coordinator,*pool):
        if exe:
            assert Path(p.exe()).samefile(exe)
        assert not p.net_connections("inet")
    return coordinator,pool


def watch(app,exe,folder):
    s = app.history()[0]
    assert s["config"]["source"]=="fictitious"
    sid = s["id"]
    start = monotonic()
    while s["state"] in ACTIVE:
        assert monotonic()-start<28800
        print(s["state"],s["done"],s["usage"],s["bytes"],flush=True)
        if s["pending"]:
            group(app,sid,exe)
        sleep(30)
        s = app.request("status",dict(id=sid))
    result = collect(app,sid)
    (folder/"checks.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print(result["state"],result["done"],result["usage"],result["bytes"],flush=True)
    assert result["state"]=="completed",result["error"]


def review(p,sid,capture):
    p.wait_for_selector("#nightReport")
    assert "Demostración ficticia" in p.locator("#nightReport").inner_text()
    capture("informe")
    for fold in (1,2,0):
        click(p,"fpFold",fold)
        p.wait_for_selector(f"#fpPanel[data-fold='{fold}']")
        wait_chart(p,"fpEquity")
    click(p,"fpTab","rules")
    p.wait_for_selector(".night-bars")
    capture("seleccion")
    click(p,"fpTab","explore")
    p.wait_for_selector("#nightTable [data-do=nightInspect]")
    click(p,"nightPage",20)
    p.wait_for_selector("#nightTable [data-value='0']")
    p.select_option("#fpState","pruned")
    p.wait_for_selector("#nightTable [data-do=nightInspect]")
    assert "Sin evaluar" in p.locator("#nightTable").inner_text()
    p.select_option("#fpSort","score")
    capture("reglas")
    click(p,"nightInspect")
    p.wait_for_selector("dialog[open] [data-do=nightInside]")
    capture("detalle",False)
    click(p,"nightInside")
    p.wait_for_selector("#fpReveal")
    assert p.input_value("#fpKey").startswith("i0-")
    assert p.locator("#fpPeriod").is_disabled()
    click(p,"nightFit")
    p.wait_for_selector("dialog[open]")
    capture("ajuste",False)
    close(p)
    click(p,"nightSamples")
    p.wait_for_selector("#nightExamples [data-do=nightExample]",timeout=90000)
    examples = request(p,"samples",id=sid)
    assert len(examples)==p.locator("#nightExamples button").count()==3
    for i in range(3):
        click(p,"nightExample",i)
        p.wait_for_selector("#fpReveal")
        wait_chart(p,"fpPrice")
        assert not p.locator("#fpOutcome").count()
        key = p.input_value("#fpKey")
        period = int(p.input_value("#fpPeriod"))
        index = int(p.input_value("#fpPick"))
        assert dict(key=key,period=period,index=index) in examples
        if i==0:
            capture("decision")
        click(p,"fpReveal")
        p.wait_for_selector("#fpOutcome")
        assert "undefined" not in p.locator("#fpDecision").inner_text()
        if i==1:
            capture("desenlace")
        click(p,"fpHide")
        p.wait_for_selector("#fpReveal")
        assert not p.locator("#fpOutcome").count()
    click(p,"fpTab","funded")
    p.wait_for_selector("#fpFunding[data-target='8']")
    p.fill("#fpTarget","5")
    click(p,"fpApply")
    p.wait_for_selector("#fpFunding[data-target='5']")
    capture("fondeo")
    click(p,"fpDefault")
    p.wait_for_selector("#fpFunding[data-target='8']")
    click(p,"nightVerify")
    p.wait_for_selector("dialog[open]",timeout=90000)
    capture("ficha",False)
    close(p)
    click(p,"nightHistory")
    p.wait_for_selector("#nightHistory")
    capture("historial")
    click(p,"nightReview",sid)
    wait_chart(p,"fpEquity")
    click(p,"nightExport")
    p.wait_for_selector("#nightSaved",timeout=240000)
    path = Path(p.inner_text("#nightSaved"))
    assert path.is_relative_to(LOCAL/"qa-0290")
    with ZipFile(path) as z:
        from .audit_night import verify_export
        verify_export(z)
        assert z.testzip() is None
        html = z.read("informe.html").lower()
        assert b"default-src 'none'" in html and b"<script" not in html
        assert not re.search(rb"https?://|(?:src|href)\s*=",html)
        assert "Demostración ficticia" in z.read("informe.md").decode()
        assert b"token" not in z.read("audit.json")
        assert json.loads(z.read("report.json"))["id"]==sid
    close(p)


def contrast(p):
    return p.evaluate("""() => {
      const scope=document.querySelector('dialog[open]')||document.querySelector('main');
      const ctx=document.createElement('canvas').getContext('2d',{willReadFrequently:true});
      const paint=color=>{ctx.fillStyle=color;ctx.fillRect(0,0,1,1)};
      function lum(){
        const [r,g,b]=Array.from(ctx.getImageData(0,0,1,1).data,c=>{
          let v=c/255;
          return v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4);
        });
        return .2126*r+.7152*g+.0722*b+.05;
      }
      const low=[], seen=new Set();
      let worst=21;
      for(const el of scope.querySelectorAll('*')){
        if(!el.getClientRects().length||el.closest(':disabled,svg,option,canvas,[aria-busy=true]')) continue;
        if(!el.matches('input,select')&&![...el.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())) continue;
        const colors=[];
        for(let a=el;a;a=a.parentElement) colors.unshift(getComputedStyle(a).backgroundColor);
        const fg=getComputedStyle(el).color, key=[fg,...colors].join('|');
        if(seen.has(key)) continue;
        seen.add(key);
        colors.forEach(paint);
        const bg=lum();
        paint(fg);
        const text=lum(), ratio=Math.max(bg,text)/Math.min(bg,text);
        worst=Math.min(worst,ratio);
        if(ratio<4.5) low.push([el.id||el.className||el.tagName,fg,ratio]);
      }
      return {pairs:seen.size,minimum:worst,low};
    }""")


def run(args):
    if not re.fullmatch("[a-z0-9-]{2,40}",args.label):
        raise ValueError("Etiqueta QA inválida.")
    root = location(LOCAL/"qa-0290"/args.label)
    profile = root/"profile"
    shots = root/args.case
    shots.mkdir(parents=True,exist_ok=True)
    app = Night(profile/"QuantTerminal"/"discovery")
    if args.case=="watch":
        return watch(app,args.exe,shots)
    if not (profile/"QuantTerminal"/"preferences.json").exists():
        isolated(profile)
    errors = []
    results = {}
    sid = None
    print("QA",args.case,root,flush=True)
    with launch(profile,exe=args.exe) as p:
        def capture(label,matrix=True):
            sizes = [(1366,768,1)]
            if args.matrix and matrix:
                sizes = [(w,h,s) for w,h in ((1366,768),(1920,1080)) for s in (1,1.25,1.5)]
            for w,h,s in sizes:
                session.send("Emulation.setDeviceMetricsOverride",dict(width=round(w/s),height=round(h/s),
                             deviceScaleFactor=s,mobile=False))
                key = f"{label}-{w}-{int(100*s)}"
                save = args.shots and (w==1366 and s==1 or label=="informe" and w==1920 and s==1.5)
                results[key] = inspect(p,key,shots if save else None)
                if w==1366 and s==1:
                    results[key]["contrast"] = contrast(p)
                    if results[key]["contrast"]["low"]:
                        print(key,results[key]["contrast"]["low"][:5],flush=True)
            session.send("Emulation.setDeviceMetricsOverride",dict(width=1366,height=768,deviceScaleFactor=1,mobile=False))
            stability(p)

        p.on("pageerror",lambda e:errors.append(str(e)))
        p.on("console",lambda e:errors.append(e.text[:160]) if e.type=="error" else None)
        p.context.set_offline(True)
        ready(p)
        results["native"] = p.evaluate("({w:innerWidth,h:innerHeight,dpr:devicePixelRatio,title:document.title,online:navigator.onLine,version:document.querySelector('.side-foot small').textContent})")
        assert not results["native"]["online"]
        assert __version__ in results["native"]["version"]
        if args.exe:
            assert Path(psutil.Process(p.host_pid).exe()).samefile(args.exe)
        session = viewport(p,1366,768)
        if args.light and p.locator("html").get_attribute("data-theme")=="dark":
            click(p,"theme")
        if args.advanced:
            click(p,"mode","advanced")
        try:
            if args.case in ("verify","setup","start","cancel","pause","finish","crash"):
                setup(p)
                if args.case=="verify":
                    click(p,"nightBudget","balanced")
                    click(p,"nightBudget","night")
                    p.wait_for_selector("#nightStart:enabled",timeout=90000)
                    assert "360" in p.locator("#nightCheck").inner_text()
                    assert p.locator("[data-do=nightBudget][data-value=night][aria-pressed=true]").count()==1
                    assert not request(p,"history")["items"]
                    capture("habilitada")
                    p.locator('[data-doc="guia-investigacion-nocturna.md"]').press("Enter")
                    p.wait_for_selector("article.prose")
                    assert "Antes de dormir" in p.inner_text("article.prose")
                    p.keyboard.press("Escape")
                else:
                    p.wait_for_selector("#nightCheck .note,#nightStart:enabled",timeout=90000)
                    if p.locator("#nightStart").is_disabled():
                        capture("bloqueada",False)
                    else:
                        assert "360" in p.locator("#nightCheck").inner_text()
                    synthetic(p,args)
                    capture("preparacion")
                    click(p,"nightLimits")
                    capture("limites",False)
                    close(p)
                    if args.case!="setup":
                        sid = start(p)
                        capture("progreso")
                        assert not p.locator("#nightReport,#fpEquity,#nightTable,#fpPrice").count()
                        assert "decision" not in request(p,"status",id=sid)
                        if args.case=="finish":
                            until(app,sid,lambda s:s["state"]=="completed",timeout=7200 if args.mirror else 200)
                            p.wait_for_selector("#nightReport")
                            wait_chart(p,"fpEquity")
                            capture("informe")
                        elif args.case=="crash":
                            s = until(app,sid,lambda s:s["done"]>0 and s["pending"]>0)
                            coordinator,pool = group(app,sid,args.exe)
                            coordinator.kill()
                            coordinator.wait(10)
                            assert not psutil.wait_procs(pool,timeout=10)[1]
                            p.wait_for_selector('#nightRun[data-state="interrupted"]')
                            capture("interrumpida",False)
                            assert request(p,"status",id=sid)["attempts"]>=s["attempts"]
                        else:
                            until(app,sid,lambda s:s["done"]>0)
                            group(app,sid,args.exe)
                            exit_window(p,"continue" if args.case=="start" else args.case)
            else:
                entries = app.history()
                assert entries and entries[0]["config"]["source"]=="fictitious"
                sid = entries[0]["id"]
                p.wait_for_selector("#nightBadge button")
                click(p,"nightGo")
                if args.case=="resume":
                    p.wait_for_selector("#nightRun")
                    assert request(p,"status",id=sid)["state"] in ("paused","interrupted")
                    click(p,"nightResume")
                    p.wait_for_selector("#nightRun[data-state=queued],#nightRun[data-state=running],#nightReport",
                                        timeout=30000)
                    until(app,sid,lambda s:s["state"]=="completed",timeout=240)
                    p.wait_for_selector("#nightReport")
                if args.case=="stop":
                    p.wait_for_selector("#nightRun")
                    exit_window(p,"cancel")
                if args.case=="peek":
                    from ctypes import wintypes as win
                    from .windows import _owned,user
                    from .agent_window import until as wait_native
                    p.wait_for_selector("#nightRun")
                    group(app,sid,args.exe)
                    assert not p.locator("#nightReport,#fpEquity,#nightTable,#fpPrice").count()
                    capture("reabierta",False)
                    if entries[0]["total"]==720:
                        click(p,"nightVerify")
                        p.wait_for_selector("dialog[open]",timeout=90000)
                        assert "Cadena y detalles verificados" in p.inner_text("dialog[open]")
                        close(p)
                        group(app,sid,args.exe)
                    window = win.HWND(next(h for h,c,_ in _owned(p.host_pid) if c.startswith("WindowsForms")))
                    before = request(p,"status",id=sid)["done"]
                    click(p,"nightMinimize")
                    wait_native(lambda:user.IsIconic(window))
                    until(app,sid,lambda x:x["done"]>before)
                    user.ShowWindow(window,3)
                    wait_native(lambda:user.IsZoomed(window))
                    exit_window(p,"continue")
                if args.case=="report":
                    wait_chart(p,"fpEquity")
                    review(p,sid,capture)
                if args.case=="repeat":
                    wait_chart(p,"fpEquity")
                    parent = request(p,"report",id=sid)
                    assert parent["config"]["source"]=="fictitious" and parent["total"]==120
                    click(p,"nightRepeat")
                    p.wait_for_selector("dialog[open] [data-do=nightReplicate]")
                    click(p,"nightReplicate")
                    p.wait_for_selector("#nightRun",timeout=60000)
                    current = request(p,"status")
                    assert current["parent"]==sid and current["config"]==parent["config"]
                    sid = current["id"]
                    assert sid!=parent["id"]
                    result = until(app,sid,lambda s:s["state"]=="completed",timeout=240)
                    assert result["match"] and result["result_hash"]==parent["result_hash"]
                    p.wait_for_selector("#nightReport")
                    capture("replica",False)
        except BaseException:
            if not p.is_closed():
                print("UI",p.locator("main").inner_text()[:800],"Aviso",p.locator("#toast").inner_text()[:300],flush=True)
                p.screenshot(path=shots/"error.png")
                if request(p,"status")["state"] in ACTIVE:
                    if not p.locator("dialog.night-close[open]").count():
                        click(p,"nightClose")
                        p.wait_for_selector("dialog.night-close[open]")
                    if p.locator("dialog.night-close[open]").count():
                        with p.expect_event("close",timeout=16000):
                            click(p,"nightExit","cancel")
            raise
    if sid:
        if args.case in ("start","peek"):
            s = app.request("status",dict(id=sid))
            assert s["state"] in ACTIVE
            before = s["done"]
            until(app,sid,lambda v:v["done"]>before,timeout=180)
            print("Continuó sin ventana",before,flush=True)
        else:
            until(app,sid,lambda s:s["state"] not in ACTIVE)
            s = collect(app,sid)
            expected = dict(cancel="cancelled",pause="paused",stop="cancelled",crash="interrupted").get(args.case,"completed")
            assert s["state"]==expected,s
        results["session"] = s
        print(s["state"],s["done"],s["usage"],s["bytes"],flush=True)
    results["errors"] = errors
    (shots/"checks.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf8")
    assert not errors,errors
    assert not [k for k,v in results.items() if isinstance(v,dict) and
                (v.get("missing") or v.get("clipped") or v.get("long") or v.get("contrast",{}).get("low")
                 or any(d>2 for *_,d in v.get("canvases",[])))]
    print("Controles OK",len(results)-1,flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("case",choices=["setup","verify","start","pause","cancel","finish","resume","stop","report",
                                        "watch","crash","peek","repeat"])
    parser.add_argument("--exe",type=Path)
    parser.add_argument("--profile",default="saving",choices=["saving","balanced","intensive"])
    for flag in ("matrix","light","advanced","shots","mirror"):
        parser.add_argument("--"+flag,action="store_true")
    run(parser.parse_args())


if __name__=="__main__":
    main()
