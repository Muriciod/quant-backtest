"""ASD-03. Solo trayectorias ficticias de la lista previa. No admite fuentes ni semillas externas."""
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
import json
from math import sqrt
import multiprocessing as mp
from pathlib import Path
import shutil
from statistics import NormalDist
from threading import Thread
from time import monotonic, process_time

import psutil

from quant_terminal.discovery.adaptive import campaign, panel
from quant_terminal.discovery.adaptive.contract import BUDGET, CALIBRATION as C, PROTOCOL, RECIPE_SHA, experiment
from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.journal import Journal, location
from quant_terminal.discovery.resources import MIB, hardware
from quant_terminal.discovery.workers import _watch, initialize

DESIGN = [(name,seed) for seed in C["seeds"] for name in C["scenarios"]]
DIAGNOSTIC = ("positive", C["diagnostic_seed"])
ROOT = Path.home()/"QuantBacktest"/"ASD-03"


def interval(hits,n):
    if not 0 <= hits <= n or n <= 0:
        raise ValueError("Recuento binomial inválido.")
    z = NormalDist().inv_cdf(1-(1-C["family_confidence"])/(2*len(C["scenarios"])))
    rate = hits/n
    center = hits+z*z/2
    half = z*sqrt(n*rate*(1-rate)+z*z/4)
    adjusted = (hits+.5)/(n+1)
    return dict(hits=hits,n=n,rate=rate,mcse=sqrt(adjusted*(1-adjusted)/n),
                lower=max(0,(center-half)/(n+z*z)),upper=min(1,(center+half)/(n+z*z)))


def _utc():
    return datetime.now(UTC).isoformat()


def _save(path, value):
    with path.open("x",encoding="utf8",newline="\n") as f:
        json.dump(value,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write("\n")


def trajectory(name,seed,root):
    demo = (name,seed)==DIAGNOSTIC
    if not demo and (name,seed) not in DESIGN:
        raise ValueError("Semilla o generador no registrados.")
    config = experiment(dict(source="fictitious",design="demo" if demo else "mirror",seed=seed,scenario=name))
    start, cpu = monotonic(),process_time()
    meta = dict(config=config,budget={"storage":80},protocol=PROTOCOL,recipe=RECIPE_SHA)
    log = Journal.create(root,meta)
    data = panel.assemble(config,panel.synthetic(config))
    log.append("inputs",hashes=data.hashes)
    phases = Counter()
    cut = None
    for jobs in campaign.plan(log):
        if cut is None or len(cut.opens)!=jobs[0]["end"]:
            cut = data.prefix(jobs[0]["end"])
        for j in jobs:
            before = process_time()
            campaign.dispatch(log,j,dict(cpu=before-cpu,seconds=monotonic()-start),log.id)
            result = campaign.evaluate(cut,j)
            campaign.commit(log,j,result,dict(cpu=process_time()-cpu,seconds=monotonic()-start),compact=True)
            phases[j["stage"]] += process_time()-before
    log.append("completed",fingerprint=digest(campaign.fingerprints(log)))
    check = Journal.load(root,log.id,verify=True)
    if (next(campaign.plan(check),None) or check.events[-1]["fingerprint"]!=digest(campaign.fingerprints(check))
            or sum(e["kind"]=="training" for e in check.events)!=sum(e["kind"]=="finished" for e in check.events)):
        raise ValueError("No se reproduce el prefijo íntegro.")
    summary = campaign.results(check)
    outer = summary["outer"]
    resolved = all(m["net"]>0 and m["excess"]>0 and not m["risk"] and m["count"]>=6
                   and m["days"]>=3 and (m["concentration"] or 0)<=.6 for m in outer)
    candidate = resolved and sum(m["adverse"] for m in outer)>0
    if candidate != summary["decision"]["candidate"]:
        raise ValueError("Decisión conjunta inconsistente.")
    return dict(name=name,seed=seed,hash=check.events[-1]["fingerprint"],candidate=candidate,
                pruned=summary["pruned"],evaluated=summary["evaluated"],fits=summary["fits"],
                operations=summary["operations"],predictions=summary["predictions"],simulations=summary["simulations"],
                cash=summary["selected"].count(None),selected=summary["selected"],favorable=summary["favorable"],
                long=sum(m["long"] for m in outer),short=sum(m["short"] for m in outer),
                risk=sum(m["risk"] for m in outer),costs_usdt=sum(10000*m["costs"] for m in outer),
                false_partial=name=="partial" and candidate and sum(map(Decimal,summary["first_asset_usdt"]))<=0,
                seconds=monotonic()-start,cpu=process_time()-cpu,phases=dict(phases),bytes=log.path.stat().st_size)


def summarize(rows):
    if len({(r["name"],r["seed"]) for r in rows})!=len(rows):
        raise ValueError("Trayectoria duplicada.")
    out = {}
    for name in C["scenarios"]:
        sample = [r for r in rows if r["name"]==name]
        if sample:
            out[name] = dict(candidate=interval(sum(r["candidate"] for r in sample),len(sample)),
                             any_favorable=sum(r["favorable"]>0 for r in sample),cash=sum(r["cash"] for r in sample),
                             false_partial=sum(r["false_partial"] for r in sample))
    return out


def _init():
    Thread(target=_watch,args=(mp.parent_process(),),daemon=True).start()
    initialize(1,True)


def run(diagnostic=False):
    root = location(ROOT/("diagnostic" if diagnostic else "calibration"))
    design = [DIAGNOSTIC] if diagnostic else DESIGN
    hw = hardware(root)
    cap = min(hw["ram"]//2,7*hw["available"]//10)
    workers = min(len(design),4,hw["physical"],(cap-1024)//768)
    if workers<1 or hw["free"]<10240:
        raise ValueError("Recursos insuficientes para la calibración.")
    if not diagnostic:
        prior = json.loads((location(ROOT/"diagnostic")/"summary.json").read_bytes())
        if prior["done"]!=1 or prior["failed"] or prior["recipe"]!=RECIPE_SHA:
            raise ValueError("Falta completar el diagnóstico.")
    else:
        prior = dict(cpu=0,wall=0,bytes=0)
    start = monotonic()
    root.mkdir(parents=True,exist_ok=False)
    versions = initialize()
    info = dict(utc=_utc(),design=design,recipe=RECIPE_SHA,protocol=PROTOCOL,versions=versions,
                workers=workers,hardware=hw,script=sha256(Path(__file__).read_bytes()).hexdigest())
    _save(root/"design.json",info)
    parent = psutil.Process()
    pending,spent,results,failed = {},{},{},{}
    peak = started = 0
    stop = "completa"
    progress = -60
    try:
        with mp.get_context("spawn").Pool(workers,initializer=_init) as pool:
            while len(results)+len(failed)<len(design):
                memory = 0
                for proc in (parent,*parent.children()):
                    with proc.oneshot():
                        times = proc.cpu_times()
                        spent[proc.pid] = times.user+times.system
                        memory += proc.memory_info().rss
                peak = max(peak,memory)
                wall = monotonic()-start
                cpu = sum(spent.values())
                if (wall+prior["wall"]>=BUDGET["calibration_wall_s"]-60 or
                    cpu+prior["cpu"]>=BUDGET["calibration_cpu_s"]-300 or
                    memory>cap*MIB or psutil.virtual_memory().available<1024*MIB or
                    shutil.disk_usage(root).free<(8192+64)*MIB or
                    prior["bytes"]+len(design)*81*MIB>2048*MIB):
                    stop = "presupuesto"
                    break
                while started<len(design) and len(pending)<workers:
                    name,seed = design[started]
                    key = f"{name}-{seed}"
                    path = root/key
                    path.mkdir()
                    _save(path/"start.json",dict(utc=_utc(),scenario=name,seed=seed))
                    pending[key] = pool.apply_async(trajectory,(name,seed,path))
                    started += 1
                ready = [k for k,v in pending.items() if v.ready()]
                for key in ready:
                    try:
                        results[key] = pending.pop(key).get()
                        _save(root/key/"result.json",results[key])
                    except Exception as exc:
                        failed[key] = type(exc).__name__
                        _save(root/key/"error.json",dict(message=str(exc)[:500],utc=_utc()))
                        print(key,failed[key],str(exc)[:140],flush=True)
                if failed:
                    stop = "fallo técnico"
                    break
                if ready or wall-progress>60:
                    print(f"{len(results)}/{len(design)} · {cpu:.1f} s CPU · {wall:.1f} s pared · {peak/MIB:.1f} MiB",flush=True)
                    progress = wall
                if pending:
                    next(iter(pending.values())).wait(.25)
    finally:
        rows = [results[k] for k in sorted(results)]
        t = parent.cpu_times()
        spent[parent.pid] = t.user+t.system
        report = dict(recipe=RECIPE_SHA,protocol=PROTOCOL,design_sha=digest(info),versions=versions,
                      started=info["utc"],finished=_utc(),workers=workers,peak=peak,done=len(rows),
                      pending=list(pending),failed=failed,stop=stop,calibration="inconclusa",
                      cpu=sum(spent.values()),wall=monotonic()-start,scenarios=summarize(rows),rows=rows,
                      bytes=sum(f.stat().st_size for f in root.rglob("*") if f.is_file()))
        _save(root/"summary.json",report)
    if stop!="completa":
        raise SystemExit("No sustituir intentos. Revisar el registro conservado.")


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--diagnostic",action="store_true")
    run(parser.parse_args().diagnostic)
