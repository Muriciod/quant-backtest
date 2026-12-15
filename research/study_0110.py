"""FRC-02. Desde la raíz: python -m research.study_0110 RUTA_NUEVA."""
import argparse
from collections import deque
from decimal import Decimal, localcontext
from hashlib import sha256
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd

from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ExecutionCosts
from quant_backtest.reporting import _write_json

from . import um, um_0110
from .um import H

PROTOCOL = Path("docs/protocolo-0.11.0.md")
PROTOCOL_HASH = "b2f5b2a77c19657f66f7fccc3c1f9678e580560b9a594585a924c16198f910dd"
HORIZONS = (4, 8, 24)
PRIMARY = "magnitude_bps"
VARIABLES = (PRIMARY, "magnitude_z", "magnitude_percentile", "basis_bps", "trend_bps",
             "volatility_bps", "relative_volume", "open_interest_pct")
COSTS = ExecutionCosts(5, 5, 2)
COMPONENTS = ("gross_bps", "funding_bps", "commission_bps", "slippage_bps", "net_bps")


def historical_magnitude(previous, current):
    past = np.array([float(x) for x in previous])
    deviation = past.std()
    z = (float(current) - past.mean()) / deviation if np.ptp(past) else None
    rank = sum(2 * (x < current) + (x == current) for x in previous)
    return z, Decimal(rank) / (2 * len(previous))


def economics(weight, entry, exit_, funding_rate, funding_mark):
    """Desglose en pb sobre un USDT de referencia, con signos de PnL."""
    with localcontext(ACCOUNTING_CONTEXT):
        quantity = weight / entry
        direction = Decimal((weight > 0) - (weight < 0))
        slip = COSTS.slippage_bps / BPS
        entry_fill = entry * (1 + direction * slip)
        exit_fill = exit_ * (1 - direction * slip)
        gross = BPS * quantity * (exit_ - entry)
        funding = -BPS * quantity * funding_rate * funding_mark
        fee = -abs(quantity) * (entry_fill * COSTS.entry_fee_bps + exit_fill * COSTS.exit_fee_bps)
        slippage = BPS * quantity * ((exit_fill - entry_fill) - (exit_ - entry))
        return gross, funding, fee, slippage, gross + funding + fee + slippage


def observe(symbol, data, funding, seed, oi):
    bars = data["klines"]
    history = deque(map(abs, seed), maxlen=90)
    for slot, (paid_at, rate, mark) in funding.items():
        entry = slot + H
        if not um.START <= slot <= paid_at < slot + H / 2 < entry < um.END:
            raise ValueError(f"funding fuera del reloj permitido: {symbol} {slot}")
        magnitude = abs(rate)
        row = dict(symbol=symbol, slot=slot, paid_at=paid_at, entry=entry, entry_open=bars[entry].open,
                   signed_rate_bps=rate * BPS, magnitude_bps=magnitude * BPS, payment_mark=mark,
                   basis_bps=(data["markPriceKlines"][slot].close / data["indexPriceKlines"][slot].close - 1) * BPS,
                   open_interest_pct=oi.get(slot), magnitude_z=None, magnitude_percentile=None)
        if len(history) == history.maxlen:
            row["magnitude_z"], row["magnitude_percentile"] = historical_magnitude(history, magnitude)
        history.append(magnitude)
        if slot - 24 * H in bars:
            previous = [bars[slot - i * H] for i in range(24, 0, -1)]
            changes = np.diff(np.log([float(b.close) for b in [*previous, bars[slot]]]))
            row.update(trend_bps=10_000 * changes.sum(), volatility_bps=10_000 * changes.std(),
                       relative_volume=24 * bars[slot].volume / sum(b.volume for b in previous))
        row.update({f"return_{h}h": None for h in HORIZONS})
        for h in HORIZONS:
            exit_ = entry + h * H
            if exit_ < um.END:
                row[f"return_{h}h"] = BPS * (bars[exit_].open / bars[entry].open - 1)
        row.update(next_paid_at=None, next_rate=None, next_mark=None, exit_8h_open=None)
        if row["return_8h"] is not None:
            next_at, next_rate, next_mark = funding[slot + 8 * H]
            if not entry < next_at < entry + 8 * H:
                raise ValueError(f"cruce fuera de la ventana: {symbol} {slot}")
            row.update(next_paid_at=next_at, next_rate=next_rate, next_mark=next_mark,
                       exit_8h_open=bars[entry + 8 * H].open)
        yield row


def month_draws(n):
    indices = np.random.default_rng(1100).integers(0, n, (10_000, n))
    weights = np.zeros_like(indices)
    np.add.at(weights, (np.arange(len(indices))[:, None], indices), 1)
    return weights


DRAWS = {n: month_draws(n) for n in (12, 24)}


def monthly_moments(frame, values, months):
    return np.stack([np.bincount(frame.month - months[0], weights=x, minlength=len(months)) for x in values], axis=1)


def association(frame, x, y, months):
    valid = frame.dropna(subset=[x, y])
    count = len(valid)
    if not count:
        return dict(n=0, months=0)
    parts = []
    for _, asset in valid.groupby("symbol"):
        a, b = asset[x].to_numpy(), asset[y].to_numpy()
        a, b = a - a.mean(), b - b.mean()
        parts.append(monthly_moments(asset, (np.ones(len(a)), a, b, a * a, b * b, a * b), months))
    moments = np.stack(parts)
    weights = np.vstack([np.ones(len(months)), DRAWS[len(months)]])
    n, sx, sy, qx, qy, xy = np.moveaxis(weights @ moments, -1, 0)
    cx = np.divide(sx, n, out=np.zeros_like(n), where=n > 0)
    cy = np.divide(sy, n, out=np.zeros_like(n), where=n > 0)
    xx, yy, cross = (qx - sx * cx).sum(axis=0), (qy - sy * cy).sum(axis=0), (xy - sx * cy).sum(axis=0)
    slope = np.divide(cross, xx, out=np.full_like(xx, np.nan), where=xx > 0)
    scale = np.sqrt(np.maximum(xx, 0) * np.maximum(yy, 0))
    correlation = np.divide(cross, scale, out=np.full_like(scale, np.nan), where=scale > 0)
    result = dict(n=count, months=valid.month.nunique(), mean_return_bps=valid[y].mean(),
                  slope=slope[0], pearson=correlation[0])
    if result["months"] >= 6 and np.isfinite(slope[1:]).any():
        result["slope_low"], result["slope_high"] = interval(slope[1:])
    return result


def interval(draws):
    finite = draws[np.isfinite(draws)]
    return np.quantile(finite, [.025, .975]) if len(finite) else (np.nan, np.nan)


def prediction_errors(panel, x, y, horizon):
    errors = pd.DataFrame(index=panel.index, columns=["prediction_sq", "reference_sq"], dtype=float)
    for _, asset in panel.dropna(subset=[x, y]).groupby("symbol"):
        end = asset.entry + horizon * H
        for month, test in asset[asset.month >= 3].groupby("month"):
            boundary = um.START.replace(year=2023 + month // 12, month=1 + month % 12)
            past = asset[end < boundary]
            predictor = past[x].to_numpy()
            if len(past) < 30 or not np.ptp(predictor):
                continue
            mean_x, mean_y = predictor.mean(), past[y].mean()
            centered = predictor - mean_x
            slope = (centered @ (past[y].to_numpy() - mean_y)) / (centered @ centered)
            errors.loc[test.index, "prediction_sq"] = (test[y] - mean_y - slope * (test[x] - mean_x)) ** 2
            errors.loc[test.index, "reference_sq"] = (test[y] - mean_y) ** 2
    return errors


def scopes(panel):
    yield "all", "all", panel, np.arange(24)
    for symbol, asset in panel.groupby("symbol"):
        yield symbol, "all", asset, np.arange(24)
    for year, start in ((2023, 0), (2024, 12)):
        year_panel = panel[panel.slot.dt.year == year]
        months = np.arange(start, start + 12)
        yield "all", str(year), year_panel, months
        for symbol, asset in year_panel.groupby("symbol"):
            yield symbol, str(year), asset, months


def analysis(panel):
    for h in HORIZONS:
        y = f"return_{h}h"
        for x in VARIABLES:
            errors = prediction_errors(panel, x, y, h)
            for symbol, period, sample, months in scopes(panel):
                score = errors.loc[sample.index].dropna()
                baseline = score.reference_sq.sum()
                yield dict(symbol=symbol, period=period, hours=h, variable=x,
                           **association(sample, x, y, months), oos_n=len(score),
                           oos_rmse=np.sqrt(score.prediction_sq.mean()),
                           reference_rmse=np.sqrt(score.reference_sq.mean()),
                           oos_r2=1 - score.prediction_sq.sum() / baseline if baseline else None)


def coverage(panel):
    rows = []
    for (symbol, month), group in panel.groupby(["symbol", "month"]):
        eligible = group.return_8h.notna()
        rows.append(dict(symbol=symbol, month=group.slot.iloc[0].strftime("%Y-%m"), slots=len(group),
                         current_mark=int(group.payment_mark.notna().sum()), price_8h=int(eligible.sum()),
                         next_mark=int(group.next_mark.notna().sum()),
                         economics=int((group.next_mark.notna() & group.magnitude_percentile.notna()).sum()),
                         open_interest=int(group.open_interest_pct.notna().sum())))
    return rows


def selection(panel):
    for symbol, asset in panel.groupby("symbol"):
        marked = asset.payment_mark.notna()
        eligible = asset.next_mark.notna() & asset.magnitude_percentile.notna()
        for group, frame in (("all", asset), ("mark_present", asset[marked]), ("mark_missing", asset[~marked]),
                             ("economics", asset[eligible])):
            if len(frame):
                yield dict(symbol=symbol, group=group, slots=len(frame), start=frame.slot.min(), end=frame.slot.max(),
                           mean_signed_bps=frame.signed_rate_bps.mean(), mean_magnitude_bps=frame[PRIMARY].mean(),
                           mean_abs_return_bps=frame.return_8h.abs().mean(),
                           **association(frame, PRIMARY, "return_8h", np.arange(24)))


def economic_comparison(panel):
    verified = panel.dropna(subset=["next_mark", "magnitude_percentile"])
    for orientation in (1, -1):
        amounts = []
        for row in verified.itertuples():
            weight = orientation * (2 * row.magnitude_percentile - 1)
            amounts.append((float(abs(weight)), *map(float, economics(weight, row.entry_open, row.exit_8h_open,
                                                                      row.next_rate, row.next_mark))))
        book = pd.DataFrame(amounts, columns=["exposure", *COMPONENTS], index=verified.index)
        for symbol, period, frame, months in scopes(panel):
            sample = verified.loc[verified.index.intersection(frame.index)]
            values = book.loc[sample.index]
            sums = values.sum()
            exposure = sums.exposure
            row = dict(symbol=symbol, period=period, orientation=orientation, n=len(sample),
                       months=sample.month.nunique(), exposure=exposure)
            if exposure > 0:
                row.update((key, sums[key] / exposure) for key in COMPONENTS)
                if row["months"] >= 6:
                    net, weights = (DRAWS[len(months)] @ monthly_moments(sample, (values.net_bps, values.exposure), months)).T
                    draws = np.divide(net, weights, out=np.full_like(net, np.nan), where=weights > 0)
                    row["net_low"], row["net_high"] = interval(draws)
            yield row


def decision(results, net):
    primary = results[(results.variable == PRIMARY) & (results.hours == 8)]
    overall = primary[(primary.symbol == "all") & (primary.period == "all")].iloc[0]
    orientation = 1 if overall.slope > 0 else -1
    annual = primary[(primary.symbol != "all") & (primary.period != "all")]
    chosen = net[(net.orientation == orientation) & (net.period == "all")]
    checks = dict(slope_ci=bool(overall.slope_low > 0 or overall.slope_high < 0),
                  same_sign_assets_years=len(annual) == 4 and bool((orientation * annual.slope > 0).all()),
                  oos_r2=bool(overall.oos_r2 > 0),
                  net_ci=bool((chosen.loc[chosen.symbol == "all", "net_low"] > 0).all()) and "all" in set(chosen.symbol),
                  net_positive_assets=bool((chosen.loc[chosen.symbol != "all", "net_bps"] > 0).all())
                  and set(chosen.symbol) == {"all", *um.SYMBOLS})
    return dict(hypothesis="FRC-02", favorable=all(checks.values()), checks=checks, tested_orientation=orientation)


def run(output):
    protocol = PROTOCOL.read_bytes()
    if sha256(protocol).hexdigest() != PROTOCOL_HASH:
        raise ValueError("cambió el protocolo previo")
    baseline = um.inventory()
    seeds, oi, extras = um_0110.extras()
    records, audits = [], {}
    for symbol in um.SYMBOLS:
        data, funding, audits[symbol] = um.load(symbol)
        records.extend(observe(symbol, data, funding, seeds.get(symbol, ()), oi[symbol]))
    panel = pd.DataFrame(records)
    panel["month"] = (panel.slot.dt.year - 2023) * 12 + panel.slot.dt.month - 1
    numeric = panel.astype({x: float for x in (*VARIABLES, "signed_rate_bps", *(f"return_{h}h" for h in HORIZONS))})
    for h, expected in ((4, 2193), (8, 2192), (24, 2190)):
        if not (numeric.groupby("symbol")[f"return_{h}h"].count() == expected).all():
            raise ValueError(f"cobertura inesperada a {h} h")
    results = pd.DataFrame(analysis(numeric))
    net = pd.DataFrame(economic_comparison(panel))
    quintiles = numeric.assign(quintile=lambda df: np.minimum(5, np.floor(5 * df.magnitude_percentile) + 1))
    bins = quintiles.groupby(["symbol", "quintile"]).return_8h.agg(n="count", mean_return_bps="mean").reset_index()
    audit = decision(results, net) | dict(market=audits, warmup_slots={s: len(v) for s, v in seeds.items()},
                                          oi_slots={s: len(v) for s, v in oi.items()})
    files = dict(panel=panel, predictive=results, economics=net, coverage=pd.DataFrame(coverage(panel)),
                 selection=pd.DataFrame(selection(numeric)), percentiles=bins)
    output.mkdir(parents=True, exist_ok=False)
    (output / "protocol.md").write_bytes(protocol)
    for name, frame in files.items():
        frame.to_csv(output / f"{name}.csv", index=False, lineterminator="\n", float_format="%.12g")
    inputs = [Path(__file__), Path(um_0110.__file__), Path(um.__file__)]
    _write_json(output / "registration.json", dict(protocol_sha256=PROTOCOL_HASH, python=python_version(),
                numpy=np.__version__, pandas=pd.__version__, data=baseline | extras,
                code={p.name: sha256(p.read_bytes()).hexdigest() for p in inputs}))
    _write_json(output / "audit.json", audit)
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(run(parser.parse_args().output))
