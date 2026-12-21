"""Búsqueda ciega sobre prefijos sintéticos. Ningún argumento contiene la verdad plantada."""
from collections import Counter
import random

import numpy as np

from ..config import digest
from ..multi import composer, search
from ..multi.contract import windows
from ..multi.data import PAYMENT, PRICE, VOLUME

REFERENCE, VARIANT = "0.31.0", "0.32.0"


def parents(rows):
    distinct = {}
    for r in rows:
        if not r["active"] or r["score"] is None:
            continue
        key = r["signature"]
        if key not in distinct or search.order(r) < search.order(distinct[key]):
            distinct[key] = r
    return sorted(distinct.values(), key=search.order)[:10]


def _neighbors(rule, seed, fold):
    for asset in composer.G["assets"][1:]:
        yield composer.compose(rule, asset=asset)
    checks = composer._confirmations(rule["family"], rule["context"])
    random.Random(digest([seed, fold, "checks"])).shuffle(checks)
    for name in checks:
        yield composer.compose(rule, confirm=[name])


def propose(version, seed, fold, steps, rows, seen, offset, size):
    if version not in (REFERENCE, VARIANT, "coverage", "neighbors", "distinct"):
        raise ValueError("Variante no registrada.")
    elite = parents(rows) if version in (VARIANT, "distinct") else rows
    initial = []
    if not rows and version in (VARIANT, "coverage"):
        initial = [composer.compose(composer.baseline(), family=f) for f in composer.G["families"]]
    elif len(rows) in (12, 400) and version in (VARIANT, "neighbors"):
        top = min((r for r in elite if r["active"] and r["score"] is not None),
                  key=search.order, default=None)
        if top:
            # Reservar dos lugares para la gramática original incluso en el presupuesto de 20.
            initial = list(_neighbors(top["rule"], seed, fold))[:6]
    rules, duplicates = [], []
    for i, rule in enumerate(initial[:size], offset):
        if i >= 80000:
            raise ValueError("Presupuesto de propuestas agotado.")
        key = digest(rule)
        if key in seen:
            duplicates.append([i, key])
        else:
            rules.append(dict(ordinal=i, rule=rule))
            seen.add(key)
    extra = search.propose(dict(seed=seed), fold, steps, elite, seen,
                           offset+len(rules)+len(duplicates), size-len(rules))
    return dict(rules=rules+extra["rules"], duplicates=duplicates+extra["duplicates"])


def validate(frames, end):
    if set(frames) not in ({60, 240}, {15, 60, 240}):
        raise ValueError("Relojes o metadatos fuera de CAL-032.")
    names = {*PRICE, *VOLUME, *PAYMENT, *("mark_"+k for k in PRICE)}
    for step, f in frames.items():
        n = end*60//step
        if set(f) != names or any(type(x) is not np.ndarray or x.shape != (n, 5) or x.dtype != np.float64
                                   or not np.isfinite(x).all() for x in f.values()):
            raise ValueError("Panel incompleto o con información no observable.")
        for prefix in ("", "mark_"):
            o, h, low, close = (f[prefix+k] for k in PRICE)
            if (low.min() <= 0 or np.any(low > np.minimum(o, close)) or np.any(h < np.maximum(o, close))):
                raise ValueError("Rango de precio o marca inválido.")
        lag = f["funding_delay_ms"]
        if any(np.any(f[k] < 0) for k in VOLUME) or np.any(f["buy"] > f["volume"]):
            raise ValueError("Volumen sintético inválido.")
        if (np.any(abs(f["funding"]) >= 1) or np.any(lag < 0) or np.any(lag >= 60000)
                or np.any(lag != np.floor(lag)) or np.any(f["funding_mark"] < 0)):
            raise ValueError("Financiación sintética inválida.")


def compact(row, ordinal):
    periods = row["periods"]
    info, veto = Counter(), Counter()
    step = row["rule"]["step"]
    trained_before = True
    metrics = Counter()
    for w in periods:
        info.update(w["info"]["funnel"])
        veto.update(w["base_veto"])
        metrics.update({k: w["base"][k] for k in ("count", "long", "short", "days", "liquidations")})
        metrics["opportunities"] += w["info"]["opportunities"]
        trained = w["info"]["trained_until"]
        if trained is not None:
            trained_before &= trained*step < w["bounds"][0]*60
    if not trained_before:
        raise ValueError("Una etiqueta de ajuste cruzó el corte.")
    return {k: v for k, v in row.items() if k != "periods"} | dict(
        ordinal=ordinal, active=bool(metrics["count"]), funnel=dict(info), metrics=dict(metrics),
        veto=dict(veto), windows=len(periods), trained_before=trained_before)


def select(frames, design, fold, version, search_seed, sizes, checkpoint=None):
    """No acepta panel exterior, clave de corrección ni especificación de mercado."""
    if design not in ("demo", "mirror") or not sizes or any(type(n) is not int or n <= 0 for n in sizes) or sum(sizes) > 40000:
        raise ValueError("Diseño o presupuesto fuera de CAL-032.")
    end = windows(design, fold)[-1][0]
    validate(frames, end)
    panel = composer.Panel(frames)
    stats, rows, seen, offset, batches = Counter(), [], set(), 0, []
    for i, size in enumerate(sizes):
        batch = propose(version, search_seed, fold, sorted(frames), rows, seen, offset, size)
        record = dict(size=size, duplicates=len(batch["duplicates"]), offset=offset, sha=digest(batch))
        saved = checkpoint(i, record, None) if checkpoint else None
        if saved is None:
            new = []
            for item in batch["rules"]:
                row = search.internal(panel, {"design": design}, fold, item["rule"], stats)
                new.append(compact(row, item["ordinal"]))
            if checkpoint:
                checkpoint(i, record, new)
        else:
            if [dict(ordinal=r["ordinal"], rule=r["rule"]) for r in saved] != batch["rules"]:
                raise ValueError("Cambió el lote al reanudar.")
            new = saved
        rows.extend(new)
        batches.append(record | dict(results=digest(new)))
        offset += size+record["duplicates"]
    totals = dict(done=len(rows), proposed=offset, eligible=sum(r["eligible"] for r in rows),
                  pruned=sum(r["pruned"] for r in rows), empty=sum(not r["active"] for r in rows),
                  simulations=2*sum(r["windows"] for r in rows),
                  unique_active=len({r["signature"] for r in rows if r["active"]}))
    return dict(chosen=search.selected(rows), trials=rows, batches=batches, stats=totals, telemetry=dict(stats))


def insert(rows, known):
    """La candidata ocupa el último ordinal, sin bonificación ni identidad en el ranking."""
    if any(r["rule"] == known["rule"] for r in rows):
        return search.selected(rows)
    return search.selected([*rows[:-1], known | dict(ordinal=rows[-1]["ordinal"])])
