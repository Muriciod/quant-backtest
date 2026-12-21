"""Mercados ficticios y clave de corrección. Solo el evaluador recibe la clave."""
from dataclasses import dataclass

import numpy as np

from ..multi import composer
from ..multi.contract import ASSETS, windows
from ..multi.data import aggregate

STRONG = ("long", "short", "both", "localized", "interaction")
NULLS = ("iid", "dependent", "tails", "volatility", "friction")
DIAGNOSTIC = ("rare", "weak", "decay", "gap", "stress", "hidden", "redundant")
CASES = STRONG + NULLS + DIAGNOSTIC


@dataclass(frozen=True)
class Truth:
    direction: np.ndarray
    edge_bp: np.ndarray
    rule: dict | None


def _innovations(rng, law, case, n):
    if law == "development":
        z = rng.normal(size=(n, 6))
    elif law == "verification":
        z = rng.uniform(-3**.5, 3**.5, size=(n, 6))
    elif law == "evaluation":
        z = rng.standard_t(8, size=(n, 6)) * (.75**.5)
    else:
        raise ValueError("Generador no registrado.")
    if case == "tails":
        z = rng.standard_t(3, size=z.shape)/3**.5
    share = 0 if case == "iid" else .4
    moves = share**.5*z[:, :1]+(1-share)**.5*z[:, 1:]
    if case == "dependent":
        moves[1:] *= np.where(abs(z[:-1, :1]) > .7, 1.6, .4)
    if case == "volatility":
        moves *= np.where(np.arange(n)[:, None]//96 % 2, 2., .35)
    return 16*np.clip(moves, -7, 7)


def generate(case, market_seed, law, design="demo", quarters=False):
    if case not in CASES or design not in ("demo", "mirror") or type(market_seed) is not int:
        raise ValueError("Solo se admiten paneles ficticios del protocolo.")
    n = windows(design, 2)[-1][1]
    per = 4 if quarters else 1
    noise, schedule, volume, payments = [np.random.default_rng(s) for s in np.random.SeedSequence(market_seed).spawn(4)]
    steps = np.arange(n)[:, None]
    target = int(schedule.integers(5))
    period = 120 if case == "rare" else 6
    pulse = (steps-schedule.integers(period, size=(1, 5))) % period == 0
    marker = schedule.choice([-1, 1], (n, 5))*pulse
    high = schedule.random((n, 5)) < .5
    direction = marker.copy()
    amplitude = 38.
    rule = composer.compose(composer.baseline(), family="flow")
    if case in NULLS:
        direction.fill(0)
        rule = None
    elif case in ("long", "short"):
        direction.fill(1 if case == "long" else -1)
        rule = composer.baseline()
        amplitude = 21.
    elif case in ("localized", "rare"):
        direction[:, np.arange(5) != target] = 0
        rule = composer.compose(rule, asset=ASSETS[target])
    elif case == "interaction":
        direction *= np.where(high, 1, -1)
        rule = composer.compose(rule, confirm=["volume"])
    elif case == "hidden":
        marker.fill(0)
        rule = None
    elif case == "weak":
        amplitude = 1.
    elif case == "decay":
        direction[windows(design, 1)[-1][0]:] = 0
    if case == "redundant":
        high.fill(True)

    # La clave decide en i. El primer incremento afectado comienza al abrir i+2.
    effect = direction*amplitude
    drift = np.zeros_like(effect)
    for lag in range(2, 3 if case in ("long", "short") else 6):
        drift[lag:] += effect[:-lag]
    moves = _innovations(noise, law, case, n*per)/per**.5 + np.repeat(drift, per, axis=0)/per
    factors = 1+moves/10000
    jumps = slice(200*per, None, 120*per)
    if case == "gap":
        factors[jumps] *= .85
    close = 100*np.cumprod(factors, axis=0)
    mark = close.copy()
    mark[per-1::per] *= 1+marker*.0008
    quote = volume.uniform(3.8e6, 4.2e6, close.shape)/per
    quote[per-1::per] *= np.where(high & pulse, 1+1.4*per, 1.)
    if case in ("friction", "stress"):
        quote *= .05
    frame = dict(quote=quote, funding=np.zeros_like(close), funding_mark=np.zeros_like(close),
                 funding_delay_ms=np.zeros_like(close))
    for prefix, price in (("", close), ("mark_", mark)):
        opening = np.vstack([np.full(5, 100.), price[:-1]])
        if case == "gap":
            opening[jumps] *= .85
        frame[prefix+"open"], frame[prefix+"close"] = opening, price
        frame[prefix+"high"] = np.maximum(opening, price)*1.0006
        frame[prefix+"low"] = np.minimum(opening, price)*.9994
    frame["volume"] = 2*quote/(frame["open"]+close)
    frame["buy"] = frame["volume"]*.5
    frame["buy"][per-1::per] *= 1+.6*marker
    frame["funding"][::8*per] = .002 if case in ("friction", "stress") else .0001
    if case == "friction":
        rates = frame["funding"][::8*per]
        rates *= payments.choice([-1, 1], rates.shape)
    elif case != "stress":
        frame["funding"][8*per::16*per] *= -1
    frame["funding_mark"][::8*per] = frame["mark_open"][::8*per]
    hourly = aggregate(frame, 4) if quarters else frame
    frames = {60: hourly, 240: aggregate(hourly, 4)}
    if quarters:
        frames[15] = frame
    return frames, Truth(direction, 10000*((1+effect/10000)**4-1), rule)
