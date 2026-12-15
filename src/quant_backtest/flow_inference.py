"""Inferencia del estudio de presión vendedora. Todos los retornos se expresan en pb."""

import numpy as np

YEARS = tuple(range(2018, 2025))
TARGET = 10
SCENARIOS = ("iid", "shared", "ar", "volatility", "persistent")


def intervals(annual):
    if annual.shape[-2:] != (7, 2) or not np.isfinite(annual).all():
        raise ValueError("se necesitan dos estimandos y siete años completos")
    mean = annual.mean(axis=-2)
    width = 3.143 * annual.std(axis=-2, ddof=1) / np.sqrt(7)
    return mean, mean-width, mean+width


def _panels(rng, size, scenario):
    # La media de dos gaussianas con la misma varianza y correlación rho
    # tiene varianza marginal multiplicada por (1+rho)/2.
    rho = 0 if scenario == "iid" else .6
    dates = len(YEARS)*210
    shock = rng.normal(0, 120/np.sqrt(2)*np.sqrt((1+rho)/2), (dates, size, 2))
    if scenario == "ar":
        shock[1:] *= np.sqrt(1-.45**2)
        for i in range(1, dates):
            shock[i] += .45*shock[i-1]
    if scenario == "volatility":
        shock[:dates//2] *= .5
        shock[dates//2:] *= 1.5
    if scenario == "persistent":
        switches = np.where(rng.random((dates, size)) < .01, -1, 1)
        switches[0] = rng.choice([-1, 1], size)
        shock[:, :, 0] += 20*np.cumprod(switches, axis=0)
    # Efectivo como primer control. Segundo contraste contra el período emparejado.
    shock[:, :, 1] = shock[:, :, 0] - shock[:, :, 1]
    return shock.reshape(7, 210, size, 2).mean(axis=1).transpose(1, 0, 2)


def calibrate(repetitions=5000, seed=5003):
    if repetitions < 1:
        raise ValueError("repeticiones inválidas")
    rows = []
    for i, scenario in enumerate(SCENARIOS):
        rng = np.random.default_rng([seed, i])
        panels = np.concatenate([_panels(rng, min(200, repetitions-j), scenario)
                                 for j in range(0, repetitions, 200)])
        _, low, high = intervals(panels)
        coverage = ((low <= 0) & (high >= 0)).all(axis=1).mean()
        fwer = (low > 0).any(axis=1).mean()
        power = (low+TARGET > 0).all(axis=1).mean()
        rows.append(dict(scenario=scenario, seed=seed, repetitions=repetitions, pairs=2940,
                         coverage=float(coverage), fwer=float(fwer), joint_false=float((low>0).all(axis=1).mean()),
                         power=float(power), passed=bool(fwer <= .06 and coverage >= .94 and power >= .80)))
    return rows


def decision(*, mean, lower, upper, assets_positive, stress, sample_ok, calibrated):
    if not (sample_ok and calibrated):
        return "insufficient"
    if (upper < TARGET).any():
        return "negative"
    if (mean >= TARGET).all() and (lower > 0).all() and assets_positive and stress > 0:
        return "favorable"
    return "insufficient"
