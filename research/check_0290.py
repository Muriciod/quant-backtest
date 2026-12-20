"""Volver a contar la calibración sin volver a ajustar ni simular."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from quant_terminal.discovery.adaptive import campaign
from quant_terminal.discovery.adaptive.contract import BUDGET, PROTOCOL, RECIPE_SHA
from quant_terminal.discovery.adaptive.runner import checkpoint
from quant_terminal.discovery.config import digest
from quant_terminal.discovery.journal import Journal, ids, location, _safe
from quant_terminal.discovery.resources import MIB
from . import calibrate_0290 as cal


def require(ok):
    if not ok:
        raise ValueError("La calibración no supera la comprobación independiente.")


def validate(report,design):
    rows = report["rows"]
    require(report["stop"]=="completa" and not report["pending"] and not report["failed"])
    require(report["recipe"]==RECIPE_SHA and report["protocol"]==PROTOCOL)
    require(report["done"]==len(rows)==len(design))
    require(sorted((r["name"],r["seed"]) for r in rows)==sorted(design))
    require(report["scenarios"]==cal.summarize(rows))


def verify(diagnostic):
    name = "diagnostic" if diagnostic else "calibration"
    root = location(cal.ROOT/name)
    design = [cal.DIAGNOSTIC] if diagnostic else cal.DESIGN
    info = json.loads(_safe(root/"design.json").read_bytes())
    report = json.loads(_safe(root/"summary.json").read_bytes())
    validate(report,design)
    require(info["script"]==sha256(Path(cal.__file__).read_bytes()).hexdigest())
    require(digest(info)==report["design_sha"] and info["design"]==[list(row) for row in design])
    require(info["versions"]==report["versions"])
    report.update(script=info["script"],hardware=info["hardware"],
                  disk=sum(f.stat().st_size for f in root.rglob("*") if f.is_file()))
    for r in report["rows"]:
        folder = location(root/f'{r["name"]}-{r["seed"]}')
        require(json.loads(_safe(folder/"result.json").read_bytes())==r)
        key, = ids(folder)
        log = Journal.load(folder,key,verify=True)
        require(checkpoint(log) and log.events[-1]["kind"]=="completed")
        require(digest(campaign.fingerprints(log))==r["hash"]==log.events[-1]["fingerprint"])
        spec = log.meta["config"]
        require(spec==cal.experiment(dict(source="fictitious",design="demo" if diagnostic else "mirror",
                                           seed=r["seed"],scenario=r["name"])))
        result = campaign.results(log)
        for k in ("evaluated","pruned","fits","operations","predictions","simulations","selected","favorable"):
            require(result[k]==r[k])
        require(result["decision"]["candidate"]==r["candidate"])
        rows = [e["row"] for e in log.events if e["kind"]=="finished" and e["stage"]=="internal"]
        require(len(rows)==(120 if diagnostic else 720))
        veto = Counter(reason for row in rows for reason in {a[2] for a in row["reasons"]})
        chosen = [m for m in result["outer"]]
        independent = all(m["net"]>0 and m["net"]>m["reference"] and m["count"]>=6 and m["days"]>=3
                          and not m["base_risk"] and not m["adverse_risk"]
                          and (m["concentration"] or 0)<=.6 for m in chosen)
        require((independent and sum(m["adverse"] for m in chosen)>0)==r["candidate"])
        r.update(unique=result["unique"],vetoes=dict(sorted(veto.items())),
                 affordable=sum(x["metrics"]["net"]>0 for x in rows),
                 concentration=sum((m["concentration"] or 0)>.6 for m in chosen),
                 outcome=result["decision"]["outcome"],cuts=[
                     {k:m[k] for k in ("net_usdt","fees_usdt","spread_usdt","slippage_usdt","funding_usdt",
                                          "reference","adverse","drawdown","count","long","short","risk")}
                     for m in chosen])
    return report


def run():
    reports = [verify(True),verify(False)]
    for k,maximum in (("cpu",BUDGET["calibration_cpu_s"]),("wall",BUDGET["calibration_wall_s"]),
                      ("disk",BUDGET["calibration_mib"]*MIB)):
        require(sum(r[k] for r in reports)<=maximum)
    for name,report in zip(("diagnostic","calibration"),reports,strict=True):
        path = Path("results/discovery-0.29.0")/(name+".json")
        raw = json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+"\n"
        if path.exists():
            require(path.read_text(encoding="utf8")==raw)
        else:
            with path.open("x",encoding="utf8",newline="\n") as stream:
                stream.write(raw)
        print(name,report["done"],report["disk"],sha256(raw.encode()).hexdigest())


if __name__=="__main__":
    run()
