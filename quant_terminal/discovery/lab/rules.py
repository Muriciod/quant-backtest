"""Contrato cerrado y condiciones causales compartidas por el editor y la búsqueda."""
from copy import deepcopy
from functools import reduce
import json
import operator
import re

import numpy as np
import pandas as pd

from ..config import ASSETS, canonical, digest
from .indicators import Panel, SCHEMA, STEPS as INTERVALS, UNITS, reference

_PROPS = SCHEMA["properties"]
_DEFS = SCHEMA["$defs"]
_HOLDS = {(p["style"]["const"], p["step"]["const"]): p["hold"]
          for p in (branch["properties"] for branch in SCHEMA["oneOf"])}
STEPS = {style: tuple(step for key, step in _HOLDS if style == key) for style in _PROPS["style"]["enum"]}
_TEXT = ("name", "hypothesis", "rationale", "refutation", "limitations")
_CMP = dict(gt=operator.gt, ge=operator.ge, lt=operator.lt, le=operator.le,
            eq=operator.eq, ne=operator.ne)
_KEYS = {}
for _branch in _DEFS["node"]["oneOf"]:
    _op = _branch["properties"]["op"]
    for _name in _op.get("enum", [_op.get("const")]):
        _KEYS[_name] = set(_branch["required"])


def _number(value, spec):
    kinds = (int,) if spec["type"] == "integer" else (int, float)
    return type(value) in kinds and spec["minimum"] <= value <= spec["maximum"]


def _threshold(name, value):
    if type(value) not in (int, float) or not -1e12 <= value <= 1e12:
        return False
    unit = UNITS[name]
    if unit == "percent":
        return 0 <= value <= 100
    if unit == "event":
        return value in (-1, 0, 1)
    if unit == "flag":
        return value in (0, 1)
    if unit == "count":
        return value >= 0 and int(value) == value
    if name == "flow":
        return -1 <= value <= 1
    if unit in ("price", "atr", "quote") or name in ("width", "relative", "volume", "buy",
                                                    "count_relative", "atr", "std"):
        return value >= 0
    return True


def _node(node, rule, budget, depth=1):
    # Acotar antes de descender también detiene ciclos y árboles compartidos explosivos.
    if type(node) is not dict or depth > 8 or budget < 1:
        raise ValueError("Condición ausente, circular o excesiva. Máximo 8 niveles y 96 nodos.")
    op = node.get("op")
    if type(op) is not str or node.keys() != _KEYS.get(op):
        raise ValueError("Operador desconocido o campos fuera de la gramática.")
    if "bars" in node and not _number(node["bars"], _DEFS["bars"]):
        raise ValueError("El plazo debe ser de 1 a 500 velas.")

    def indicator(ref):
        return reference(ref, rule["step"], rule["context"])[0]

    children = []
    if op in ("and", "or"):
        children = node["args"]
        if type(children) is not list or not 2 <= len(children) <= 8:
            raise ValueError("Un grupo requiere entre 2 y 8 condiciones.")
    elif op in ("not", "within", "consecutive"):
        children = [node["arg"]]
    elif op == "sequence":
        children = [node["first"], node["then"]]
    elif op == "retest":
        if UNITS[indicator(node["level"])] != "price" or node["side"] not in ("long", "short"):
            raise ValueError("El retesteo requiere un nivel de precio y una dirección.")
    elif op == "window":
        if (node["zone"] not in ("UTC", "America/New_York") or rule["step"] == 1440
                or any(type(node[k]) is not str or not re.fullmatch(_DEFS["clock"]["pattern"], node[k])
                       for k in ("start", "end"))
                or node["start"] == node["end"]):
            raise ValueError("Ventana intradiaria inválida.")
    else:
        left, right = indicator(node["left"]), node["right"]
        if type(right) is str:
            if UNITS[left] != UNITS[indicator(right)]:
                raise ValueError("Los indicadores comparados deben tener la misma unidad.")
        elif not _threshold(left, right):
            raise ValueError("Umbral incompatible con el indicador.")
    budget -= 1
    for child in children:
        budget = _node(child, rule, budget, depth + 1)
    return budget


def validate(rule):
    """Verificación estructural y semántica. Devuelve una copia independiente."""
    if type(rule) is not dict or rule.keys() != _PROPS.keys():
        raise ValueError("Faltan campos o hay propiedades ajenas a la estrategia.")
    for key, spec in _PROPS.items():
        value = rule[key]
        if "const" in spec:
            valid = type(value) is type(spec["const"]) and value == spec["const"]
        elif "enum" in spec:
            valid = type(value) is type(spec["enum"][0]) and value in spec["enum"]
        elif spec.get("type") in ("number", "integer"):
            valid = _number(value, spec)
        elif spec.get("type") == "boolean":
            valid = type(value) is bool
        elif key == "id":
            valid = type(value) is str and re.fullmatch(spec["pattern"], value)
        elif key in _TEXT:
            valid = (type(value) is str and 0 < len(value) <= spec.get("maxLength", 1000)
                     and value.strip() and value.isprintable()
                     and re.fullmatch(_DEFS["text"]["pattern"], value))
        elif key in ("assets", "context"):
            allowed = spec["items"]["enum"]
            valid = (type(value) is list and spec.get("minItems", 0) <= len(value) <= len(allowed)
                     and all(type(v) is type(allowed[0]) and v in allowed for v in value)
                     and len(value) == len(set(value)))
        else:
            valid = type(value) is dict and value.keys() == set(_DEFS["side"]["required"])
        if not valid:
            raise ValueError(f"Valor inválido en {key}.")
    bounds = _HOLDS.get((rule["style"], rule["step"]))
    if bounds is None or not bounds.get("minimum", 1) <= rule["hold"] <= bounds["maximum"]:
        raise ValueError("Modalidad, intervalo y duración incompatibles.")
    if any(m <= rule["step"] or m % rule["step"] for m in rule["context"]):
        raise ValueError("Los intervalos de contexto deben ser superiores y divisibles.")
    budget = 96
    for side in ("long", "short"):
        for key, node in rule[side].items():
            if key == "trigger" or node is not None:
                budget = _node(node, rule, budget)
    return deepcopy(rule)


def loads(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Campo JSON repetido.")
        return obj

    if type(text) not in (str, bytes) or len(text) > 65536:
        raise ValueError("Se esperaba JSON acotado.")
    try:
        return validate(json.loads(text, object_pairs_hook=unique))
    except (RecursionError, json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError("JSON inválido o demasiado profundo.") from exc


def fingerprint(rule):
    """Identidad de reglas ejecutables, independiente de la autoría y metadatos."""
    spec = validate(rule)
    # Day y Swing se solapan a 24 h. Scalping de 15 min también admite un cierre intradía.
    day = _HOLDS.get(("day", spec["step"]))
    if day and spec["hold"] <= day["maximum"]:
        spec["style"] = "day"
    for key in ("id", "version", "origin", "context", *_TEXT):
        del spec[key]
    if spec["stop"] == "structure":
        del spec["atr_mult"]
    if spec["target"] == "structure":
        del spec["reward"]
    spec["assets"] = [asset for asset in ASSETS if asset in spec["assets"]]
    for side in ("long", "short"):
        if spec["direction"] not in (side, "both"):
            del spec[side]

    def normalize(value):
        if type(value) is dict:
            result = {k: normalize(v) for k, v in value.items()}
            if "args" in result:
                result["args"].sort(key=canonical)
            return result
        if type(value) is list:
            return [normalize(v) for v in value]
        return int(value) if type(value) is float and value.is_integer() else value

    return digest(normalize(spec))


def _window(panel, node):
    def minute(s):
        return int(s[:2]) * 60 + int(s[3:])

    local = (panel.index + pd.Timedelta(minutes=panel.step)).tz_convert(node["zone"])
    now = local.hour * 60 + local.minute
    start, end = minute(node["start"]), minute(node["end"])
    combine = operator.and_ if start < end else operator.or_
    return pd.Series(combine(now >= start, now < end), index=panel.index, dtype="boolean")


def _retest(panel, node, reset):
    side = 1 if node["side"] == "long" else -1
    price = panel.get("close").to_numpy() * side
    level = panel.get(node["level"]).to_numpy() * side
    extreme = panel.get("low" if side == 1 else "high").to_numpy() * side
    breaks = np.r_[False, (price[1:] > level[1:]) & (price[:-1] <= level[1:])]
    i = np.arange(len(price))
    born = np.maximum.accumulate(np.where(breaks, i, -1))
    frozen = level[born.clip(min=0)]
    touch = (i > born) & (extreme <= frozen)
    visited = np.maximum.accumulate(np.where(touch | reset, i, -1))
    active = (born >= 0) & (i - born <= node["bars"]) & (np.r_[-1, visited[:-1]] < born)
    result = active & touch & (price > frozen)
    return pd.Series(result, index=panel.index, dtype="boolean").mask(np.isnan(level))


def _condition(node, panel, reset):
    def child(arg):
        return _condition(arg, panel, reset)

    op = node["op"]
    if op in ("and", "or"):
        return reduce(operator.and_ if op == "and" else operator.or_, map(child, node["args"]))
    if op == "not":
        return ~child(node["arg"])
    if op == "window":
        return _window(panel, node)
    if op == "retest":
        return _retest(panel, node, reset)
    if op in ("within", "consecutive", "sequence"):
        bars = node["bars"]
        event = child(node["first"] if op == "sequence" else node["arg"]).mask(reset, False)
        if op == "consecutive":
            hits = event.rolling(bars).sum()
            return hits.eq(bars).astype("boolean").mask(hits.isna())
        if op == "sequence":
            event = event.shift()
        i = np.arange(len(event))
        last = np.maximum.accumulate(np.where(event.fillna(False), i, -1))
        cleared = np.maximum.accumulate(np.where(reset, i, -1))
        active = (last > cleared) & (i - last < bars)
        recent = pd.Series(active, index=panel.index, dtype="boolean")
        recent = recent.mask(~active & (event.rolling(bars, min_periods=1).count() < bars))
        return recent & child(node["then"]) if op == "sequence" else recent
    right = node["right"]
    diff = panel.get(node["left"]) - (panel.get(right) if type(right) is str else right)
    if op in _CMP:
        return _CMP[op](diff, 0).astype("boolean").mask(diff.isna())
    signed = diff if op == "cross_up" else -diff
    previous = signed.shift()
    for ref in (node["left"], right):
        if type(ref) is str and ref.startswith(("vwap_day", "vwap_week", "vwap_z")):
            name, _, native = reference(ref, panel.step, INTERVALS)
            source = panel.index - pd.Timedelta(minutes=native - panel.step)
            reset_at = source == source.normalize()
            if name == "vwap_week":
                reset_at &= source.day_of_week == 0
            previous = previous.mask(reset_at)
    return ((signed > 0) & (previous <= 0)).astype("boolean").mask(signed.isna() | previous.isna())


def signals(rule, frame, *, include_levels=True):
    """Decisiones al cierre. El motor aplica la apertura posterior, la cuenta y el cooldown."""
    spec = validate(rule)
    panel = frame if isinstance(frame, Panel) else Panel(frame, spec["step"])
    if spec["step"] != panel.step:
        raise ValueError("La temporalidad no coincide con el panel.")
    out = {}
    for side in ("long", "short"):
        if spec["direction"] not in ("both", side):
            out[side] = out["exit_" + side] = False
            continue
        blocks = spec[side]
        reset = np.zeros(len(panel.index), dtype=bool)
        if blocks["invalidation"] is not None:
            invalid = _condition(blocks["invalidation"], panel, reset)
            out["exit_" + side] = invalid.fillna(False).to_numpy(dtype=bool)
            reset = invalid.fillna(True).to_numpy(dtype=bool)
        else:
            out["exit_" + side] = False
        enter = _condition(blocks["trigger"], panel, reset) & ~reset
        for key in ("setup", "confirm", "abstain"):
            if blocks[key] is not None:
                condition = _condition(blocks[key], panel, reset)
                enter &= ~condition if key == "abstain" else condition
        out[side] = enter.fillna(False).to_numpy(dtype=bool)
    both = out["long"] & out["short"]
    out["long"] &= ~both
    out["short"] &= ~both
    out.update(atr=panel.get("atr:14"))
    if include_levels or "structure" in (spec["stop"], spec["target"]):
        out.update(support=panel.get("support"), resistance=panel.get("resistance"))
    return pd.DataFrame(out, index=panel.index).join(panel.regimes())
