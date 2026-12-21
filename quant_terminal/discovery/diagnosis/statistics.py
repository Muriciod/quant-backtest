"""CAL-032. Una observación por par, con estratos fijos y límites exactos."""
from functools import lru_cache
from math import ceil, log
from statistics import fmean

from ..config import digest
from . import contract as c
from .engine import REFERENCE, VARIANT
from .panels import CASES, NULLS, STRONG

RULE = c.RECIPE["decision"]
ALPHA = RULE["alpha"]/RULE["bounds"]
POWER, FALSE, MARGIN = RULE["power"], RULE["false"], RULE["margin"]


def minimum(probability):
    return ceil(log(ALPHA)/log(probability))


@lru_cache(maxsize=1024)
def _interval(k, n, alpha, alternative="two-sided"):
    from scipy.stats import binomtest
    return tuple(float(x) for x in binomtest(k, n, alternative=alternative).proportion_ci(1-alpha, method="exact"))


def bounds(k, n):
    if not n:
        return None
    return [_interval(k, n, ALPHA, "greater")[0], _interval(k, n, ALPHA, "less")[1]]


def rate(k, n):
    if type(k) is not int or type(n) is not int or not 0 <= k <= n:
        raise ValueError("Recuento fuera de rango.")
    return dict(k=k, n=n, rate=k/n if n else None,
                ci=list(_interval(k, n, .05)) if n else None, limits=bounds(k,n))


def _paired(w, l, n):
    result = dict(wins=w, losses=l, ties=n-w-l, n=n, delta=(w-l)/n if n else None, ci=None)
    if n:
        a, b = (_interval(k, n, .025) for k in (w,l))
        result["ci"] = [a[0]-b[1], a[1]-b[0]]
    return result


def receipt(job, result):
    """Solo resultados de búsquedas cerradas. La intervención no puede cambiar el éxito."""
    from .experiment import _score
    causal = result["control"]["causal"]
    frozen = {v:[f["choice"] for f in r["folds"]] for v,r in result["engines"].items()}
    if set(frozen) != {REFERENCE, VARIANT} or digest(frozen) != result["frozen"]:
        raise ValueError("Elecciones sin sello válido.")
    engines = {}
    for v in (REFERENCE, VARIANT):
        r = result["engines"][v]
        outer = [f["outer"] for f in r["folds"]]
        decision = _score(outer, causal["rule"] if causal else None)
        if (any(r[k] != value for k,value in decision.items()) or
                [row["rule"] for row in outer] != [(choice or {}).get("rule") for choice in frozen[v]]):
            raise ValueError("El dictamen exterior difiere de la selección ciega.")
        if r["done"] != 3*sum(c.sizes(job["tier"])) or not r["done"] <= r["proposed"] <= 240000:
            raise ValueError("Presupuesto desparejo o incompleto.")
        engines[v] = {k:r[k] for k in ("success","candidate","mechanism","cash","done","proposed","matches")} | dict(
            injected=r["injected"]["success"] if r["injected"] else None,
            loss=[f["loss"] for f in r["folds"]], eligible=r["stats"]["eligible"],
            pruned=r["stats"]["pruned"], empty=r["stats"]["empty"])
    row = job | dict(sha=digest(result), frozen=result["frozen"], panel=result["panel"], engines=engines,
                     oracle=result["control"]["oracle"]["profitable"], viable=causal["viable"] if causal else None)
    _validate(job,row)
    return row


def _validate(expected, row):
    if (any(type(row.get(k)) is not type(v) or row[k]!=v for k,v in expected.items())
            or type(row.get("oracle")) is not bool or type(row.get("viable")) not in (bool,type(None))
            or set(row["engines"]) != {REFERENCE,VARIANT}):
        raise ValueError("Observación fuera del plan.")
    for r in row["engines"].values():
        if (any(type(r.get(k)) is not bool for k in ("candidate","mechanism","success"))
                or type(r.get("injected")) not in (bool,type(None))
                or type(r.get("cash")) is not int or not 0 <= r["cash"] <= 3
                or r["cash"] and (r["candidate"] or r["mechanism"])
                or r["success"] != (r["candidate"] and r["mechanism"])):
            raise ValueError("Decisión internamente incompatible.")


def _case(rows, case):
    field = "candidate" if case in NULLS else "success"
    n = len(rows)
    a, b = [[r["engines"][v] for r in rows] for v in (REFERENCE,VARIANT)]
    wins = sum(y[field] and not x[field] for x,y in zip(a,b))
    losses = sum(x[field] and not y[field] for x,y in zip(a,b))
    modes = {}
    for name, group in (("old",a),("new",b)):
        values = rate(sum(r[field] for r in group),n)
        for k in ("candidate","mechanism","injected","success"):
            known = [r[k] for r in group if r[k] is not None]
            values[k] = rate(sum(known),len(known))
        values["cash"] = sum(r["cash"] for r in group)
        modes[name] = values
    viable = [r["viable"] for r in rows if r["viable"] is not None]
    return dict(case=case, field=field, oracle=rate(sum(r["oracle"] for r in rows),n),
                viable=rate(sum(viable),len(viable)), **modes, paired=_paired(wins,losses,n),
                lower_gain=bounds(wins,n)[0] if n else None,
                upper_harm=bounds(wins if case in NULLS else losses,n)[1] if n else None)


def _group(strata):
    """Promedio de límites por escenario. No presupone una binomial homogénea."""
    n = sum(r["paired"]["n"] for r in strata)
    paired = {k:sum(r["paired"][k] for r in strata) for k in ("wins","losses","ties")}
    paired.update(n=n,delta=(paired["wins"]-paired["losses"])/n if n else None,ci=None)
    result = dict(paired=paired)
    for name in ("old","new"):
        k = sum(r[name]["k"] for r in strata)
        result[name] = dict(k=k,n=n,rate=k/n if n else None,ci=None)
    if not n or len({r["paired"]["n"] for r in strata}) != 1:
        return result
    m = len(strata)
    for name in ("old","new"):
        intervals = [_interval(r[name]["k"],r[name]["n"],.05/m) for r in strata]
        result[name]["ci"] = [fmean(x) for x in zip(*intervals)]
    a,b = [[_interval(r["paired"][k],r["paired"]["n"],.025/m) for r in strata]
           for k in ("wins","losses")]
    paired["ci"] = [fmean(x[i]-y[1-i] for x,y in zip(a,b)) for i in (0,1)]
    return result


def assess(preset, rows):
    plan = c.jobs(preset)
    if len(rows) > len(plan):
        raise ValueError("Pares adicionales.")
    seen, ladder = {k:[] for k in CASES}, {}
    for expected,row in zip(plan,rows):
        _validate(expected,row)
        if row["tier"] == "reduced":
            seen[row["case"]].append(row)
        else:
            ladder[row["tier"]] = row
    complete = len(rows) == len(plan)
    cases = {k:_case(v,k) for k,v in seen.items()}
    pos, neg = [[cases[k] for k in group] for group in (STRONG,NULLS)]
    groups = dict(strong=_group(pos), null=_group(neg))
    testable = complete and preset in ("pilot","night")
    causal = testable and all(x["viable"]["n"] == x["new"]["n"] and x["viable"]["limits"][0] >= POWER for x in pos)
    detection = testable and all(x["new"]["limits"][0] >= POWER for x in pos)
    false_control = testable and all(x["new"]["limits"][1] <= FALSE for x in neg)
    stable = testable and all(x["upper_harm"] <= MARGIN for x in pos+neg)
    gain = fmean(x["lower_gain"]-x["upper_harm"] for x in pos) if testable else None
    relative = causal and false_control and stable and gain > 0
    absolute = causal and detection and false_control and stable
    bad = testable and (any(x["new"]["limits"][0] > FALSE for x in neg) or any(
        x["viable"]["limits"] and x["viable"]["limits"][0] >= POWER and x["new"]["limits"][1] < POWER for x in pos))
    missing = RULE["full_pairs"] - int("full" in ladder)
    reasons = [k for condition,k in (
        (not complete, "muestra incompleta"), (preset=="test", "comprobación de funcionamiento"),
        (not causal, "viabilidad causal sin certificar"), (not detection, "detección sin acreditar en todos los positivos"),
        (not false_control, "límite de falsas candidaturas sin acreditar"),
        (not stable, "no deterioro sin acreditar"), (gain is None or gain <= 0, "ganancia pareada sin acreditar"),
        (missing, "falta calibración de la escala completa")) if condition]
    return dict(preset=preset, complete=complete, done=len(rows), planned=len(plan), alpha=ALPHA,
                status="desfavorable" if bad else "mejora parcial" if relative else "inconcluso",
                by_case=cases, groups=groups, ladder=ladder, missing_full=missing,
                primary=dict(causal=causal,detection=detection,false_control=false_control,stable=stable,
                             gain_lower=gain, absolute=absolute), relative=relative, ready=False, reasons=reasons)
