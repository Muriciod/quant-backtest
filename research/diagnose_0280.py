"""Recuento de interiores archivados de ASD-02 sin abrir paneles ni exteriores."""
from collections import Counter
import json
from pathlib import Path
import os
import sqlite3
from statistics import fmean, pstdev

from quant_terminal.discovery.futures import publication
from quant_terminal.discovery.journal import _decode, _safe, location, valid_id


def inspect_rows(rows):
    windows = [w for r in rows for w in r["windows"]]
    stats = {}
    for key in ("base", "stress"):
        accounts = [w if key == "base" else w["stress"] for w in windows]
        metrics = [w["metrics"] for w in accounts]
        breaches = [b for a in accounts for b in a["breaches"]]
        stats[key] = dict(
            n=len(metrics), positive=sum(m["net"] > 0 for m in metrics),
            positive_gross=sum(m["gross"] > 0 for m in metrics),
            mean_usdt={k: round(fmean(m[k] for m in metrics)*10000, 4)
                       for k in ("gross", "net", "costs")},
            funding_usdt=round(fmean(m["funding"] for m in metrics), 4),
            mean_turnover=round(fmean(m["turnover"] for m in metrics), 6),
            mean_drawdown=round(fmean(m["drawdown"] for m in metrics), 6),
            count=sum(m["count"] for m in metrics), first_breach=Counter(b["reason"] for b in breaches),
            breach_clock=Counter(b["event"] for b in breaches),
            above_limit=sum(m["max_exposure"] > 1 for m in metrics),
            worst_exposure=max(m["max_exposure"] for m in metrics),
            drawdown_ge_8=sum(m["drawdown"] >= .08 for m in metrics),
            low_activity=sum(m["count"] < 6 or m["days"] < 3 for m in metrics),
            concentrated=sum((m["concentration"] or 0) > .6 for m in metrics))
    veto, overlap, first = Counter(), Counter(), Counter()
    for row in rows:
        reasons = {item[2] for item in row["reasons"]}
        overlap.update(sorted(reasons))
        first.update([next((k for k in ("risk", "count", "days", "concentration", "score")
                            if k in reasons), "eligible")])
        metrics = [w["metrics"] for w in row["windows"]]
        veto.update({b["reason"] for w in row["windows"] for a in (w, w["stress"]) for b in a["breaches"]})
        u = [7000*m["net"] + 3000*m["adverse"] - 5000*m["reference"] -
             2500*m["drawdown"] - m["turnover"] for m in metrics]
        score = fmean(u) - .5*pstdev(u) - .1*row["rule"]["complexity"]
        if abs(score-row["score"]) > 1e-8:
            raise ValueError("Puntuación incompatible con el protocolo.")
    return dict(n=len(rows), positive_mean=sum(r["metrics"]["net"] > 0 for r in rows),
                positive_adverse_mean=sum(r["metrics"]["adverse"] > 0 for r in rows),
                positive_both_windows=sum(all(w["metrics"]["net"] > 0 for w in r["windows"]) for r in rows),
                by_breach=veto, overlapping=overlap, first=first, **stats)


def audit():
    root = Path.home()
    hashes = publication.load()["fingerprints"]
    sid = json.loads(_safe(location(root/"QuantBacktest/ASD-02/pilot")/"primary.journal").read_bytes())["id"]
    if not valid_id(sid):
        raise ValueError("ID incorrecto.")
    path = _safe(location(Path(os.environ["LOCALAPPDATA"])/"QuantTerminal/discovery")/(sid+".sqlite3"))
    rows = []
    db = sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)
    try:
        for fold in range(3):
            for i in range(1,17):
                key = f"i{fold}-{i}"
                payload, = db.execute("SELECT payload FROM events WHERE slot=?", (key,)).fetchone()
                rows.append(_decode(payload, hashes[key]))
    finally:
        db.close()
    return dict(source="ASD-02", scope="internal", all=inspect_rows(rows),
                folds=[inspect_rows(rows[k:k+16]) for k in range(0,48,16)])


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, sort_keys=True, indent=2))
