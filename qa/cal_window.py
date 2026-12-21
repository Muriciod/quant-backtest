"""Recorrido real del WebView2 con perfil desechable y solo la muestra de comprobación."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import psutil

from quant_terminal.discovery.alpha.runtime import ACTIVE
from quant_terminal.discovery.diagnosis.runtime import Diagnosis
from quant_terminal.discovery.journal import ids, location
from .agent import close, isolated
from .alpha_window import check
from .multi_window import prepare, workers
from .night import click, until
from .window import LOCAL, _close, launch


def verify_export(p,app,kind,full=False):
    click(p,"calExport","full" if full else "report")
    p.wait_for_selector("#calTransfer [data-do=calFolder]",timeout=60000)
    text = p.inner_text("#calTransfer strong")
    path, = [f for f in app.root.glob("*.zip") if f.name in text]
    with ZipFile(path) as archive:
        hashes = dict(line.split("  ",1)[::-1] for line in archive.read("SHA256SUMS").decode().splitlines())
        assert set(hashes)==set(archive.namelist())-{"SHA256SUMS"}
        for key,h in hashes.items():
            raw = archive.read(key)
            assert sha256(raw).hexdigest()==h and b"Users" not in raw and b"AppData" not in raw
        assert {"resumen.md","decision.json","protocolo.md","configuracion.json"}<=hashes.keys()
        assert ("lotes.jsonl" in hashes)==full
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["full"]==full and manifest["study"]==("ASD-05" if kind=="audit" else "CAL-032")
    assert path.stem.endswith(sha256(path.read_bytes()).hexdigest()[:24])
    p.checks[kind+("-full" if full else "-compact")] = path.stat().st_size


def examples(p,folder,args,case):
    click(p,"calTrace",case)
    p.wait_for_selector("#calTrace")
    assert p.input_value("#fpCalCase")==case
    click(p,"calFold","2")
    check(p,folder,"detalle" if case=="both" else "seleccion",True)
    if args.advanced:
        if case=="interaction":
            p.select_option("#fpCalAsset","ETH")
            mixed = p.locator('#calPage tr').filter(has_text="0.32.0 · 18")
            assert "BTC + cruce EMA en 5 activos" in mixed.inner_text()
            click(p,"calReset")
        p.locator(".cal-cells details summary").first.press("Enter")
        stages = p.locator(".cal-cells details[open] tbody tr td:first-child").all_text_contents()
        assert stages[:5]==["Patrón","Patrón vigente","Disparador","Activo y lado","Contexto"],stages
        assert stages[-2:]==["Señal aprobada","Ejecución"]
        assert "Primera apertura posible" in p.inner_text(".cal-cells details[open]")
        p.locator("details:has(> .cal-rule) > summary").first.press("Enter")
        assert "Umbral bruto" in p.locator("details[open] .cal-rule").first.inner_text()
        for field in ("Engine","Direction","Asset","Step","Family","Model","Checks","Stage"):
            sel = "#fpCal"+field
            p.select_option(sel,index=1)
            assert p.input_value(sel)
        click(p,"calReset")
    p.select_option("#fpCalCase","hidden")
    p.wait_for_function("document.querySelector('#calTrace')?.innerText.includes('oculta')")
    click(p,"calTab","compare")
    p.wait_for_selector("#calCompare")


def setup(p,folder):
    if p.locator("[data-do=calHistory]").count():
        click(p,"calHistory")
    click(p,"calSetup")
    p.wait_for_selector("#calStart:enabled")
    click(p,"calMode","night")
    p.wait_for_selector("#calStart:enabled")
    assert "nocturno" in p.inner_text("#calStart")
    check(p,folder,"listo",True)
    click(p,"calStart")
    p.wait_for_selector("dialog[open] [data-do=calConfirm]")
    close(p)
    click(p,"calMode","test")
    p.wait_for_selector("#calStart:enabled")
    check(p,folder,"plan",True)
    assert p.inner_text("#calStart")=="Iniciar comprobación" and "180" in p.inner_text("#calPlan")
    click(p,"calStart")
    p.wait_for_selector("#calRun[data-state=running]",timeout=30000)
    check(p,folder,"progreso")


def pilot(p,folder,app,args):
    click(p,"calHome")
    p.wait_for_selector("#calCompare")
    assert "354" in p.inner_text("#calCompare")
    assert "105 / 170" in p.inner_text("#calCompare")
    p.locator('#calPage [data-doc="guia-cal-032.md"]').press("Enter")
    p.wait_for_selector("article.prose")
    assert "Exportar ZIP compacto" in p.inner_text("article.prose")
    close(p)
    check(p,folder,"informe",True)
    verify_export(p,app,"pilot")
    examples(p,folder,args,"interaction")
    click(p,"calTab","audit")
    p.wait_for_selector("#calAudit")
    assert "203" in p.inner_text("#calAudit") and "101" in p.inner_text("#calAudit")
    for scope in ("Solo generalista","Solo especialista","Especialista + cruce generalista"):
        assert scope in p.inner_text("#calPage")
    check(p,folder,"audit",True)
    p.screenshot(path=folder/"audit.png",animations="disabled",scale="css")
    verify_export(p,app,"audit")
    click(p,"calTab","history")
    assert not list(ids(app.root))


def run(args):
    folder = location(LOCAL/"qa-cal032"/("Ventana "+uuid4().hex[:12]))
    print(folder,flush=True)
    profile = folder/"perfil aislado"
    isolated(profile)
    app = Diagnosis(profile/"QuantTerminal"/"discovery")
    checks,errors = {},[]
    with launch(profile,exe=args.exe,missing=True) as p:
        prepare(p,args,checks,errors)
        pilot(p,folder,app,args)
        setup(p,folder)
        s = app.request("status",{})
        sid = s["id"]
        assert s["config"]["preset"]=="test" and s["progress"]["search"][1]==360
        until(app,sid,lambda r:r["attempts"]>0)
        processes = workers(app,sid)
        _close(p.host_pid)
        p.wait_for_selector("dialog.night-close[open]")
        with p.expect_event("close",timeout=25000):
            click(p,"calExit",args.mode)
    s = until(app,sid,lambda r:r["state"] not in ACTIVE)
    assert s["state"]=={"pause":"paused","continue":"completed","cancel":"cancelled"}[args.mode],s
    checks["closed_after"] = s["progress"]["search"][0]
    assert not psutil.wait_procs(processes,timeout=12)[1]
    with launch(profile,exe=args.exe,missing=True) as p:
        prepare(p,args,checks,errors)
        click(p,"calHistory")
        click(p,"calOpen",sid)
        if args.mode=="pause":
            click(p,"calResume")
            p.wait_for_selector("#calRun[data-state=running]",timeout=30000)
            until(app,sid,lambda r:r["attempts"]>s["attempts"])
            processes.extend(workers(app,sid))
        if args.mode!="cancel":
            final = until(app,sid,lambda r:r["state"]=="completed")
            p.wait_for_selector("#calCompare",timeout=30000)
            assert final["progress"]["search"]==[360,360]
            check(p,folder,"breve",True)
            examples(p,folder,args,"both")
            verify_export(p,app,"test")
            verify_export(p,app,"test",True)
            checks.update(fingerprint=final["result_hash"],seconds=final["usage"]["seconds"])
        else:
            p.wait_for_selector("#calRun[data-state=cancelled]")
            assert not p.locator("#calCompare").count()
    assert not errors,errors
    assert not psutil.wait_procs(processes,timeout=12)[1]
    assert list(ids(app.root))==[sid]
    checks.update(mode=args.mode,stopped=len(processes))
    (folder/"checks.json").write_text(json.dumps(checks,indent=2),encoding="utf8")
    print("OK",args.mode,checks.get("fingerprint"),checks["stopped"],"procesos cerrados",flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode",choices=["pause","continue","cancel"],default="pause")
    parser.add_argument("--exe",type=Path)
    parser.add_argument("--light",action="store_true")
    parser.add_argument("--advanced",action="store_true")
    run(parser.parse_args())
