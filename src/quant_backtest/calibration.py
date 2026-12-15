"""Experimento Monte Carlo externo para el contraste de la media de 0.4.0."""

import numpy as np

from .bootstrap import block_starts, holm, resample, tail_p

NAMES = ("iid_null", "iid_positive", "ar_null", "ar_positive", "vol_step", "regime")
MEANS = np.array([0., .001, 0., .001, 0., 0.])


def _ar(noise):
    series = noise.copy()
    for i in range(1, len(series)):
        series[i] = .6 * series[i-1] + .8 * noise[i]
    return series


def processes(rng, n):
    iid, noise, vol, residual = rng.normal(0, .01, (4, n))
    ar = _ar(noise)
    vol[:n//2] *= .5
    vol[n//2:] *= 1.5
    direction = rng.choice([-1, 1]) * np.cumprod(np.where(rng.random(n) < .03, -1, 1))
    regime = residual + .005 * direction
    return np.column_stack([iid, iid, ar, ar, vol, regime]) + MEANS


def family(centered, actual):
    return tail_p(centered.max(axis=1), actual.max())


def calibrate(reps=500, draws=999, seed=4101, n=182):
    if reps < 1 or draws < 1 or n <= 20:
        raise ValueError("diseño Monte Carlo inválido")
    single, multiple = [], []
    sharpe_target = MEANS * np.sqrt(365) / .01
    for length in (10, 5, 20):
        cover = np.zeros(len(NAMES))
        sharpe_cover = np.zeros(len(NAMES))
        reject = np.zeros(len(NAMES))
        joint = np.zeros((2, 4))
        for trial in range(reps):
            rng = np.random.default_rng([seed, trial])
            sample = processes(rng, n)
            p = np.empty((2, 5))
            for window in range(5):
                # El factor común y el ruido específico tienen la misma varianza.
                z = rng.normal(size=(n, 5))
                x = .01 * (z[:, :1] + z[:, 1:]) / np.sqrt(2)
                matrix = np.column_stack([x, _ar(x), sample]) if window == 0 else np.column_stack([x, _ar(x)])
                starts = block_starts(n, length, draws, [seed, trial, length, window, 1])
                sims, center = resample(matrix, np.zeros_like(matrix), starts, length)
                null = sims["excess"] - center
                actual = matrix.mean(axis=0)
                for j, cols in enumerate((slice(0, 4), slice(4, 8))):
                    p[j, window] = family(null[:, cols], actual[cols])
                if window == 0:
                    low, high = np.percentile(sims["mean"][:, 8:], [2.5, 97.5], axis=0)
                    cover += (low <= MEANS) & (MEANS <= high)
                    lower, upper = np.percentile(sims["sharpe"][:, 8:], [2.5, 97.5], axis=0)
                    sharpe_cover += (lower <= sharpe_target) & (sharpe_target <= upper)
                    reject += [tail_p(null[:, i], actual[i]) <= .05 for i in range(8, matrix.shape[1])]
            for j, values in enumerate(p):
                joint[j] += [np.mean(values <= .05), np.any(values <= .05),
                             np.any(holm(values) <= .05), np.any(5 * values <= .05)]
        design = dict(block=length, repetitions=reps, draws=draws, seed=seed, days=n)
        for i, name in enumerate(NAMES):
            single.append(dict(**design, process=name, target=MEANS[i], coverage=cover[i]/reps,
                               sharpe_target=sharpe_target[i], sharpe_coverage=sharpe_cover[i]/reps,
                               rejection=reject[i]/reps, measure="power" if MEANS[i] else "false_positive"))
        for name, values in zip(("iid_null", "ar_null"), joint/reps):
            multiple.append(dict(**design, process=name, window_error=values[0], unadjusted_fwer=values[1],
                                 holm_fwer=values[2], max_bonferroni_fwer=values[3]))
    return single, multiple
