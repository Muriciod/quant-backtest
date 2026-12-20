"""Medición registrada con reloj espejo y precios ficticios. No acepta parámetros de mercado."""
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
from statistics import mean, median, quantiles
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from quant_terminal.discovery.alpha import campaign, contract as c
from quant_terminal.discovery.alpha.runner import Runner
from quant_terminal.discovery.adaptive.runtime import _commands, transition
from quant_terminal.discovery.journal import Journal, _open
from quant_terminal.discovery.resources import hardware
from quant_terminal.discovery.status import usage_of


def stats(values):
    return dict(n=len(values),mean=mean(values),p50=median(values),
                p90=quantiles(values,n=10,method="inclusive")[8] if len(values)>1 else values[0])


def measure(log):
    grouped = defaultdict(list)
    timings = {}
    counter = defaultdict(int)
    for e in log.events:
        if e["kind"]=="finished":
            perf = e["performance"]
            for k in ("hits","misses","fits","predictions"):
                counter[k] += perf[k]
            if e["rank"]:
                timings[e["key"]] = perf
        if e["kind"]=="proposed":
            print(e["key"],e["at"],flush=True)
    before = monotonic()
    for key,row in campaign.trials(log):
        r = row["rule"]
        for group in ("family","model","step"):
            grouped[f"{group}-{r[group]}"].append(timings[key])
        grouped["first" if r["ordinal"]<=80 else "short"].append(timings[key])
        grouped["pruned" if row["pruned"] else "complete"].append(timings[key])
    cost = {k:{a:stats([v[a] for v in values]) for a in ("wall","cpu")} for k,values in grouped.items()}
    query = monotonic()-before
    with closing(_open(log.path)) as db:
        sizes = [n for n, in db.execute("SELECT length(payload) FROM events WHERE slot GLOB 'i?-*' ORDER BY seq")]
    assert len(sizes)==720 and log.events[-1]["kind"]=="completed"
    return dict(config=log.meta["config"],versions=log.slots["panel"]["identity"]["versions"],
                workers=log.meta["budget"]["workers"],usage=usage_of(log),measured=cost,cache=counter,
                counts=log.detail("report")["stats"]["totals"],query_s=query,
                journal_bytes=log.path.stat().st_size,blob_bytes={n:sum(sizes[:n]) for n in (80,240,480,720)},
                fingerprint=campaign.fingerprint(log))


def run(root):
    from quant_terminal.discovery.alpha.runtime import create
    spec = c.experiment(dict(source="synthetic",scenario="positive"),"balanced")|dict(benchmark=True)
    log = create(root,spec,hardware(root))
    _commands(log)
    transition(log,"queued",token=uuid4().hex,limits=log.meta["budget"],usage=usage_of(log))
    if Runner(log,monotonic()).run():
        raise RuntimeError(log.events[-1])
    return measure(log)


if __name__=="__main__":
    path = Path("results/discovery-0.30.0/benchmark.json")
    if path.exists():
        raise SystemExit("Medición ya registrada. Conservá el original y usá otra ruta para una réplica.")
    with TemporaryDirectory(prefix="ASD04-") as folder:
        result = run(Path(folder))
        with path.open("x",encoding="utf8") as f:
            json.dump(result,f,ensure_ascii=False,indent=2)
        print(result["usage"],result["counts"])
