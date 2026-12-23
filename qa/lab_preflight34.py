"""ASD-07. Conteo de activaciones sin etiquetas, ajustes ni PnL de estrategias."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_terminal.discovery.config import ASSETS
from quant_terminal.discovery.lab import data, engine, mechanisms, plan, rules, training


def verify():
    protocol = Path(__file__).resolve().parents[1]/"docs/protocolo-asd-07.md"
    assert sha256(protocol.read_bytes()).hexdigest() == "e5de4064a8c7c80c7ca648e180245e63eec69618e8441e8740136e398c7786e5"
    limits = engine.boundaries("historical", False)
    result = dict(study="ASD-07", protocol="28543ac", manifest=data.MANIFEST, labels=False,
                  future_prices=False, models=[], activity=[])
    c = plan.configure({})
    passed = set()
    # Los mismos tramos y la misma purga para los componentes y la combinación.
    for step in (15, 60, 240, 1440):
        raw = {a:data.historical(a, step, False)[0] for a in ASSETS}
        assert all(2021 <= x.index.min().year and x.index.max().year <= 2023 for x in raw.values())
        segments = [mechanisms.panels(f, step) for f in data.continuous(raw, step)]
        for a in ASSETS:
            for cutoff in limits:
                maximum = (1 if step == 15 else 7)*1440//step
                count = training.availability([x[a] for x in segments], "hist", maximum, cutoff)
                assert count["eligible"] and count["samples"] >= 256
                result["models"].append(dict(asset=a, step=step, cutoff=cutoff, max_hold=maximum,
                                               samples=count["samples"], by_segment=count["segment_samples"]))
        for style in ("day", "swing"):
            if step not in rules.STEPS[style]:
                continue
            for family in mechanisms.CATALOG:
                job = mechanisms.anchor(c, family, style, step)
                for item in [job, *mechanisms.controls(job)]:
                    if item["variant"] != "base" or item["profile"].get("volatility"):
                        continue
                    rule = item["rule"]
                    totals, unique, days, by_week, states = [Counter(),Counter()], set(), set(), Counter(), Counter()
                    for group in segments:
                        for asset in rule["assets"]:
                            signal = rules.signals(rule, group[asset], include_levels=False)
                            for part,(a,b) in enumerate(zip(limits,limits[1:])):
                                first = max(32, 10080//step, int(signal.index.searchsorted(pd.Timestamp(a,unit="ms",tz="UTC"))))
                                end = int(signal.index.searchsorted(pd.Timestamp(b,unit="ms",tz="UTC")))
                                if first+rule["hold"]+3 >= end:
                                    continue
                                p = signal.iloc[first:end-rule["hold"]-2]
                                for side in ("long","short"):
                                    rows = p[p[side]]
                                    totals[part][side] += len(rows)
                                    states.update(rows.trend)
                                    unique.update(rows.index)
                                    days.update(rows.index.normalize())
                                    by_week.update(np.asarray((rows.index.day_of_year-1)//7).tolist())
                    counts = [sum(x.values()) for x in totals]
                    if not item["control"] and min(counts) and sum(counts) >= 30:
                        passed.add(family)
                    result["activity"].append(dict(family=family, step=step, style=style,
                        control=item["control"], halves=counts, sides=totals, unique_clocks=len(unique),
                        days=len(days), weeks=len(by_week), busiest_week=max(by_week.values(),default=0),
                        trend=states))
    result["accepted"] = sorted(passed)
    assert passed == set(mechanisms.CATALOG)
    return result


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
