"""Calibración externa de 0.23.0. No recibe datos de mercado."""
import argparse
import platform
from math import sqrt
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from quant_backtest.bootstrap import block_starts
from quant_backtest.calibration import _ar
from quant_backtest.feasibility_power import simulate
from quant_backtest.reporting import _write_json
from research import leadlag_0210, oi_0220
from research.report_0120 import table

SCENARIOS = ("shared", "clusters", "cross", "ar", "overlap", "t3", "vol", "persistent")
N = 2000
DAYS = 182
SIGMA = 120/sqrt(2)


def planners():
    t = pd.date_range("2001-01-01", periods=2*DAYS, freq="12h", tz="UTC")
    pairs = pd.DataFrame(dict(anchor=t, control=t-pd.Timedelta(days=28), vol=30., control_vol=30.))
    return dict(cml=leadlag_0210.power(t, True), oi=oi_0220.power(pairs, True))


def panel(rng, name, size):
    """Panel × reloj × contrato × pata. Los factores son independientes entre patas."""
    clocks = 2*DAYS
    if name in ("shared", "clusters"):
        x = rng.normal(size=(size, clocks, 1, 2))
        if name == "clusters":
            day = rng.normal(size=(size, DAYS, 1, 2)).repeat(2, axis=1)
            week = rng.normal(size=(size, DAYS//7, 1, 2)).repeat(14, axis=1)
            x = sqrt(.9)*x + .3*day + .1*week
        return SIGMA*x.repeat(4, axis=2)
    if name not in SCENARIOS:
        raise ValueError(name)
    shape = (size, clocks + 7*(name == "overlap"), 5, 2)
    z = rng.standard_t(3, size=shape)/sqrt(3) if name == "t3" else rng.normal(size=shape)
    x = sqrt(.6)*z[:, :, :1] + sqrt(.4)*z[:, :, 1:]
    if name == "ar":
        x = _ar(x.swapaxes(0, 1)).swapaxes(0, 1)
    elif name == "overlap":
        x = np.lib.stride_tricks.sliding_window_view(x, 8, axis=1).sum(axis=-1)/sqrt(8)
    elif name == "vol":
        x[:, :DAYS] *= .5
        x[:, DAYS:] *= 1.5
    elif name == "persistent":
        flips = np.where(rng.random((size, DAYS, 1, 2)) < .03, -1, 1)
        flips[:, 0] = rng.choice([-1, 1], (size, 1, 2))
        x += .5*np.cumprod(flips, axis=1).repeat(2, axis=1)
    return SIGMA*x


def block_means(data, starts):
    # Sumar las dos columnas sobre los mismos bloques sin expandir cada día.
    sums = np.vstack([np.zeros(data.shape[1]), data.cumsum(axis=0)])
    ends = starts + np.minimum(7, len(data) - 7*np.arange(starts.shape[1]))
    return (sums[ends]-sums[starts]).sum(axis=1)/len(data)


def wilson(p, n):
    z = NormalDist().inv_cdf(.975)
    center = p+z*z/(2*n)
    radius = z*sqrt(p*(1-p)/n+z*z/(4*n*n))
    return [(center+s*radius)/(1+z*z/n) for s in (-1, 1)]


def rates(values, n):
    result = {}
    for key, value in values.items():
        result[key] = value
        result[key+"_lo"], result[key+"_hi"] = wilson(value, n)
    return result


def metrics(lo, hi, planned):
    cover = (lo <= 0) & (hi >= 0)
    needed = (-lo).max(axis=1)
    n = len(lo)
    out = rates(dict(both_zero=(needed < 0).mean(), any_zero=(lo > 0).any(axis=1).mean(),
                     false_net=(lo[:, 0] > 0).mean(), false_excess=(lo[:, 1] > 0).mean(),
                     cover_net=cover[:, 0].mean(), cover_excess=cover[:, 1].mean(),
                     cover_both=cover.all(axis=1).mean(), power10=(needed < 10).mean(),
                     power20=(needed < 20).mean(), power_mde=(needed < planned).mean()), n)
    delta = 1.96*sqrt(.16/n)
    out["mde80"], out["mde80_lo"], out["mde80_hi"] = np.quantile(
        needed, [.8, max(0, .8-delta), min(1, .8+delta)], method="higher")
    return out


def compare(index, seed, plan):
    name = SCENARIOS[index]
    rng = np.random.default_rng(seed)
    center = np.empty((N, 2))
    bounds = np.empty((2, N, 2))
    for first in range(0, N, 50):
        x = panel(rng, name, min(50, N-first))
        daily = x.reshape(len(x), DAYS, 8, 2).mean(axis=2)
        daily[:, :, 1] = daily[:, :, 0] - daily[:, :, 1]
        for i, data in enumerate(daily, first):
            center[i] = data.mean(axis=0)
            starts = block_starts(DAYS, 7, 499, [2300, index, i, 7])
            bounds[:, i] = np.quantile(block_means(data, starts), [.05, .95], axis=0)
    for method, count in (("plan", plan["effective"]), ("naive", DAYS*8), ("mbb7", None)):
        if count:
            width = NormalDist().inv_cdf(.95)*np.array([SIGMA, 120])/sqrt(count)
            lo, hi = center-width, center+width
        else:
            lo, hi = bounds
        yield dict(scenario=name, method=method, sd_net=center[:, 0].std(ddof=1),
                   sd_excess=center[:, 1].std(ddof=1), **metrics(lo, hi, plan["mde_bp"]))


def engine():
    profile = [dict(pairs=60, daily_sq=60, weekly_sq=300)]*28
    settings = dict(draws=5000, sigma=120, critical=2.5, power=.8)
    for i, row in enumerate(simulate(profile, seed=2301, target=10, **settings)):
        check = simulate(profile, seed=2302, target=row["mde_bp"], **settings)[i]
        values = {k: row.pop(k) for k in ("coverage", "fwer", "power")}
        yield dict(**row, **rates(dict(**values, power_mde=check["power"]), 5000))


def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    plan = planners()
    seeds = np.random.SeedSequence(2300).spawn(len(SCENARIOS))
    rows = [r for i, seed in enumerate(seeds) for r in compare(i, seed, plan["cml"])]
    table(folder, "calibration_summary", pd.DataFrame(rows))
    table(folder, "engine_summary", pd.DataFrame(engine()))
    _write_json(folder/"design.json", dict(protocol="8ba8021581ddc59728ae69f999ab610512da9188",
                python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
                seed=2300, panels=N, days=DAYS, clocks_per_day=2, assets=4, draws=499,
                engine_seeds=[2301, 2302], engine_draws=5000, planners=plan))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)
