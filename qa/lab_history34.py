"""QA prefijado de ASD-07, sin búsqueda, ranking ni acceso económico a 2024."""
from contextlib import closing
from decimal import Decimal as D, localcontext
from pathlib import Path
from time import monotonic, process_time

import psutil

from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.journal import Journal, acquire, ids
from quant_terminal.discovery.lab import data, engine, mechanisms, plan, study
from quant_terminal.discovery.resources import MIB, hardware
from quant_terminal.discovery.workers import initialize

ROOT = Path.home()/"QuantBacktest"/"ASD-07"/"qa"
LIMIT = 96


def cases():
    c = plan.configure(dict(source="historical"))
    for style,steps in (("day",(15,60,240)),("swing",(60,240,1440))):
        for step in steps:
            for family in mechanisms.CATALOG:
                yield mechanisms.anchor(c,family,style,step)
    daily = mechanisms.anchor(c,"persistence","swing",1440)
    hourly = mechanisms.anchor(c,"residual","day",60)
    for model in ("ridge","logit","tree","boost","hist"):
        yield daily | dict(model=model)
        yield hourly | dict(model=model)
    base = mechanisms.anchor(c,"recovery","swing",240)
    for policy in ("equal","inverse"):
        yield base | dict(profile=base["profile"] | dict(allocation=policy))
    for side,asset in (("long","NEAR"),("short","LINK")):
        yield base | dict(rule=base["rule"] | dict(assets=[asset], direction=side),regime="changed")
    for margin in ("isolated","cross"):
        yield base | dict(profile=dict(leverage=5,margin=margin,variable=True))
    yield daily | dict(rule=daily["rule"] | dict(hold=7,partial=True))
    yield hourly | dict(variant="delay")


def check_money(trade, step, adverse):
    """Reconstrucción decimal desde referencias y cantidades, sin importar la cuenta ni sus parámetros."""
    with localcontext() as ctx:
        ctx.prec = 48
        def reconcile(key, expected):
            if abs(D(trade[key])-expected)>D("1e-12"):
                raise ArithmeticError(key)
        fee,spread,slip = ((8,4,8) if adverse else (5,2,3)) if step<60 else ((8,2,4) if adverse else (5,1,1))
        q = D(trade["qty"])
        sign = 1 if q>0 else -1
        price = D(trade["ref"])
        friction = D(spread+slip)/10000
        opening = price*(1+sign*friction)
        reconcile("fill",opening)
        reconcile("nominal",abs(q)*opening)
        reconcile("margin",abs(q)*opening/trade["leverage"])
        turn, filled = abs(q)*price, abs(q)*opening
        gross = penalty = paid = closed = D(0)
        for x in trade["exits"]:
            ref,qty = D(x["ref"]),D(x["qty"])
            assert qty*sign>0 and trade["entry"]<=x["at"]<=trade["exit"]
            fill = ref*(1-sign*friction)
            assert abs(fill-D(x["fill"]))<=D("1e-12")
            closed += qty
            gross += qty*(ref-price)
            turn += abs(qty)*ref
            filled += abs(qty)*fill
            if x["reason"]=="liquidación":
                penalty += abs(qty)*fill*(150 if adverse else 100)/10000
        assert closed==q
        for p in trade["payments"]:
            assert trade["entry"]<p["at"]<=trade["exit"]
            qty = q-sum(D(x["qty"]) for x in trade["exits"] if x["at"]<p["at"])
            assert qty==D(p["qty"])
            amount = -qty*D(p["rate"])*D(p["mark"])
            assert abs(amount-D(p["cash"]))<=D("1e-12")
            paid += amount
        net = gross+paid-filled*fee/10000-turn*friction-penalty
        for name,v in dict(gross=gross,fees=filled*fee/10000,spread=turn*spread/10000,slippage=turn*slip/10000,
                           penalty=penalty,funding=paid,net=net,r=net/D(trade["risk"])).items():
            reconcile(name,v)
        return net


def verify(result, job, start, end):
    assert result["window"][0]==start and result["window"][2]==end
    checks = {}
    assert all(start<=a<b<=end for a,b in result["spans"])
    for scenario,rows in (("base","trades"),("adverse","adverse_trades")):
        net = D(0)
        last = {}
        for t in result[rows]:
            asset = t["asset"] if "allocation" in job["profile"] else "shared"
            assert last.get(asset,0)<t["entry"] and start<=t["signal"]<t["entry"]<=t["exit"]<end
            assert t["entry"]-t["signal"] == (1+(scenario=="base" and job["variant"]=="delay"))*job["rule"]["step"]*60000
            last[asset] = t["exit"]
            net += check_money(t,job["rule"]["step"],scenario=="adverse")
        account = result[scenario]
        assert abs(net+10000-D(str(account["final"]))) < D("1e-8")
        assert len(result[rows])==account["count"]
        assert sum(len(t["payments"]) for t in result[rows])==account["payments"]
        checks[scenario] = {k:account[k] for k in ("count","payments","gross_rate","rate","liquidation")}
    assert all(f["cutoff"]<=end and ("last_label" not in f or f["last_label"]*1000<f["cutoff"])
               for f in result["training"])
    if job["model"]!="rule":
        assert len(result["training"])==3*len(job["rule"]["assets"])
    checks.update(model=job["model"], step=job["rule"]["step"], training_ok=result["training_ok"],
                  fits_ok=result["edge"]["fits_ok"], fits_failed=result["edge"]["fits_failed"],
                  economic_sha=digest({k:v for k,v in result.items() if k!="seconds"}))
    return checks


def receipt(log):
    """Solo relee un diario cerrado. Verifica cada cargo y resultado sin llamar al simulador."""
    jobs = list(cases())
    end = log.events[-1]
    assert log.meta["protocol"]==study.PROTOCOL and log.meta["manifest"]==data.MANIFEST
    assert end["kind"]=="completed" and end["fingerprint"]==log.result_hash
    assert log.meta["series"]==digest(jobs) and len(log.events)==2*len(jobs)+2
    rows = []
    for n,job in enumerate(jobs,1):
        charge,done = log.events[2*n-1:2*n+1]
        assert charge["kind"]=="charge" and charge["stage"]=="inner" and charge["size"]==1
        assert charge["ordinal"]==n and charge["job"]==job
        assert done["kind"]=="finished" and done["key"]==f"i{n}"
        checks = verify(log.detail(done["key"]),job,data.stamp(2023),data.stamp(2024))
        rows.append(dict(ordinal=n,**checks))
    return dict(protocol=study.PROTOCOL, manifest=data.MANIFEST, series=digest(jobs), rows=rows,
                fingerprint=log.result_hash, economic_sha=digest([r["economic_sha"] for r in rows]),
                seconds=end["seconds"], cpu=end["cpu"], bytes=log.path.stat().st_size,
                charges=log.meta["consumed"]+len(rows), prior=log.meta["consumed"])


def main():
    if not __debug__:
        raise ValueError("Se requieren comprobaciones activas.")
    with closing(acquire(ROOT)):
        logs = [Journal.load(ROOT,sid,True) for sid in ids(ROOT)]
        used = sum(e["size"] for log in logs for e in log.events if e["kind"]=="charge")
        if any(log.events[-1]["kind"]=="completed" for log in logs):
            raise ValueError("El QA histórico ya cerró.")
        jobs = list(cases())
        assert len(set(map(plan.key,jobs)))==len(jobs)==36
        if used+len(jobs)>LIMIT:
            raise ValueError("No hay presupuesto para la serie de QA.")
        versions = initialize(1)
        study.preflight(ROOT,plan.configure(dict(source="historical", ram=2048,storage=512)))
        log = Journal.create(ROOT,dict(protocol=study.PROTOCOL,manifest=data.MANIFEST,series=digest(jobs),
            consumed=used,env=versions,budget=dict(storage=512)))
        clock,cpu = monotonic(),process_time()
        try:
            sim = engine.Simulator("historical",False)
            assert not sim.outer and sim.end==data.stamp(2024) and sim.start==data.stamp(2023)
            for n,job in enumerate(jobs,1):
                if (monotonic()-clock>1700 or process_time()-cpu>1700 or hardware(ROOT)["free"]<10752
                        or psutil.Process().memory_info().rss>2048*MIB):
                    raise RuntimeError("Reserva insuficiente.")
                log.append("charge",ordinal=n,job=job,size=1,stage="inner")
                result = sim.run(job)
                log.append("finished",key=f"i{n}",detail=result)
                verify(result,job,sim.start,sim.end)
                print(n, job["rule"]["id"],job["rule"]["step"],job["model"],
                      len(result["trades"]),result["training_ok"],round(result["seconds"],2),flush=True)
            log.append("completed",fingerprint=log.result_hash,seconds=monotonic()-clock,cpu=process_time()-cpu)
        except (Exception,KeyboardInterrupt) as exc:
            log.append("failed",reason=type(exc).__name__)
            raise
        checked = Journal.load(ROOT,log.id,True)
        assert checked.result_hash==log.result_hash
        proof = receipt(checked)
        print(canonical({k:v for k,v in proof.items() if k!="rows"}))


if __name__=="__main__":
    main()
