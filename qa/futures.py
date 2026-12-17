"""Interacción WebView2 real. Los ensayos iniciados por QA son exclusivamente ficticios."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .agent import isolated, close
from .discovery import open_lab, request, wait_state
from .review import inspect, wait_chart, go, stability
from .window import launch, viewport


def enter(p):
    open_lab(p)
    groups = p.locator("[data-do=dlPick][data-group=features]")
    offered = groups.evaluate_all("xs=>xs.map(b=>b.dataset.value)")
    assert set(offered) == set(request(p,"options")["features"]) == {"price","activity","structure","relative"}, offered
    toggle = p.locator("[data-do=dlMarket][data-value=futures]")
    assert toggle.count() == 1, "Falta Futuros perpetuos en Discovery Lab"
    toggle.press("Enter")
    p.wait_for_selector("#fpSetup")
    p.click("#bar [data-do=glossary]")
    p.locator("#searchList summary").get_by_text("Candidato",exact=True).click()
    criterion = p.locator("#searchList details[open]").inner_text()
    assert "tres exteriores" in criterion and "adverso" in criterion, criterion
    close(p)
    p.click("[data-do=fpLimits]")
    assert "2.000.000" in p.locator("dialog").inner_text()
    close(p)
    assert "10.000" in p.locator("#fpSetup").inner_text()
    assert request(p,"status")["state"] == "idle"


def tab(p,name):
    p.click(f'[data-do=fpTab][data-value="{name}"]')
    p.wait_for_selector(f'[data-do=fpTab][data-value="{name}"][aria-pressed=true]')


def tour(p, folder, args):
    errors,checks = [],{}
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console",lambda e: errors.append(e.text[:180]) if e.type == "error" else None)
    session = viewport(p,1366,768)
    enter(p)
    if args.light:
        p.click("#bar [data-do=theme]")
    if args.advanced:
        p.click("#bar [data-do=mode][data-value=advanced]")
    p.wait_for_selector("#fpSetup")
    def check(label, matrix=True):
        sizes = [(1366,768,1)]
        if args.matrix and matrix:
            sizes += [(1366,768,1.25),(1366,768,1.5),(1920,1080,1),(1920,1080,1.25),(1920,1080,1.5)]
        for w,h,s in sizes:
            session.send("Emulation.setDeviceMetricsOverride",dict(width=round(w/s),height=round(h/s),
                         deviceScaleFactor=s,mobile=False))
            name = f"{label}-{w}-{round(s*100)}"
            checks[name] = inspect(p,name,folder)
        session.send("Emulation.setDeviceMetricsOverride",dict(width=1366,height=768,deviceScaleFactor=1,mobile=False))

    check("01-inicio")
    p.locator("#fpStudy").press("Enter")
    wait_chart(p,"fpEquity")
    assert "efectivo" in p.locator("#fpVerdict").inner_text().lower()
    assert "7 tuvieron algún corte favorable" in p.locator("#fpPanel").inner_text()
    assert p.locator("#fpPeriods tbody tr").count() == 3
    assert "812,16" in p.locator("#fpPeriods").inner_text()
    assert request(p,"status")["state"] == "idle"
    check("02-estudio")
    p.click("[data-do=fpReceipt]")
    assert "8ea8c155ecba9e4c" in p.locator("dialog").inner_text()
    close(p)
    p.click("[data-do=fpAxis][data-value=drop]")
    p.wait_for_function("document.querySelector('#fpRef')?.textContent.includes('%')")
    check("02-caida",False)
    p.locator("#fpEquity").press("ArrowLeft")
    stability(p)
    p.click("[data-do=fpFold][data-value='2']")
    p.wait_for_selector("#fpPanel[data-fold='2']")
    assert "812" in p.locator("#fpPanel").inner_text()
    p.locator("#fpPanel details").evaluate("e=>e.open=true")
    p.locator("#fpPanel details").scroll_into_view_if_needed()
    check("02-costos")
    tab(p,"rules")
    p.wait_for_selector("#fpReasons")
    check("03-descartes")
    tab(p,"decisions")
    wait_chart(p,"fpPrice")
    assert not p.locator("#fpOutcome").count()
    examples = p.locator("[data-do=fpExample]").evaluate_all("xs=>xs.map(b=>b.dataset.value)")
    assert examples == ["e0-0-0", "i0-1-0-2", "i0-1-0-22"], examples
    p.click("[data-do=fpExample][data-value=i0-1-0-22]")
    p.wait_for_selector("#fpDecision[data-sample=i0-1-0-22]")
    assert "NEAR" in p.locator("#fpDecision").inner_text()
    check("04-decision")
    p.locator("#fpReveal").press("Enter")
    p.wait_for_selector("#fpOutcome")
    assert "52,29" in p.locator("#fpOutcome").inner_text()
    check("05-desenlace")
    p.click("[data-do=fpExample][data-value=i0-1-0-2]")
    p.wait_for_selector("#fpDecision[data-sample=i0-1-0-2]")
    assert not p.locator("#fpOutcome").count()
    p.click("#fpReveal")
    assert "110,72" in p.locator("#fpOutcome").inner_text()
    tab(p,"funded")
    p.wait_for_selector("#fpFunding")
    assert "pendiente" in p.locator("#fpFunding").inner_text().lower()
    check("06-fondeo")
    p.click("[data-do=fpHelp]")
    assert "Sobreajuste" in p.locator("dialog[open]").inner_text()
    close(p)
    p.click("[data-do=fpNew]")
    p.wait_for_selector("#fpSetup")
    if request(p,"options")["futures"]["available"]:
        p.click("#fpReplay:enabled")
        p.wait_for_selector("dialog[open]")
        assert not p.locator("dialog select,dialog input").count()
        close(p)
    else:
        assert p.is_disabled("#fpReplay")
    assert request(p,"history")["total"] == 0
    if args.quick:
        assert not errors,errors
        return checks
    p.fill("#fpSeed","-1")
    assert p.is_disabled("#fpTrial")
    p.select_option("#fpScenario","positive")
    p.select_option("#fpProfile","saving")
    p.fill("#fpSeed","28057")
    p.click("#fpTrial")
    p.wait_for_function("Number(document.querySelector('#dlRun')?.dataset.done)>0")
    assert request(p,"status")["rows"] == []
    p.click("#dlPause")
    paused = wait_state(p,"paused")
    assert not paused["workers"] and paused["config"]["seed"] == 28057
    check("07-pausa")
    go(p,"home")
    go(p,"discovery")
    p.click("#dlResume")
    finished = wait_state(p,"completed")
    assert finished["id"] == paused["id"] and finished["done"] == 51
    wait_chart(p,"fpEquity")
    check("08-simulacion")
    p.click("[data-do=dlVerify]")
    assert finished["result_hash"] == p.locator("#dlDigest").inner_text()
    details = p.locator("dialog details")
    details.evaluate_all("xs=>xs.forEach(e=>e.open=true)")
    verified = p.locator("dialog").inner_text()
    assert "10.000 USDT" in verified and "undefined" not in verified and "5.000 por activo" not in verified
    close(p)
    tab(p,"rules")
    p.wait_for_selector("[data-do=fpInside]")
    check("08-reglas")
    p.click("[data-do=fpInside][data-value='1']")
    p.wait_for_selector("#fpPick")
    assert p.input_value("#fpKey") == "i0-1"
    p.select_option("#fpPeriod","1")
    p.wait_for_selector("#fpReveal")
    p.select_option("#fpAsset","ETHUSDT")
    p.wait_for_selector("#fpReveal")
    assert "ETHUSDT" in p.locator("#fpDecision").inner_text()
    p.click("[data-do=fpPage][data-value='40']")
    p.wait_for_selector("#fpReveal")
    assert int(p.input_value("#fpPick")) >= 40
    tab(p,"decisions")
    p.wait_for_selector("#fpPick")
    p.select_option("#fpKind","trade")
    p.wait_for_function("document.querySelector('#fpPick')?.options.length>1")
    p.locator("#fpPick").press("ArrowDown")
    p.click("#fpReveal")
    p.wait_for_selector("#fpOutcome")
    check("09-ejecucion")
    tab(p,"funded")
    p.fill("#fpTarget","5")
    p.click("#fpApply")
    p.wait_for_selector("#fpFunding[data-target='5']")
    check("10-perfil")
    p.click("[data-do=fpDefault]")
    p.wait_for_selector("#fpFunding[data-target='8']")
    p.click("[data-do=dlHistory]")
    p.wait_for_selector("#dlHistory")
    assert "perpetuos" in p.locator("#dlHistory").inner_text().lower()
    p.click("[data-do=dlReview]")
    p.click("[data-do=dlExport]")
    p.wait_for_selector("#dlSaved")
    with ZipFile(p.locator("#dlSaved").inner_text()) as z:
        assert z.testzip() is None and "decisions.csv" in z.namelist()
        assert {"trades.csv","experiment.json","summary.csv"} <= set(z.namelist())
    close(p)
    assert not errors, errors
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--exe",type=Path)
    for flag in ("quick","matrix","light","advanced","accessible"):
        parser.add_argument("--"+flag,action="store_true")
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(exist_ok=False,parents=True)
    with TemporaryDirectory(prefix="QA perpetuos ") as profile:
        isolated(Path(profile),accessible=args.accessible)
        with launch(profile,args.exe) as p:
            try:
                checks = tour(p,folder,args)
            except Exception:
                p.screenshot(path=folder/"failure.png")
                print(p.locator("#toast").text_content(),flush=True)
                state = request(p,"status")
                if state["state"] in ("running","pausing"):
                    request(p,"cancel",id=state["id"])
                    p.wait_for_function("async()=>!(await window.pywebview.api.request('discovery_status',{})).data.workers.length")
                raise
    (folder/"checks.json").write_text(json.dumps(checks,indent=2),encoding="utf8")
    assert all(not (x["long"] or x["missing"] or x["clipped"]) for x in checks.values())
    assert all(d <= 2 for info in checks.values() for _,_,_,d in info["canvases"])
    print(len(checks),"capturas verificadas de futuros")


if __name__ == "__main__":
    main()
