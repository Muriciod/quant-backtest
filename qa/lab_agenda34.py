"""Prueba seca del planificador. No abre precios, no simula y no mide rentabilidad."""
from collections import Counter
from itertools import cycle

from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.lab import mechanisms, plan, research


def check():
    config = plan.configure({})
    memory = research.Memory(config)
    proposed, primary, generations = 0, set(), Counter()
    identities = {}
    causes = cycle("ABCDEGH")
    order = []
    while True:
        jobs, state = memory.batch()
        if not jobs:
            break
        assert 0 < len(jobs) <= 1000 and state["index"] == memory.index
        proposed += len(jobs)
        for job in jobs:
            rule = job["rule"]
            plan.allowed(rule,config)
            key = plan.key(job)
            ordinal = identities.setdefault(key,len(identities)+1)
            if job["control"] or ordinal in primary:
                continue
            primary.add(ordinal)
            generations[job.get("generation",0)] += 1
            # Respuestas artificiales, alternadas para ejercitar todos los caminos de diagnóstico.
            signal = digest([rule["long"],rule["short"],rule["step"],rule["assets"],rule["direction"]])
            row = dict(phase="inner",candidate=True,count=1,family=rule["id"],step=rule["step"],
                style=rule["style"],signature=key,signals=signal,edge=dict(causes=[next(causes)]),
                ordinal=ordinal,score=(ordinal*17)%53)
            memory.observe(row,job)
            order.append([ordinal,job["parent"],key])
        memory.complete()
        assert proposed<=240000 and len(identities)<=120000
        if memory.index%100==0:
            print("Lotes",memory.index, "identidades",len(identities),flush=True)
    assert len(primary)>1000 and memory.index>100 and set(generations)=={0,1,2}
    assert len({k[2] for k in memory.pool})==len(mechanisms.CATALOG)
    assert all(len(values)<=6 for values in memory.pool.values())
    assert not memory.batch()[0]
    return dict(batches=memory.index, proposed=proposed, unique=len(identities),
                primary=len(primary), generations=dict(generations), stagnant=memory.stagnant,
                order=digest(order), styles=dict(memory.used))


if __name__=="__main__":
    print(canonical(check()))
