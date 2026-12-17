"""Receta registrada. Los recursos se eligen por separado de la hipótesis."""
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

PROTOCOL = "9fd253dc90b4cbe6c2b545e3304e0b81b6c6e6b9"
VERSION = "0.28.0"
RECIPE_SHA = "9ad7bab41c8035cff05be5862595345da6c501a6fef727e6523bb9333d7ec4e9"
SOURCES = ("perpetual", "asd02")
HOUR = timedelta(hours=1)
HISTORY = dict(design="full", assets=["BTC","ETH","NEAR","AVAX","LINK"],
               sha256="fdcaab24d16363ce8f20de4addc6c29253af55d64653afcb2edc5fd634700d56")


def read_recipe():
    raw = Path(__file__).with_name("recipe.json").read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != RECIPE_SHA:
        raise ValueError("La receta de ASD-02 cambió.")
    return json.loads(raw)


RECIPE = read_recipe()
BUDGET = RECIPE["budget"]
SCENARIOS = RECIPE["calibration"]["scenarios"]
ASSETS = RECIPE["assets"]
COLUMNS = RECIPE["groups"]["basis"]


def applies(config):
    return type(config) is dict and config.get("source") in SOURCES


def options():
    from .sources import available
    return dict(defaults=experiment({"source": "perpetual"}), recipe=RECIPE_SHA, scenarios=SCENARIOS,
                history=HISTORY, available=bool(HISTORY and available(HISTORY)),
                designs=RECIPE["designs"], budget=BUDGET, funded=RECIPE["funded"])


def limits(values, hw, historical):
    from ..resources import budget
    if historical and type(values) is dict:
        values = {"seconds": BUDGET["active_s"], "storage": BUDGET["per_run_mib"]} | values
    b = budget(values, hw)
    if (b["threads"] != 1 or b["seconds"] > BUDGET["active_s"] or b["storage"] > BUDGET["per_run_mib"]
            or historical and b["storage"]+BUDGET["reserve_mib"] > hw["free"]):
        raise ValueError("Límite de futuros excedido. Revisá hilos, tiempo y reserva de disco.")
    return b


def experiment(options):
    if type(options) is not dict or options.get("source") not in SOURCES:
        raise ValueError("Fuente de futuros no autorizada.")
    historical = options["source"] == "asd02"
    if historical and not HISTORY:
        raise ValueError("ASD-02 está bloqueado hasta verificar el preflight y las entradas.")
    spec = dict(source=options["source"], seed=RECIPE["seed"], interval="1h", target="return", horizon=4,
                scenario="historical" if historical else "common", design=HISTORY["design"] if historical else "synthetic",
                assets=HISTORY["assets"].copy() if historical else ["BTC", "ETH"],
                models=["ridge", "boost_return"], features=list(RECIPE["groups"]), trials=RECIPE["grid"]["count"])
    editable = set() if historical else {"assets", "seed", "scenario"}
    if any(k not in spec or k not in editable and (type(v) is not type(spec[k]) or v != spec[k])
           for k, v in options.items()):
        raise ValueError("Parámetros fuera del registro de futuros.")
    spec.update(options)
    assets = spec["assets"]
    if (type(assets) is not list or not assets or any(a not in ASSETS for a in assets)
            or len(set(assets)) != len(assets) or type(spec["seed"]) is not int or not 0 <= spec["seed"] < 2**31
            or not historical and spec["scenario"] not in SCENARIOS
            or spec["scenario"] == "partial" and ("BTC" not in assets or len(assets) < 2)):
        raise ValueError("Activos, semilla o escenario de futuros inválidos.")
    spec["assets"] = [a for a in ASSETS if a in assets]
    return spec


def start_date(design):
    return datetime.fromisoformat(RECIPE["designs"][design]["start"]).replace(tzinfo=UTC)


def windows(design, fold):
    if type(fold) is not int or fold not in range(3) or design not in RECIPE["designs"]:
        raise ValueError("Corte de futuros no autorizado.")
    dates = RECIPE["designs"][design]
    first = start_date(design)
    start, end = [(datetime.fromisoformat(d).replace(tzinfo=UTC)-first)//HOUR
                  for d in dates["outer"][fold:fold+2]]
    width = 24*dates["inner_days"]
    return (start-2*width, start-width), (start-width, start), (start, end)


def grid(config):
    c = experiment(config)
    rules = []
    g = RECIPE["grid"]
    for margin, level, group, model in product(g["margin_bp"], (0, 1), c["features"], c["models"]):
        names = RECIPE["groups"][group].copy()
        if model == "ridge":
            params = dict(alpha=g["ridge"][level], solver="cholesky")
            size = 1
        else:
            params = dict(n_estimators=g["boost"][level], random_state=RECIPE["seed"], max_depth=g["depth"],
                          learning_rate=g["learning_rate"], min_samples_leaf=g["min_leaf"], loss="squared_error")
            size = 3*params["n_estimators"]
        rules.append(dict(number=len(rules)+1, model=model, group=group, columns=names, params=params,
                          complexity=len(names)+size, threshold=margin, family="ASD-02", parent=f"{model}/{group}"))
    return rules
