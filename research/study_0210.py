"""CML-01. Evaluación fuera del ajuste solo si el preflight la habilita."""
import argparse
from decimal import Decimal, localcontext
from math import ceil
from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtest.binance_vision import staging_directory
from quant_backtest.bootstrap import block_starts
from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_backtest.reporting import _write_json
from research.leadlag_0210 import CLOCK, CONTROLS, H, TARGETS, audit, design
from research.micro_data_0140 import digest
from research.report_0120 import table

MODELS = {"own": 1, "lag": 2, "vol": 4, "momentum": 5, "control": 6, "full": 7}
METRICS = ["gain", "gross", "base", "stress", "excess", "stress_excess"]


def forecast(x, y):
    train = x.index.year == 2023
    matrix = design(x)
    predictions = pd.DataFrame({"zero": 0.}, index=x.index[~train])
    fits = []
    for model, width in MODELS.items():
        X = matrix[:, :width+1]
        coef, _, rank, _ = np.linalg.lstsq(X[train], y.loc[x.index[train]], rcond=None)
        if rank != width+1:
            raise ValueError("ajuste singular")
        predictions[model] = X[~train] @ coef
        fits.append(dict(model=model, **dict(zip(["constant", *CONTROLS, "btc"][:width+1], coef))))
    return predictions, fits


def economics(bars, t, signs):
    def dec(v):
        return Decimal(str(v))

    rows = []
    with localcontext(ACCOUNTING_CONTEXT):
        # El pago exactamente en una apertura corresponde al intervalo anterior.
        payments = {r.paid_at.ceil("h")-H: -dec(r.rate)*dec(r.payment_mark)
                    for r in bars.loc[bars.paid_at.notna() & (bars.index.year == 2024)].itertuples()}
        for stamp, direction in zip(t, signs, strict=True):
            side = int(direction)
            entry = dec(bars.at[stamp, "open"])
            ratio = dec(bars.at[stamp+H, "open"])/entry
            gross = side*10000*(ratio-1)
            funding = side*10000*payments.get(stamp, 0)/entry
            fee = abs(side)*5*(1+ratio)
            slip, stress_slip = abs(side)*2, abs(side)*7
            after = gross-fee+funding
            rows.append((gross, fee, slip, stress_slip, funding, after-slip, after-stress_slip))
    return pd.DataFrame(rows, index=t,
                        columns="gross fee slip stress_slip funding base stress".split())


def evaluate(bars, x):
    y = 10000*(bars.open.loc[x.index+H].to_numpy()/bars.open.loc[x.index]-1)
    pred, fits = forecast(x, y)
    t = pred.index
    out = x.loc[t, ["btc", "move"]].assign(y=y.loc[t])
    errors = pred.sub(out.y, axis=0).pow(2)
    out = out.join(errors.add_prefix("mse_"))
    out["gain"] = errors.control-errors.full
    a = economics(bars, t, np.sign(out.btc))
    b = economics(bars, t, np.sign(pred.control))
    out = out.join(a).join(b.add_prefix("control_"))
    with localcontext(ACCOUNTING_CONTEXT):
        out["excess"] = a.base-b.base
        out["stress_excess"] = a.stress-b.stress
    out = out.astype(float)
    if not np.isfinite(out).all().all():
        raise ValueError("ventanas no conciliadas")
    return out, fits


def intervals(clocks):
    """Sumas diarias con el mismo remuestreo para todos los contrastes."""
    days = CLOCK[CLOCK.year == 2024][::24]
    daily = clocks.assign(n=1).groupby(clocks.index.normalize()).sum().reindex(days, fill_value=0)
    if daily.n.sum() != len(clocks) or not clocks.index.is_unique:
        raise ValueError("reloj de inferencia")
    starts = block_starts(len(days), 7, 10000, 2100)
    cumulative = np.vstack([np.zeros(daily.shape[1]), daily.cumsum().to_numpy()])
    sums = np.zeros((len(starts), daily.shape[1]))
    for j, i in enumerate(starts.T):
        sums += cumulative[i + min(7, len(days)-7*j)] - cumulative[i]
    if (sums[:, -1] == 0).any():
        raise ValueError("réplica vacía")
    lo, hi = np.quantile(sums[:, :-1]/sums[:, -1:], [.05, .95], axis=0)
    return {k: dict(value=float(clocks[k].mean()), low=float(a), high=float(b))
            for k, a, b in zip(clocks, lo, hi, strict=True)}


def classify(ci, positive, halves, trimmed):
    if ci["base"]["high"] < 0:
        return "C"
    if (all(ci[k]["low"] > 0 for k in ("gain", "base", "excess"))
            and min(ci[k]["value"] for k in ("base", "excess")) >= 10
            and positive >= 3 and len(halves) == 2 and min(halves) > 0 and trimmed > 0):
        return "A"
    return "B"


def describe(s, period, x):
    return dict(symbol=s, period=period, events=x.index.nunique(),
                simultaneous=x.btc.corr(x.move), lagged=x.btc.corr(x.y),
                **x.drop(columns=["btc", "move", "y"]).mean().to_dict())


def research(folder, panel, features, passed):
    if not passed:
        _write_json(folder/"decision.json", dict(decision="B", stage="preflight"))
        return
    frames, coefficients = {}, []
    for s in TARGETS:
        out, fits = evaluate(panel[s], features[s])
        if not out.index.equals(features[TARGETS[0]].index[features[TARGETS[0]].index.year == 2024]):
            raise ValueError("panel desalineado")
        frames[s] = out
        coefficients.extend(dict(symbol=s, **row) for row in fits)
    table(folder, "fit_summary", pd.DataFrame(coefficients))
    combined = pd.concat(frames.values())
    clocks = combined[METRICS].groupby(level=0).mean()
    ci = intervals(clocks)
    extremes = clocks.gross.abs().nlargest(ceil(.01*len(clocks)), keep="first").index
    trimmed = clocks.drop(extremes).base.mean()
    halves = clocks.groupby(clocks.index.month > 6).stress.mean().tolist()
    positive = sum(int(x.gross.mean() > 0) for x in frames.values())
    summary = []
    for s, x in {**frames, "panel": combined}.items():
        summary.append(describe(s, "2024", x))
        for half, group in x.groupby(x.index.month > 6):
            summary.append(describe(s, "S2" if half else "S1", group))
    table(folder, "evaluation_summary", pd.DataFrame(summary))
    # Traza local reproducible. Se publica solo su huella.
    trace = pd.concat(frames, names=["symbol", "time"]).reset_index()
    table(folder, "events", trace)
    _write_json(folder/"decision.json", dict(
        decision=classify(ci, positive, halves, trimmed), stage="evaluation",
        intervals=ci, draws=10000, seed=2100, block_days=7, positive_assets=positive,
        stress_by_half=halves, removed=len(extremes), trimmed_base=float(trimmed),
        extreme_gross_mean=float(clocks.loc[extremes].gross.mean()),
        event_rows=len(trace), events_sha256=digest(folder/"events.csv")))


def run(output):
    if output.exists():
        raise FileExistsError(output)
    with staging_directory(output) as folder:
        research(folder, *audit(folder))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
