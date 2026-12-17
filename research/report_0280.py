"""Resumen de solo lectura de los dos diarios conciliados. No abre mercados ni entrena."""
from collections import Counter
from datetime import datetime,UTC
import json
import os
from pathlib import Path
from statistics import fmean

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.futures import contract, report, sources
from quant_terminal.discovery.journal import Journal
from quant_terminal.discovery.status import snapshot
from .audit_discovery_0270 import require
from .pilot_0280 import compare

ROOT = Path(__file__).resolve().parents[1]/"results"/"discovery-0.28.0"


def _read(stage):
    receipt = json.loads((sources.data_root().parent/"pilot"/(stage+".json")).read_bytes())
    folder = Path(os.environ["LOCALAPPDATA"])/"QuantTerminal"/"discovery"
    log = Journal.load(folder,receipt["id"],verify=True)
    require(receipt["verified"] and log.events[-1]["kind"] == "completed"
            and log.result_hash == receipt["result_hash"] == digest(receipt["trials"])
            and log.meta["pilot"] == stage and log.meta["signature"] == receipt["signature"], "el diario del piloto")
    return log,receipt


def _summary(log, receipt):
    fields = ("stage", "usage", "bytes", "wall", "check_cpu", "verified", "result_hash", "scenarios", "fits",
              "predictions", "decisions", "payments", "long", "short", "parent_cpu_including_coordinator")
    return {k:receipt[k] for k in fields} | dict(started=log.events[0]["at"],ended=log.events[-1]["at"])


def _examples(w, key, rule, period, examples):
    for name in ("win","loss","cash"):
        if name not in examples:
            items = report._items(w, name)["items"]
            if not items:
                continue
            data = report.explain(w,rule,items[0]["index"],True)
            data.update(key=key,period=period,signal_utc=datetime.fromtimestamp(data["signal"],UTC).isoformat())
            examples[name] = data


def _interiors(log, fold, examples, illustrate):
    rows = []
    first = log.detail(f"i{fold}-1")["windows"]
    for n in range(1,17):
        key = f"i{fold}-{n}"
        trial = log.detail(key)
        periods = []
        for period,w in enumerate(trial["windows"]):
            m = w["metrics"]
            periods.append({k:m[k] for k in ("count","days","net","gross","costs","funding","adverse","excess",
                                              "risk","concentration","drawdown","turnover","exposure")} |
                           {"error":w["prediction"]["error"]})
            if illustrate and len(examples) < 3:
                w["inputs"] = first[period]["inputs"]
                _examples(w,key,trial["rule"],period,examples)
        row = {k:trial[k] for k in ("rule","score","eligible","reasons","metrics")}
        rows.append(row | dict(periods=periods))
    return rows


def _groups(rows):
    result = {}
    for key in ("price","basis"):
        selected = [r for r in rows if r["rule"]["group"] == key]
        periods = [w for r in selected for w in r["periods"]]
        result[key] = dict(trials=len(selected),periods=len(periods),eligible=sum(r["eligible"] for r in selected),
                           mean_score=fmean(r["score"] for r in selected),
                           means={k:fmean(w[k] for w in periods) for k in
                                  ("gross","net","adverse","excess","costs","funding","error")})
    return result


def build():
    log,primary = _read("primary")
    replica,second = _read("replica")
    require(compare(primary,second) and replica.meta["parent"] == log.id
            and primary["preflight"] == second["preflight"], "la réplica fiel")
    status = snapshot(log)
    windows,examples = [],{}
    for i in range(3):
        key = f"e{i}"
        value = log.detail(key)
        w = value["windows"][0]
        info = report._window(w)
        for curve in ("curve","reference_curve"):
            info[curve] = info[curve][::24]
        info.update(rule=value["rule"],reasons=value["reasons"],selection_sha=log.slots[f"s{i}"]["rule_sha"],
                    selected_at=log.slots[f"s{i}"]["at"],external_started=next(e["at"] for e in log.events
                    if e["kind"] == "training" and e["trial"] == key))
        windows.append(info)
        _examples(w,key,value["rule"],0,examples)
    cash = all(w["metrics"]["count"] == 0 for w in windows)
    for i,w in enumerate(windows):
        rows = _interiors(log,i,examples,cash)
        reasons = Counter(code for r in rows for code in {reason[-1] for reason in r["reasons"]})
        w.update(interiors=rows,discarded=dict(reasons),highest_score=max(r["score"] for r in rows))
    return dict(phase="A/B",protocol=contract.PROTOCOL,recipe=contract.RECIPE_SHA,preflight=primary["preflight"],
                synthetic=sources.SYNTHETIC_VERDICT,manifest=primary["manifest"],config=log.meta["config"],
                budget=log.meta["budget"],reasons=status["reasons"],decision=status["decision"],windows=windows,
                examples=examples,curve_step_hours=24,groups=_groups([r for w in windows for r in w["interiors"]]),
                runs=[_summary(log,primary),_summary(replica,second)],fingerprints=primary["trials"],identical=51,
                **{k:primary[k] for k in ("versions","hashes","clock_sha","signature","result_hash")})


if __name__ == "__main__":
    result = build()
    with (ROOT/"summary.json").open("x",encoding="utf8",newline="\n") as output:
        json.dump(result,output,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)
        output.write("\n")
    print(result["result_hash"],result["decision"]["outcome"])
