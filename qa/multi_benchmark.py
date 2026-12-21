"""Presupuesto medido en sintéticos con el coordinador, cuotas y SQLite."""
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from quant_terminal.discovery.alpha.runtime import create, _commands, transition, usage_of
from quant_terminal.discovery.journal import _open
from quant_terminal.discovery.multi import contract as c
from quant_terminal.discovery.multi.runner import Runner
from quant_terminal.discovery.resources import hardware


def run(folder):
    spec = c.experiment(dict(source="synthetic",scenario="common"),"balanced")|dict(benchmark=True)
    log = create(folder,spec,hardware(folder),c=c)
    _commands(log)
    transition(log,"queued",token=uuid4().hex,limits=log.meta["budget"],usage=usage_of(log))
    if Runner(log,monotonic()).run():
        raise RuntimeError(log.events[-1])
    groups = defaultdict(list)
    for e in log.events:
        if e.get("rank"):
            groups[e["rank"]["step"]].append(e["performance"])
    with closing(_open(log.path)) as db:
        payload = db.execute("SELECT sum(length(payload)) FROM events WHERE slot GLOB 'i?-*'").fetchone()[0]
    stats = log.detail("report")["stats"]
    assert stats["done"]==180 and set(groups)=={5,15,60,240}
    return dict(config=spec,versions=log.slots["panel"]["identity"]["versions"],usage=usage_of(log),
                workers=log.meta["budget"]["workers"],stats=stats,bytes=log.path.stat().st_size,payload=payload,
                cost={step:dict(n=len(group),wall=sum(p["wall"] for p in group),
                               cpu=sum(p["cpu"] for p in group)) for step,group in groups.items()})


if __name__=="__main__":
    with TemporaryDirectory(prefix="ASD05-") as temp:
        result = run(Path(temp))
        print(json.dumps(result,indent=2))
