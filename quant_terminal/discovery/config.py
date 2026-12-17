"""Contrato cerrado del piloto y del banco de pruebas sintético."""
from hashlib import sha256
import json

PROTOCOL = "07cac41bd3ff1023f39932e3dcd3ae6e1ff83086"
ASSETS = ("BTC", "ETH", "NEAR", "AVAX", "LINK")
INTERVALS = ("1m", "5m", "15m", "30m", "1h", "4h", "1d")
SCENARIOS = ("iid", "common", "tails", "volatility", "ar", "drift", "signal", "partial")
CORE = ["log1", "log6", "range12", "rms24"]
GROUPS = {"price": CORE, "activity": CORE + ["volume24", "sin", "cos"],
          "structure": CORE + ["body", "atr14", "trend"],
          "relative": CORE + ["relative", "dispersion"]}
MODELS = ("logit", "boost", "tree", "ridge")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def experiment(options):
    if type(options) is not dict or options.get("source", "synthetic") not in ("synthetic", "asd"):
        raise ValueError("Fuente de investigación no autorizada.")
    fixed = options.get("source") == "asd"
    spec = dict(source="asd" if fixed else "synthetic", scenario="spot" if fixed else "common",
                seed=2701, assets=["BTC", "ETH"], interval="1h", target="up", horizon=4,
                models=["logit", "boost"], features=["price", "activity"], trials=16)
    if options.keys() - spec.keys() or (fixed and any(v != spec[k] for k, v in options.items())):
        raise ValueError("La investigación excede el protocolo autorizado.")
    spec.update(options)
    for key, allowed in (("assets", ASSETS), ("features", GROUPS), ("models", MODELS)):
        values = spec[key]
        if (type(values) is not list or not values or any(type(v) is not str or v not in allowed for v in values)
                or len(values) != len(set(values))):
            raise ValueError("Selección vacía, repetida o no disponible.")
        spec[key] = [v for v in allowed if v in values]
    if (spec["interval"] not in INTERVALS or spec["target"] not in ("up", "cost", "return")
            or not fixed and spec["scenario"] not in SCENARIOS
            or type(spec["seed"]) is not int or not 0 <= spec["seed"] < 2**31
            or type(spec["horizon"]) is not int or spec["horizon"] not in (2, 4, 6)
            or type(spec["trials"]) is not int or not 1 <= spec["trials"] <= 100
            or "relative" in spec["features"] and len(spec["assets"]) < 2
            or ("ridge" in spec["models"]) != (spec["target"] == "return")
            or "ridge" in spec["models"] and len(spec["models"]) != 1):
        raise ValueError("Revisá los modelos, variables, objetivo y presupuesto de búsqueda.")
    if spec["scenario"] in ("signal", "partial") and spec["interval"] == "1d":
        raise ValueError("La señal horaria requiere velas intradiarias.")
    if spec["scenario"] == "partial" and len(spec["assets"]) < 2:
        raise ValueError("La señal parcial requiere al menos dos activos.")
    return spec
