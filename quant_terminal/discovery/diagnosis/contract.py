"""Contrato exclusivo de paneles artificiales. La UI no especifica mercados ni agenda."""
from hashlib import sha256
import json
import sys

from ..alpha.contract import guard
from ..resources import capacity
from . import HERE, verify_reference
from .panels import DIAGNOSTIC, NULLS, STRONG

RECIPE_SHA = "567d9ce59f3900f1f91342a0282dd6eee8888adf2362ca5591de1d844590cd4b"
PROTOCOL_PATH = HERE.parents[2]/"docs"/"protocolo-cal-032.md"


def read_recipe():
    raw = (HERE/"recipe.json").read_bytes()
    if sha256(raw).hexdigest() != RECIPE_SHA:
        raise ValueError("La receta CAL-032 fue modificada.")
    recipe = json.loads(raw)
    verify_reference()
    if sha256(PROTOCOL_PATH.read_bytes()).hexdigest() != recipe["protocol_sha256"]:
        raise ValueError("Cambió el protocolo CAL-032.")
    if not getattr(sys, "frozen", False):
        for name, expected in recipe["files"].items():
            if sha256((HERE/name).read_bytes()).hexdigest() != expected:
                raise ValueError("Cambió la implementación de CAL-032 en "+name)
    if (tuple(recipe["strong"]) != STRONG or tuple(recipe["nulls"]) != NULLS
            or tuple(recipe["diagnostics"]) != DIAGNOSTIC):
        raise ValueError("No coincide el universo de casos de CAL-032.")
    return recipe


RECIPE = read_recipe()
PROFILES = RECIPE["profiles"]
PROTOCOL = RECIPE["protocol_sha256"]


def sizes(tier):
    plan = RECIPE["tiers"][tier]
    if tier == "full":
        return [plan["first"]]+[plan["size"]]*plan["extra"]
    return list(plan)


def jobs(preset):
    plan, ladder = PROFILES[preset], RECIPE["ladder"]
    pairs = []
    offset = 0
    for i in range(plan.get("rounds",1)):
        cases = plan.get("examples", STRONG+NULLS)
        if i < plan.get("secondary",0):
            cases += DIAGNOSTIC
        for case in cases:
            pairs.append(dict(index=len(pairs),case=case,market=plan["market"]+offset,
                              research=plan["research"]+offset,tier="reduced"))
            offset += 1
        if preset == "night" and i+1 == ladder["after"]:
            for tier in ladder["tiers"]:
                pairs.append(dict(index=len(pairs),case=ladder["case"],market=ladder["market"],
                                  research=ladder["research"],tier=tier))
    return pairs


def experiment(values, preset):
    if type(values) is not dict or type(preset) is not str or preset not in PROFILES:
        raise ValueError("Perfil de diagnóstico inválido.")
    p = PROFILES[preset]
    spec = dict(source="cal032",preset=preset,workers=2,quota=p["quota"],seconds=p["seconds"])
    for k,v in values.items():
        if k not in spec or type(v) is not type(spec[k]) or k in ("preset","source") and spec[k]!=v:
            raise ValueError("Opción no registrada en CAL-032.")
        spec[k] = v
    if (spec["workers"] not in (1,2) or not p["quota"] <= spec["quota"] <= 8192
            or not p["close"]+60 <= spec["seconds"] <= p["seconds"]
            or preset=="pilot" and (spec["seconds"]!=p["seconds"] or spec["quota"]!=p["quota"])):
        raise ValueError("Revisá los límites de tiempo, espacio y trabajadores.")
    return spec


def limits(hw,spec,spent=0,scale=None):
    preset = spec["preset"]
    p = PROFILES[preset]
    quota = spec["quota"]
    if hw["free"]+spent < quota+8192:
        raise ValueError("Falta espacio para la sesión y la reserva de 8 GiB.")
    ram = min(hw["ram"]//2, hw["available"]*7//10, hw["available"]-1024)
    large = preset == "night"
    max_workers = (ram-(3072 if large else 512))//(2048 if large else 512)
    workers = min(spec["workers"],capacity(hw),max_workers)
    if workers < 1:
        raise ValueError("Memoria insuficiente para la calibración.")
    plan = jobs(preset)
    trials = 6*sum(sum(sizes(row["tier"])) for row in plan)
    return dict(preset=preset,workers=workers,threads=1,scale=scale or workers,ram=ram,
                seconds=spec["seconds"],cpu=min(p["cpu"],3*spec["seconds"]),close=p["close"],
                output=quota,storage=quota//2,reserve=8192,trials=trials,pairs=len(plan))


def projection(b):
    return b["trials"]
