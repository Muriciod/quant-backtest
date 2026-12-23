"""Mecanismos, reglas comparables y ablaciones de ASD-07."""
from copy import deepcopy

from ..config import ASSETS
from . import plan, rules, templates
from .indicators import Panel

CATALOG = {
    "persistence": ("Persistencia en dos tramos diarios",
        "La ejecución repartida puede prolongar desplazamientos concordantes de tres y cuatro días.",
        "Separar la predicción al romper o recuperar estructura de la reducción de riesgo por volatilidad.",
        "La deriva del activo o la menor exposición podrían explicar el resultado."),
    "residual": ("Reversión residual",
        "Una demanda urgente de liquidez puede separar temporalmente al contrato de su mercado.",
        "Revertir un residuo extremo de la relación previa con BTC o la cesta sin el propio contrato.",
        "La beta puede cambiar o el desplazamiento específico ser permanente."),
    "recovery": ("Recuperación tras un shock",
        "El agotamiento tras una orden grande podría forzar a participantes tardíos a cerrar.",
        "Separar salto y actividad, estabilización de menor actividad y ruptura posterior.",
        "El shock puede reflejar nueva información y continuar sin recuperación."),
}
HOURS = {"swing": (24, 48, 72, 120, 168), "day": (4, 8, 12, 24)}


def panels(frames, step):
    """Un único calendario de referencia, incluso al operar un especialista residual."""
    factors = set(frames) == set(ASSETS)
    if factors:
        idx = frames["BTC"].index
        if any(not f.index.equals(idx) for f in frames.values()):
            raise ValueError("El factor de mercado necesita aperturas simultáneas.")
        returns = {k:f.close.pct_change(fill_method=None) for k,f in frames.items()}
    return {k:Panel(v, step, factors=(k, returns) if factors else None) for k,v in frames.items()}


def transition(labels):
    states = labels[["trend", "volatility"]]
    days = states.groupby(states.index.normalize()).first()
    known = days.ne("unknown").all(axis=1)
    changed = known & known.shift(fill_value=False) & days.ne(days.shift()).any(axis=1)
    return changed.reindex(labels.index, method="ffill")


def _test(left, op, right):
    return dict(left=left, op=op, right=right)


def _group(op, *args):
    return dict(op=op, args=list(args))


def _then(first, then):
    return dict(op="sequence", bars=6, first=first, then=then)


def _side(family, step, sign):
    same, other = ("gt", "lt") if sign > 0 else ("lt", "gt")
    extreme = "donchian_high:2" if sign > 0 else "donchian_low:2"
    structure = _test("close", same, extreme)
    body = _test("close", same, "open")
    setup = confirm = None
    if family == "persistence":
        suffix = "@1440" if step < 1440 else ""
        setup = _group("and", _test("roc:3"+suffix, same, 0), _test("leg4"+suffix, same, 0))
        trigger = structure
        if step < 240:
            confirm = _test("close@240", same, "ema:8@240")
    elif family == "residual":
        trigger = _test("residual", other, -1.5*sign)
        confirm = _test("vol_pct:50", "le", 90)
    else:
        jump = _group("and", _test("shock", other, -1.5*sign), _test("relative:20", "gt", 1.2))
        calm = _group("and", _test("relative:20", "lt", 1), body)
        trigger = _then(_then(jump, calm), structure)
    return dict(setup=setup, trigger=trigger, confirm=confirm, abstain=None, invalidation=None)


def anchor(c, family, style, step):
    name, hypothesis, rationale, risk = CATALOG[family]
    assets = [a for a in ASSETS if a in c["assets"] and (family != "residual" or a != "BTC")]
    if not assets:
        raise ValueError("La reversión frente a BTC requiere al menos otro contrato.")
    spec = templates.make("flow_activity", style, step)
    spec.update(id=family, name=name, hypothesis=hypothesis, rationale=rationale, limitations=risk,
                refutation="Descartar por insuficiencia, pérdidas tras fricción, riesgo o inestabilidad de ASD-07.",
                assets=assets, direction="both" if len(c["directions"]) == 2 else c["directions"][0],
                context=[v for v in (240,1440) if v>step],
                long=_side(family, step, 1), short=_side(family, step, -1))
    return plan.basic(c, rules.validate(spec), rationale)


def _each(rule, transform):
    result = deepcopy(rule)
    for side, sign in (("long", 1), ("short", -1)):
        transform(result[side], sign)
    return result


def _comparators(job):
    rule = job["rule"]
    if job["model"] != "rule":
        yield "sin modelo", {"model":"rule"}
        yield "predicción simple", {"model":"simple"}
        yield "contexto sin ML", {"model":"rule", "regime":"aligned"}
    if job["regime"] != "any":
        yield "sin régimen", {"regime":"any"}
    if rule["origin"] != "local" or rule["id"] not in CATALOG:
        for item in plan.controls(job):
            yield item["control"], item
        return
    if rule["id"] == "residual":
        for name, variable in (("reversión absoluta", "shock"), ("movimiento BTC", "btc_move"),
                               ("mercado sin el activo", "market_move")):
            def substitute(side, sign):
                side["trigger"] = _test(variable, "lt" if sign == 1 else "gt", -1.5*sign)
            yield name, dict(rule=_each(rule, substitute))
    if rule["id"] == "persistence":
        suffix = "@1440" if rule["step"]<1440 else ""
        def simple(side, sign):
            side["setup"] = _test("roc:7"+suffix, "gt" if sign == 1 else "lt", 0)
        yield "tendencia simple", dict(rule=_each(rule, simple))
        yield "riesgo reducido por volatilidad", dict(profile=job["profile"] | {"volatility":True})
        # La referencia compra una vez por tramo. No depende del disparador ni de las salidas del padre.
        def passive(side, sign):
            side.update(trigger=_test("close","gt" if sign==1 else "lt",0), setup=None, confirm=None)
        hold = (30 if rule["style"]=="scalp" else 1440)//rule["step"]
        ref = _each(rule, passive) | dict(hold=hold, cooldown=0, partial=False, breakeven=False, trailing=False)
        yield "pasiva", {"variant":"passive", "regime":"any", "model":"rule", "rule":ref}
    if rule["id"] == "recovery":
        def remove_break(side, sign):
            side["trigger"] = side["trigger"]["first"]
        def remove_volume(side, sign):
            first = side["trigger"]["first"]
            first["first"] = first["first"]["args"][0]
        yield "sin recuperación estructural", dict(rule=_each(rule, remove_break))
        yield "sin actividad del shock", dict(rule=_each(rule, remove_volume))
    for key in ("setup", "confirm", "trigger"):
        nodes = [rule[s][key] for s in ("long","short")]
        if not all(nodes):
            continue
        if key != "trigger":
            yield "sin "+key, dict(rule=_each(rule, lambda side,_:side.update({key:None})))
        if key != "trigger" or any(rule["long"][k] for k in ("setup","confirm")):
            def only(side, sign):
                side.update(trigger=side[key], setup=None, confirm=None, abstain=None)
            yield key+" aislado", dict(rule=_each(rule, only))
        if all(n["op"] in ("and","or") for n in nodes):
            for i in range(min(len(n["args"]) for n in nodes)):
                def part(side, sign):
                    side[key] = side[key]["args"][i]
                yield f"{key} · componente {i+1}", dict(rule=_each(rule, part))
        if all(n["op"] == "sequence" for n in nodes):
            for part in ("first", "then"):
                def single(side, sign):
                    side[key] = side[key][part]
                yield key+" · "+part, dict(rule=_each(rule, single))


def controls(job):
    parent = plan.key(job)
    for name, changes in _comparators(job):
        proposal = job | changes | dict(parent=parent, control=name, why="Contraste interior · "+name)
        if plan.key(proposal) != parent:
            yield proposal
