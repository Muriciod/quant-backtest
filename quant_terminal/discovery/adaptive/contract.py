"""Límites publicados antes de simular. La ventana nunca envía código ni estrategias."""
from datetime import datetime, UTC
from hashlib import sha256
import json
from pathlib import Path

from ..futures.contract import HOUR, RECIPE as PREVIOUS, RECIPE_SHA as PARENT

PROTOCOL = "904f348797bddf26bc9f17c79f080faabae65c44"
PREFLIGHT = "851c81a242f88af174c37cc30212005ecdcbdebb"
ELIGIBILITY_SHA = "a72d9e53780dd91baa5c8b4540d19a18a46d0aaa5b0d38b5f6a3da873a10c966"
RECIPE_SHA = "95130b62c42582fd52d85920eacdd96ff1daeaaade9e4dd0177b34861751ac1d"


def read_recipe():
    data = Path(__file__).with_name("recipe.json").read_bytes()
    if sha256(data).hexdigest() != RECIPE_SHA:
        raise ValueError("Cambió la receta ASD-03. Verificá la distribución.")
    r = json.loads(data)
    if (PARENT != r["input"]["parent_recipe_sha256"]
            or any(r[k] != PREVIOUS[k] for k in ("cost_per_side_bp", "assets", "bootstrap", "funded",
                                                "capital_usdt", "funding_provision_bp", "proxy_stress_bp"))
            or any(r["selection"][k] != v for k,v in PREVIOUS["selection"].items())):
        raise ValueError("Las convenciones económicas de futuros no coinciden.")
    return r


RECIPE = read_recipe()
BUDGET = RECIPE["budget"]
GRID = RECIPE["grid"]
SEARCH = RECIPE["search"]
CALIBRATION = RECIPE["calibration"]
ASSETS = RECIPE["assets"]


def experiment(values):
    if type(values) is not dict or values.get("source") not in ("fictitious", "asd03"):
        raise ValueError("Elegí históricos ASD-03 o demostración ficticia.")
    real = values["source"] == "asd03"
    spec = dict(source=values["source"], design="history" if real else "demo",
                seed=RECIPE["seed"], scenario="historical" if real else "positive")
    editable = set() if real else {"seed", "scenario", "design"}
    if any(k not in spec or type(v) is not type(spec[k]) or k not in editable and v != spec[k]
           for k,v in values.items()):
        raise ValueError("Parámetros fuera del contrato de ASD-03.")
    spec.update(values)
    if not real and (not 0 <= spec["seed"] < 2**31 or spec["scenario"] not in CALIBRATION["scenarios"]
                     or spec["design"] not in ("mirror", "demo")):
        raise ValueError("Semilla, escenario o calendario ficticio no admitidos.")
    return spec


def first(design):
    return datetime.fromisoformat(RECIPE["designs"][design]["start"]).replace(tzinfo=UTC)


def windows(design, fold):
    if type(fold) is not int or not 0 <= fold < 3 or design not in RECIPE["designs"]:
        raise ValueError("Corte o diseño no registrado.")
    dates = RECIPE["designs"][design]
    start, end = [(datetime.fromisoformat(t).replace(tzinfo=UTC)-first(design))//HOUR
                  for t in dates["outer"][fold:fold+2]]
    width = 24*dates["inner_days"]
    return [(i,i+width) for i in range(start-RECIPE["inner_count"]*width, start, width)]+[(start,end)]


def batches(config):
    return SEARCH["demo_batches" if config["design"] == "demo" else "batches"]
