"""Informe al cierre y exploración de interiores y elecciones selladas."""
from collections import Counter
from decimal import Decimal

from ..adaptive.contract import first
from ..config import ASSETS
from . import campaign, composer, contract as c, search


def statistics(log):
    stats = Counter()
    groups = {k:Counter() for k in ("families","assets","profiles","steps","sides","models","veto")}
    unique,signatures = set(),set()
    for e in log.events:
        if e["kind"]=="finished":
            stats.update(e["performance"])
            if r:=e.get("rank"):
                unique.add(r["number"])
                signatures.add(r["signature"])
                stats.update(done=1,eligible=int(r["eligible"]),pruned=int(r["pruned"]))
                groups["veto"].update(r["reasons"])
                for name,key in zip(groups,("family","asset","profile","step","side","model")):
                    groups[name][str(r[key])] += 1
        elif e["kind"]=="training":
            stats[e["stage"]+"_dispatches"] += 1
        elif e["kind"]=="proposed":
            stats["proposed"] += e["count"]
    return dict(groups,unique=len(unique),signatures=len(signatures),
                **{k:stats[k] for k in ("done","eligible","pruned","fits","hits","misses","predictions",
                 "simulations","proposed","internal_dispatches","external_dispatches","audit_dispatches")})


def breakdown(trades,rule):
    parts = {k:{} for k in ("asset","side","regime","family","step","profile","specialist")}
    for t in trades:
        values = (t["asset"],"Long" if Decimal(t["qty"])>0 else "Short",t["regime"],
                  rule["family"],str(rule["step"]),rule["profile"],rule["asset"])
        for group,key in zip(parts.values(),values,strict=True):
            item = group.setdefault(key,dict(count=0,net=Decimal(0)))
            item["count"] += 1
            item["net"] += Decimal(t["net"])
    for group in parts.values():
        for item in group.values():
            item["net"] = float(item["net"])
    return parts


def trials(log,fold,offset,eligible,limit=20):
    keys = [(k,e["rank"]) for k,e in log.slots.items() if k.startswith(f"i{fold}-")
            and (not eligible or e["rank"]["eligible"])]
    keys.sort(key=lambda pair:(pair[1]["score"] is None,-(pair[1]["score"] or 0),int(pair[0].split("-")[1])))
    items = []
    for k,r in keys[offset:offset+limit]:
        row = log.detail(k)
        items.append(row|dict(key=k,description=composer.describe(row["rule"])))
    return dict(total=len(keys),items=items)


def summary(log,extra):
    folds = []
    if log.meta["config"]["source"]!="calibration":
        for fold in range(3):
            selection = log.slots[f"s{fold}"]
            row = log.detail(f"e{fold}")
            rule,w = row["rule"],row["window"]
            d = w["base_detail"]
            trades = campaign.base_trades(log,w)
            for k in list(w):
                if k.endswith("_detail"):
                    del w[k]
            best = trials(log,fold,0,False,5)["items"]
            for item in best:
                item.pop("periods")
            audit = log.detail(f"f{fold}") if rule else {}
            controls = {name:{k:t[k] for k in ("net","stress","pruned","rule")}
                        for name,t in audit.get("controls",{}).items()}
            row.update(description=composer.describe(rule) if rule else "Efectivo",
                       selected=selection["trial"],best=best,controls=controls,
                       specialist=audit.get("specialized",False),funded=d["funded"],curve=d["curve"],
                       events=d["events"],breakdown=breakdown(trades,rule))
            folds.append(row)
    return dict(stats=statistics(log),folds=folds,decision=search.decision(folds) if folds else None,
                calibration=extra,planned_calibration=c.rounds(log.meta["config"])*len(c.SCENARIOS))


def result(log):
    m,e = log.meta,log.events[-1]
    if e["kind"]!="completed":
        raise ValueError("Informe sin sellar.")
    published = c.verified(c.RESULTS/"calibration.json",c.EVIDENCE["calibration"])
    return log.detail("report") | dict(publication_qa=published["aggregate"],
                                      id=log.id,usage=e["usage"],config=m["config"],budget=m["budget"],
                                      recipe=m["recipe"],protocol=m["protocol"],version=m["version"],
                                      result_hash=e["fingerprint"],match=e["match"],parent=m["parent"])


def trade(app,log,fold,index):
    row = log.detail(f"e{fold}")
    trades = campaign.base_trades(log,row["window"])
    if not 0<=index<len(trades):
        raise ValueError("Operación fuera de la cuenta elegida.")
    spec = log.meta["config"]
    if app.chart is None or app.chart[0]!=log.id:
        app.chart = None
        data = campaign.assemble(spec)
        if data.hashes!=log.slots["panel"]["identity"]["hashes"]:
            raise ValueError("Las velas no coinciden con el diario.")
        app.chart = log.id,composer.Panel(data.frames)
    panel = app.chart[1]
    t = trades[index]
    j = ASSETS.index(t["asset"][:-4])
    step = row["rule"]["step"]
    slow = c.RECIPE["grammar"]["context_minutes"][str(step)]
    ts = int(first(spec["design"]).timestamp())
    i = (t["signal"]-ts)//(60*step)-1
    end = min(row["window"]["bounds"][1]*60//step,(t["exit"]-ts)//(step*60)+6)
    bars = [panel.detail(step,b,j)|dict(at=ts+b*step*60) for b in range(max(0,i-36),end)]
    return dict(total=len(trades),trade=t,bars=bars,expected=t["expected"],
                context=panel.detail(slow,(i+1)*step//slow-1,j))
