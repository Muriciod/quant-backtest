"""Contrato de presupuestos. La agenda finita de ASD-06 se conserva como referencia."""
from copy import deepcopy
from itertools import product
import re

from ..config import ASSETS, digest
from . import codex, rules, templates
from .engine import MODELS, REGIMES

DEFAULT = dict(source="synthetic", mode="local", preset="local", seconds=28800, trials=120000,
               cpu=57600, ram=4096, storage=2048, workers=1, calls=0, context=8192, model="gpt-5-mini",
               consent=False, styles=["day", "swing"], steps=[60, 240, 15, 1440], assets=list(ASSETS),
               directions=["long","short"], models=list(MODELS), leverages=[1, 2, 3, 5, 10],
               margins=["isolated","cross"], variable=True, rules=[], specific=False, duration="deep",
               weights=dict(swing=45, day=40, scalp=15), stage="development")
PROFILES = dict(quick=900, explore=7200, deep=28800, intensive=86400, custom=86400)
RANGES = dict(seconds=(10, 86400), trials=(1, 120000), cpu=(10, 432000), ram=(512, 16384),
              storage=(32, 8192), workers=(1, 4), calls=(0, 25), context=(4096, 65536))
DOMAINS = dict(styles=tuple(rules.STEPS), steps=(1, 5, 15, 60, 240, 1440), assets=ASSETS,
               directions=("long", "short"), models=MODELS, leverages=(1, 2, 3, 5, 10),
               margins=("isolated", "cross"))
PAIRS = (("flow", "relative:20"), ("roc:6", "count_relative:20"), ("rsi:14", "relative:20"),
         ("flow", "vol_pct:50"), ("roc:6", "relative:20"), ("flow", "count_relative:20"))


def configure(options):
    if type(options) is not dict or options.keys()-DEFAULT.keys():
        raise ValueError("Configuración no reconocida.")
    c = deepcopy(DEFAULT | options)
    if (c["source"] not in ("historical", "synthetic", "calibration") or c["mode"] not in ("local", "codex", "manual")
            or type(c["preset"]) is not str or c["preset"] not in codex.PROFILES
            or any(type(c[k]) is not bool for k in ("consent", "variable", "specific"))
            or type(c["model"]) is not str or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", c["model"])):
        raise ValueError("Revisá la fuente, el perfil y el modelo.")
    for k, (low, high) in RANGES.items():
        if k == "trials" and c["source"] == "calibration" and c["stage"] == "evaluation":
            high = 361440
        if type(c[k]) is not int or not low <= c[k] <= high:
            raise ValueError(f"Revisá {k} ({low}–{high}).")
    weights = c["weights"]
    if (type(weights) is not dict or weights.keys()!=DEFAULT["weights"].keys()
            or any(type(n) is not int or n < 0 for n in weights.values()) or sum(weights.values()) != 100):
        raise ValueError("Los tres porcentajes deben ser enteros no negativos y sumar 100.")
    if (type(c["duration"]) is not str or c["duration"] not in PROFILES or
            c["seconds"] > PROFILES[c["duration"]] or c["stage"] not in ("development","evaluation")
            or c["source"]!="calibration" and c["stage"]!="development"):
        raise ValueError("Duración o etapa fuera del registro.")
    if "cpu" in options and c["cpu"] > 5*c["seconds"]:
        raise ValueError("El límite de CPU no puede superar cinco veces el tiempo activo.")
    c["cpu"] = min(5*c["seconds"], c["cpu"])
    for key, domain in DOMAINS.items():
        values = c[key]
        if (type(values) is not list or not values or len(values) > len(domain)
                or any(type(x) is not type(domain[0]) or x not in domain for x in values)
                or len(set(values)) != len(values)):
            raise ValueError("Selección vacía, repetida o inválida en "+key)
    if any(not set(c["steps"]).intersection(rules.STEPS[s]) for s in c["styles"]):
        raise ValueError("Elegí una temporalidad compatible con cada modalidad.")
    if c["source"] == "historical" and ("scalp" in c["styles"] or min(c["steps"]) < 15):
        raise ValueError("Scalping requiere datos de ejecución adicionales. Disponible en sintéticos.")
    if not any(weights[k] for k in c["styles"]) and not c["specific"]:
        raise ValueError("Asigná presupuesto a una modalidad habilitada.")
    if type(c["rules"]) is not list or len(c["rules"]) > 10 or c["specific"] and not c["rules"]:
        raise ValueError("Elegí entre una y diez reglas para comparar.")
    c["rules"] = [rules.validate(r) | {"origin": "human"} for r in c["rules"]]
    for rule in c["rules"]:
        allowed(rule, c)
    if c["source"] == "calibration":
        final = c["stage"] == "evaluation"
        seconds = 86400 if final else 1800
        c.update(mode="local", preset="local", trials=min(361440 if final else 3240, c["trials"]),
                 seconds=min(c["seconds"],seconds), storage=min(c["storage"],4096 if final else 256),
                 cpu=min(c["cpu"],seconds), rules=[], specific=False, workers=1)
    if c["mode"] != "codex" or not c["consent"] or c["specific"]:
        c.update(calls=0, consent=False)
    else:
        limit = codex.PROFILES[c["preset"]]
        c["calls"] = min(c["calls"], limit) if c["preset"] == "custom" else limit
    return c


def allowed(rule, c):
    if (rule["step"] not in c["steps"] or rule["style"] not in c["styles"]
            or not set(rule["assets"]) <= set(c["assets"])
            or (len(c["directions"]) == 1 and rule["direction"] not in c["directions"])):
        raise ValueError("La estrategia sale de los límites elegidos.")


def key(job):
    return digest([rules.fingerprint(job["rule"]), job["model"], job["profile"], job["regime"], job["variant"]])


def specialization(row, c):
    return len(row["assets"]) < len(c["assets"]), len(c["directions"]) == 2 and row["direction"] != "both"


def basic(c, rule, why="Regla registrada"):
    return dict(rule=rule, model="rule", profile=dict(leverage=c["leverages"][0], margin=c["margins"][0],
                variable=False), regime="any", variant="base", why=why, parent="", control="")


def pair(rule, a, b, sequential):
    r = deepcopy(rule)
    r.update(id="pair_"+a.split(":")[0]+"_"+b.split(":")[0]+("_seq" if sequential else "_sync"),
             name=f"{a} + {b} · "+("secuencia" if sequential else "simultánea"),
             hypothesis="La actividad puede condicionar una señal direccional débil.",
             rationale="Comparar la combinación con sus componentes en el mismo calendario.")
    for side, sign in (("long", 1), ("short", -1)):
        bias = dict(left=a, op="gt" if sign > 0 else "lt", right={"flow": .1*sign, "rsi:14": 50, "roc:6": 0}[a])
        activity = dict(left=b, op="gt", right=60 if b == "vol_pct:50" else 1.2)
        r[side] = dict(trigger=dict(op="sequence", first=activity, then=bias, bars=3) if sequential else bias,
                       confirm=None if sequential else activity, setup=None, abstain=None, invalidation=None)
    return rules.validate(r)


def controls(job):
    r = job["rule"]
    parent = key(job)
    def control(label, **diff):
        return job | diff | dict(why="Contraste interior", control=label, parent=parent)
    for k in ("setup", "confirm", "abstain"):
        if any(r[s][k] for s in ("long", "short")):
            other = deepcopy(r)
            for side in ("long", "short"):
                other[side][k] = None
            yield control("sin "+k, rule=other)
    for k in ("setup", "confirm", "trigger"):
        simple = deepcopy(r)
        if not all(r[s][k] for s in ("long","short")):
            continue
        for s in ("long", "short"):
            simple[s].update(trigger=r[s][k], setup=None, confirm=None, abstain=None)
        yield control(k+" aislado", rule=simple)
    if all(r[s]["trigger"]["op"] == "sequence" for s in ("long", "short")):
        for part in ("first", "then"):
            simple = deepcopy(r)
            for side in ("long", "short"):
                simple[side].update(trigger=r[side]["trigger"][part], setup=None, confirm=None, abstain=None)
            yield control("secuencia · "+part, rule=simple)
    for slot in ("setup", "confirm"):
        nodes = [r[s][slot] for s in ("long","short")]
        if all(n and n["op"] in ("and","or") for n in nodes):
            for i in range(min(len(n["args"]) for n in nodes)):
                partial = deepcopy(r)
                for side in ("long", "short"):
                    args = partial[side][slot]["args"]
                    args.pop(i)
                    if len(args) == 1:
                        partial[side][slot] = args[0]
                yield control(f"sin {slot} {i+1}", rule=partial)
    for variant in ("rotate", "delay", "slip", "late"):
        yield control(dict(rotate="señal desplazada un día", delay="latencia", slip="doble slippage",
                           late="inicio +7 días")[variant], variant=variant)
    if r["stop"] == "atr" and .12 <= r["atr_mult"] <= 9:
        for factor in (.9, 1.1):
            yield control(f"ATR × {factor}", rule=r | dict(atr_mult=round(r["atr_mult"]*factor, 4)))


def agenda(c):
    for r in c["rules"]:
        yield basic(c, r, "Regla del editor")
    for r in c["rules"]:
        yield from controls(basic(c, r))
    if c["specific"]:
        return
    both = "both" if len(c["directions"]) == 2 else c["directions"][0]
    assets = [a for a in ASSETS if a in c["assets"]]
    bases = []
    for step in c["steps"]:
        for style in c["styles"]:
            if step not in rules.STEPS[style]:
                continue
            group = []
            for template in templates.library():
                try:
                    r = templates.make(template["id"], style, step)
                except ValueError:
                    continue
                group.append(basic(c, r | dict(assets=assets, direction=both)))
            anchor = next(j for j in group if j["rule"]["id"] == "flow_activity")
            for sequential in (False, True):
                for a, b in PAIRS:
                    group.append(basic(c, pair(anchor["rule"], a, b, sequential), "Cobertura de pares sin poda"))
            bases.append(group)
            yield from group
    for group in bases:
        for job in group:
            yield from controls(job)
    for group in bases:
        for job in group:
            parent = key(job)
            for model in c["models"]:
                if model != "rule":
                    yield job | dict(model=model, why="Filtro de movimiento posterior", parent=parent)
            for regime in REGIMES[1:]:
                yield job | dict(regime=regime, why="Especialista de régimen previo", parent=parent)
        for job in group:
            parent = key(job)
            for leverage, margin, variable in product(c["leverages"], c["margins"], (False, True) if c["variable"] else (False,)):
                profile = dict(leverage=leverage, margin=margin, variable=variable)
                if profile != job["profile"]:
                    yield job | dict(profile=profile, why="Comparar reserva y exposición efectiva", parent=parent)
        for universe, direction in product([assets]+[[a] for a in assets], [both]+c["directions"]):
            if universe == assets and direction == both:
                continue
            for job in group:
                specialist = job | dict(rule=job["rule"] | dict(assets=universe, direction=direction),
                                        why="Contrastar especialización por símbolo y lado", parent=key(job))
                yield specialist
                yield specialist | dict(regime="aligned", why="Aceptar solo el lado de la tendencia previa",
                                        parent=key(specialist))


def evolve(job):
    r = job["rule"]
    if r["origin"] != "local" or job["model"] != "rule" or job["regime"] != "any" or r["version"] >= 4:
        return
    for indicator, threshold in (("relative:20", 1.2), ("vol_pct:50", 60), ("adx:14", 25)):
        v = deepcopy(r)
        for side in ("long", "short"):
            existing = v[side]["confirm"]
            check = dict(op="gt", left=indicator, right=threshold)
            v[side]["confirm"] = dict(op="and", args=[existing, check]) if existing else check
        v["version"] += 1
        yield job | dict(rule=v, control="", why="Probar si "+indicator+" filtra las entradas del padre interior", parent=key(job))
