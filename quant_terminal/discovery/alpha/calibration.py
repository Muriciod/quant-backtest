"""Mercados de prueba y precisión de la decisión conjunta ASD-04."""
from decimal import Decimal as D
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path

import numpy as np

from quant_backtest.data import Candle, MarketData
from ..adaptive.contract import ASSETS, HOUR, first, windows
from ..adaptive.economy import simulate
from ..adaptive.panel import origins
from ..config import digest
from ..futures.panel import Payment


RECIPE_SHA = "0bff61ac22869245c50f79c7a4027ac28b065ca12dfd9540b15fd686d5ef810d"


def _read():
    raw = Path(__file__).with_name("calibration.json").read_bytes()
    if sha256(raw).hexdigest() != RECIPE_SHA:
        raise ValueError("El contrato de calibración ASD-04 no coincide con el registro.")
    return json.loads(raw)


RECIPE = _read()
SCENARIOS = tuple(RECIPE["scenarios"])
GEN = RECIPE["generator"]


def experiment(index):
    if type(index) is not int or not 0 <= index < len(SCENARIOS)*len(RECIPE["local_seeds"]):
        raise ValueError("Trayectoria de calibración fuera de la agenda.")
    round_id, i = divmod(index, len(SCENARIOS))
    return dict(source="synthetic", design=RECIPE["design"], seed=RECIPE["local_seeds"][round_id],
                scenario=SCENARIOS[i])


def _drift(config, hours):
    s = config["scenario"]
    active = (hours-18) % GEN["cycle_hours"] < GEN["pulse_hours"]
    if s == "break":
        active &= hours < windows(config["design"], 0)[-1][1]
    direction = {"positive": 1, "negative": -1, "partial": 1, "break": 1}.get(s, 0)
    amplitude = direction*GEN["strong_bp"]
    if s == "friction":
        amplitude = GEN["weak_bp"]
    return (amplitude*active)[..., None] * ((np.arange(len(ASSETS)) == 0) | (s != "partial"))


def synthetic(config):
    design, seed, scenario = config["design"], config["seed"], config["scenario"]
    if (config["source"] != "synthetic" or design not in ("demo", "mirror")
            or type(seed) is not int or not 0 <= seed < 2**31 or scenario not in SCENARIOS):
        raise ValueError("Mercado ficticio fuera del registro de calibración.")
    start, n = first(design), windows(design, 2)[-1][1]
    rng = np.random.default_rng([seed, SCENARIOS.index(scenario)])
    shape = (n, len(ASSETS)+1)
    shocks = rng.standard_t(3, shape)/sqrt(3) if scenario == "tails" else rng.normal(size=shape)
    v = 0 if scenario == "iid" else GEN["common_variance"]
    noise = sqrt(v)*shocks[:, :1] + sqrt(1-v)*shocks[:, 1:]
    hours = np.arange(n)
    moves = GEN["noise_bp"]*np.clip(noise, -GEN["clip"], GEN["clip"])
    if scenario == "tails":
        moves *= np.where(hours[:, None] < n//2, .5, 1.5)
    if scenario == "dependence":
        moves[1:] *= np.where(abs(shocks[:-1, :1]) > .67449, 1.5, .5)
    moves += _drift(config, hours)
    wave = np.sin(hours*2*np.pi/GEN["cycle_hours"])
    for j, asset in enumerate(ASSETS):
        closes = 100*np.cumprod(1+moves[:, j]/10000)
        marks = closes/(1+5*wave/10000)
        quotes = rng.uniform(3e6, 7e6, n)
        shares = np.clip(.5+moves[:, j]/500, 0, 1)
        bars, prices, payments = [], [], {}
        a = ma = D(100)
        for i in range(n):
            at = start+i*HOUR
            b, mb, quote, share = (D(str(x[i])) for x in (closes, marks, quotes, shares))
            volume = 2*quote/(a+b)
            bars.append(Candle(at, a, max(a,b)*D("1.001"), min(a,b)*D(".999"), b, volume, quote,
                               1, volume*share, quote*share))
            prices.append(Candle(at, ma, max(ma,mb)*D("1.001"), min(ma,mb)*D(".999"), mb, D(0)))
            if i % 8 == 0:
                payments[i] = Payment(at, D("-.0001") if i % 16 else D(".0001"), ma)
            a, ma = b, mb
        identity = digest([RECIPE_SHA, design, seed, scenario, asset, closes.tolist(), marks.tolist(),
                           quotes.tolist(), shares.tolist(), "alternating-1bp"])
        yield MarketData(asset+"USDT", HOUR, tuple(bars), identity), tuple(prices), payments


def oracle(panel, bounds):
    """La deriva programada es conocida en el origen. Los shocks futuros nunca se consultan."""
    config = panel.config
    if config["source"] != "synthetic" or config["scenario"] not in SCENARIOS:
        raise ValueError("El oráculo solo admite el mercado artificial.")
    rule = RECIPE["oracle"]
    hours = origins(*bounds, rule["step"])[:, None]+2+np.arange(rule["horizon"])
    pred = 10000*(np.prod(1+_drift(config, hours)/10000, axis=1)-1)
    return {s: simulate(panel, *bounds, pred, rule, s)["metrics"] for s in ("base", "adverse")}


def aggregate(rows):
    """Una observación por campaña, sin sumar escenarios como réplicas."""
    from scipy.stats import binomtest

    counts = {}
    for row in rows:
        scenario = row["scenario"]
        favorable, cash = row["favorable"], row["cash"]
        if (scenario not in SCENARIOS or type(row["candidate"]) is not bool
                or type(favorable) is not int or type(cash) is not int
                or min(favorable, cash) < 0 or favorable+cash > 3):
            raise ValueError("Decisión sintética inconsistente.")
        c = counts.setdefault(scenario, dict(n=0, candidates=0, favorable=0, cash=0, partial=0))
        c["n"] += 1
        c["candidates"] += row["candidate"]
        c["favorable"] += favorable
        c["cash"] += cash
        c["partial"] += favorable > 0
    confidence = RECIPE["confidence"]
    for c in counts.values():
        k, n = c["candidates"], c["n"]
        p = (k+.5)/(n+1)
        c.update(interval=list(binomtest(k, n).proportion_ci(confidence, method="exact")),
                 upper95=binomtest(k, n, alternative="less").proportion_ci(confidence, method="exact").high,
                 mcse=sqrt(p*(1-p)/n))
    return counts
