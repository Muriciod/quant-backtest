"""Perfiles ASD-07 con datos ficticios y la misma cola de modelos y lotes."""
from pathlib import Path
from statistics import harmonic_mean
from time import monotonic, thread_time
from uuid import uuid4

import psutil

from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.journal import location
from quant_terminal.discovery.lab import mechanisms, plan, report, research, study
from quant_terminal.discovery.resources import hardware

TOTAL = 523


def warmup(c):
    """Una misma cola técnica previa garantiza que la comparación pequeña incluya ajuste y reúso."""
    for model in c["models"][1:]:
        for family in mechanisms.CATALOG:
            j = mechanisms.anchor(c, family, "swing", 240)
            j["rule"]["assets"] = ["ETH"]
            yield j | dict(model=model, why="Filtro técnico de "+model)


def measure(folder, workers):
    proc = psutil.Process()
    before = proc.io_counters()
    busy_start = psutil.cpu_percent(.25)
    started = monotonic()
    cpu = thread_time()
    c = plan.configure(dict(source="synthetic", mode="local", trials=TOTAL, workers=workers,
        ram=3072, storage=256, seconds=1800, duration="explore"))
    log = study.create(folder,c)
    session = study.Study(log, lambda:"", lambda _:None)
    jobs = list(warmup(c))
    session.propose(jobs+[ctrl for j in jobs for ctrl in research.contrasts(c,j)])
    setup_cpu = thread_time()-cpu
    session.run()
    assert session.phase=="completed", log.events[-1]
    closed = monotonic()
    cpu = thread_time()
    checked = study.load(folder, log.id, True)
    seal = checked.slots["selection"]
    assert session.attempts==session.counts["done"]==TOTAL-3+len(seal["selected"])
    assert not session.calls and session.counts["batches"]>=1
    assert session.counts["fits_ok"] and session.telemetry["hits"]
    assert not any(e["kind"] == "proposed" for e in log.events[seal["seq"]:])
    assert not any(e.get("stage") == "outer" for e in log.events[:seal["seq"]])
    compact = report.export(checked)
    assert report.verify(compact)["hash"] == log.result_hash
    elapsed = monotonic()-started
    busy = psutil.cpu_percent()
    cpu_s = setup_cpu+session.usage["cpu"]+thread_time()-cpu
    after = proc.io_counters()
    info = report.totals(checked)
    traces = {}
    for key, e in checked.slots.items():
        if e["kind"]=="finished":
            detail = checked.detail(key)
            detail.pop("seconds")
            assert digest(detail)==e["row"]["economic_sha"]
            traces[key] = digest(detail)
    assert digest(traces)==info["economic_sha"]
    assert session.rows==study.projected_rows(checked)
    decisions = digest([seal["selected"],seal["decisions"],[plan.key(j) for j in session.jobs.values()]])
    peak = max(e.get("usage",{}).get("memory",0) for e in log.events)
    return dict(workers=workers, wall=elapsed, export_s=elapsed-(closed-started), cpu_s=cpu_s,
        busy_start_pct=busy_start, busy_pct=busy, cores=cpu_s/elapsed,
        peak_mib=peak, writes=after.write_count-before.write_count, write_bytes=after.write_bytes-before.write_bytes,
        diary=log.path.stat().st_size, compact=compact.stat().st_size,
        trials=session.attempts, trials_min=60*session.attempts/elapsed, proposals=session.proposals,
        simulations_min=60*session.counts["simulations"]/elapsed, counts=session.counts,
        timings=dict(session.telemetry), decisions=decisions,economic=digest(traces))


def main():
    folder = location(Path.home()/"QuantBacktest"/"QA-034"/("scale-"+uuid4().hex[:10]))
    machine = hardware(folder)
    measurements = []
    for i, workers in enumerate((1,2,4,4,2,1)):
        one = measure(folder,workers)
        if measurements:
            assert all(one[k]==measurements[0][k] for k in ("trials","counts","decisions","economic"))
        measurements.append(one)
        print(i+1,canonical(one),flush=True)
    rates = {str(n):harmonic_mean(x["trials_min"] for x in measurements if x["workers"]==n) for n in (1,2,4)}
    # Dos rondas no separan ganancias pequeñas del ruido. Priorizar el menor perfil a menos de 5 % del mejor.
    best = min(int(n) for n,rate in rates.items() if rate>=.95*max(rates.values()))
    sample = dict(hardware=machine, runs=measurements, rates=rates, best=best)
    with (folder/"benchmark.json").open("x", encoding="utf8") as f:
        f.write(canonical(sample)+"\n")
    print("Perfil comparable",rates,"en",folder)


if __name__=="__main__":
    main()
