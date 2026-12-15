"""FPR-01. Evaluación cronológica y estadística sobre ventanas de 30 minutos."""
import argparse
from decimal import Decimal
from pathlib import Path
import platform

import numpy as np
import pandas as pd

from quant_backtest.binance_vision import staging_directory
from quant_backtest.reporting import _write_json
from research.flow_0160 import END, HORIZON, PROTOCOL, panel
from research.micro_data_0140 import digest
from research.report_0120 import table
from research.study_0150 import market

FOLDS = ["2023-12", "2024-01"]
MODELS = {"delta": ["delta"], "momentum": ["move"], "score": ["score"],
          "reduced": ["delta", "move"], "full": ["delta", "move", "score"]}


def payments(times, flows):
    """Importe por unidad base para un largo. Un pago como máximo por ventana."""
    paid = pd.DatetimeIndex(pd.to_datetime(flows.paid_at, format="ISO8601", utc=True))
    if not paid.is_monotonic_increasing or (paid.to_series().diff() <= HORIZON).any():
        raise ValueError("reloj de pagos")
    amounts = [-Decimal(r)*Decimal(p) for r, p in zip(flows.rate, flows.payment_mark, strict=True)]
    amounts.append(Decimal(0))
    i = paid.searchsorted(times, side="right")
    j = paid.searchsorted(times + HORIZON, side="right")
    return np.array(amounts, dtype=object)[np.where(j > i, i, len(paid))]


def targets(bars):
    group = bars.groupby(["symbol", "run"])
    exit_time = group.time.shift(-6)
    good = bars.score.notna() & (exit_time == bars.time + HORIZON) & (exit_time < END)
    x = bars.loc[good].copy()
    x["exit"] = group.close.shift(-6)[good]
    x["y"] = 10000*(x.exit/x.close - 1)
    x["day"] = x.time.dt.strftime("%Y-%m-%d")
    x["month"] = x.day.str[:7]
    return x.reset_index(drop=True)


def diagnostics(x):
    flows, regimes = market()
    x["trend"] = x.day.map(lambda d: regimes[d][0])
    x["btc_vol"] = x.day.map(lambda d: regimes[d][1])
    x["phase"] = (x.time.dt.minute % 30)//5
    x["side"] = np.sign(x.score).astype(int)
    for name in ("cvd", "vwap_gap", "oi_change"):
        x[name+"_sign"] = np.sign(x[name])
    x["volume_group"] = np.where(x.rvol >= 1, ">=1", "<1")
    x["pressure"] = pd.cut(x.delta, np.linspace(-1, 1, 11), labels=False, include_lowest=True)
    x["bin"] = pd.cut(x.score, np.linspace(-1, 1, 41), labels=False, include_lowest=True)
    cuts = []
    for symbol, g in x.groupby("symbol"):
        train = g[g.month == "2023-11"]
        for field, name, n in [("score", "quintile", 5), ("sigma", "volatility", 3)]:
            edges = train[field].quantile(np.arange(1, n)/n).to_numpy()
            cuts.append(dict(symbol=symbol, variable=field, edges=edges.tolist()))
            x.loc[g.index, name] = 1 + np.searchsorted(edges, g[field])
        cash = payments(g.time, flows[flows.symbol == symbol])
        entry = g.close.map(lambda p: Decimal(str(p)))
        end = g.exit.map(lambda p: Decimal(str(p)))
        x.loc[g.index, "funding"] = (10000*cash/entry).astype(float)
        x.loc[g.index, "fee"] = (5*(1 + end/entry)).astype(float)
    return cuts


def forecast(x):
    """Solo etiquetas ya vencidas antes de las 00:00 UTC de cada corte."""
    tests, fits = [], []
    for month in FOLDS:
        boundary = pd.Timestamp(month+"-01", tz="UTC")
        train = x[x.time + HORIZON < boundary]
        test = x[x.month == month].copy()
        test["p_zero"] = 0.
        test["p_mean"] = train.y.mean()
        for name, fields in MODELS.items():
            design = train[fields].assign(const=1.)
            coef, _, rank, _ = np.linalg.lstsq(design.to_numpy(), train.y, rcond=None)
            if rank != len(coef):
                raise ValueError("ajuste sin rango completo")
            test["p_"+name] = test[fields].assign(const=1.).to_numpy() @ coef
            fits.append(dict(month=month, model=name, n=len(train),
                             last_exit=str(train.time.max()+HORIZON), mean=train.y.mean(),
                             coefficients=dict(zip(design.columns, coef.tolist(), strict=True))))
        test["p_reversal"] = test.p_momentum
        test["gain"] = (test.y-test.p_reduced)**2 - (test.y-test.p_full)**2
        tests.append(test)
    return pd.concat(tests, ignore_index=True), fits


def economics(x, w):
    """Numeradores por ventana en pb. Agregación estadística por nominal absoluto."""
    gross, size = w*x.y, w.abs()
    funding, fee = w*x.funding, size*x.fee
    after = gross + funding - fee
    return pd.DataFrame(dict(size=size, gross=gross, funding_pnl=funding, fees=fee,
                             after=after, base=after-2*size, stress=after-7*size))


def benchmarks(x):
    weights = dict(zero=x.score*0, mean=np.sign(x.p_mean), delta=x.delta,
                   inverse_delta=-x.delta, momentum=np.sign(x.move),
                   reversal=-np.sign(x.move), score=x.score)
    rows = []
    for name, w in weights.items():
        totals = economics(x, w).sum()
        rows.append(dict(model=name, exposure=w.abs().mean(),
                         **(totals.drop("size")/(totals["size"] or 1)).to_dict()))
    return pd.DataFrame(rows)


def describe(g):
    f, y = g.score, g.y
    return dict(n=len(g), days=g.day.nunique(), score=f.mean(), y=y.mean(),
                correlation=f.corr(y) if f.nunique() > 1 else None,
                slope=f.cov(y)/f.var() if f.nunique() > 1 else None,
                gross=g.gross.sum()/g["size"].sum() if g["size"].sum() else None,
                base=g.base.sum()/g["size"].sum() if g["size"].sum() else None,
                stress=g.stress.sum()/g["size"].sum() if g["size"].sum() else None,
                delta=g.delta.mean(), move=g.move.mean(), response=g.response.mean(),
                sigma=g.sigma.mean(), rvol=g.rvol.mean())


def breakdown(x, fields):
    rows = [dict(axis="total", group="all", **describe(x))]
    for field in fields:
        for key, g in x.groupby(field):
            rows.append(dict(axis=field, group=key, **describe(g)))
    return pd.DataFrame(rows)


def inference(x):
    """Remuestrear sumas suficientes por fecha conserva el panel y el solapamiento."""
    f, y = x.score, x.y
    daily = x.assign(n=1, ff=f*f, yy=y*y, fy=f*y).groupby("day")[
        ["n", "score", "y", "ff", "yy", "fy", "gain", "size", "gross", "after", "base", "stress"]
    ].sum()
    days = len(daily)
    if days < 7 or not pd.DatetimeIndex(daily.index).equals(pd.date_range(daily.index[0], periods=days)):
        raise ValueError("fechas discontinuas")
    rng = np.random.default_rng(1600)
    start = rng.integers(days-6, size=(10000, (days+6)//7))
    indices = (start[:, :, None] + np.arange(7)).reshape(10000, -1)[:, :days]
    sums = daily.to_numpy()
    n, a, b, aa, bb, ab, gain, size, gross, after, base, stress = np.vstack(
        [sums.sum(axis=0), sums[indices].sum(axis=1)]).T
    cross = ab - a*b/n
    var = aa - a*a/n
    estimates = dict(correlation=cross/np.sqrt(var*(bb-b*b/n)), slope=cross/var,
                     gain=gain/n, gross=gross/size, after=after/size,
                     base=base/size, stress=stress/size)
    return {name: dict(value=float(v[0]), low=float(np.quantile(v[1:], .025)),
                       high=float(np.quantile(v[1:], .975))) for name, v in estimates.items()}


def decision(ci, x):
    if ci["after"]["high"] < 0:
        return "C"
    if (all(ci[k]["low"] > 0 for k in ("correlation", "gain", "base"))
            and (x.groupby("month").stress.sum() > 0).sum() == 2
            and (x.groupby("symbol").gross.sum() > 0).sum() >= 4):
        return "A"
    return "B"


def run(output):
    if output.exists():
        raise FileExistsError(output)
    bars, coverage = panel()
    x = targets(bars)
    cuts = diagnostics(x)
    x = x.join(economics(x, x.score))
    test, fits = forecast(x)
    ci = inference(test)
    axes = ["symbol", "month", "trend", "btc_vol", "volatility", "quintile", "side",
            "phase", "volume_group", "structure", "cvd_sign", "vwap_gap_sign", "oi_change_sign"]
    errors = []
    for month, group in [("all", test), *test.groupby("month")]:
        for c in group.filter(regex="^p_"):
            errors.append(dict(month=month, model=c[2:], mse=((group[c]-group.y)**2).mean(),
                               correlation=group[c].corr(group.y) if group[c].nunique() > 1 else None))
    with staging_directory(output) as folder:
        table(folder, "coverage", coverage)
        table(folder, "population_summary", breakdown(x, axes+["bin", "pressure"]))
        table(folder, "evaluation_summary", breakdown(test, axes))
        table(folder, "benchmark_summary", benchmarks(test))
        table(folder, "forecast_summary", pd.DataFrame(errors))
        table(folder, "diagnostic_summary", pd.DataFrame([
            dict(field=k, n=x[k].count(), corr_y=x[k].corr(x.y), corr_score=x[k].corr(x.score))
            for k in ("buy_share", "sell_share", "delta", "move", "response", "rvol",
                      "sigma", "cvd", "vwap_gap", "oi_change")]))
        table(folder, "observations", x)
        table(folder, "predictions", test[["time", "symbol", "y", "gain", *test.filter(regex="^p_")]])
        _write_json(folder/"decision.json", dict(
            protocol=PROTOCOL, version="0.16.0", decision=decision(ci, test), intervals=ci,
            cuts=cuts, fits=fits, bars=len(bars), signals=int(bars.score.count()),
            eligible=len(x), evaluation=len(test), funding_windows=int(test.funding.ne(0).sum()),
            python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
            hashes={p.name:digest(p) for p in folder.glob("*.csv")}))
    print(output, decision(ci, test), ci)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
