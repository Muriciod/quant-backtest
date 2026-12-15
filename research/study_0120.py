"""CSM-01. Selección al cierre, evaluación posterior y diagnósticos por fecha UTC."""
import argparse
from collections import defaultdict, deque
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, localcontext
from itertools import groupby
from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

from quant_backtest.binance_vision import Archive, next_month, staging_directory
from quant_backtest.data import parse_candle
from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_backtest.regimes import classify
from quant_backtest.reporting import _write_json
from research import economics_0120 as econ, recover_0120 as recovery, report_0120 as report
from research.um import EPOCH, MS
from research.um_0120 import DAY, START, END, asset

MINIMUM = 20
LOOKBACK = 7
LIQUIDITY = 20
MIN_MEDIAN = 10_000_000
MIN_LAST = 5_000_000
SETTLEMENTS = Path("research/settlements_0120.csv")


def read_settlements():
    times, sources = {}, {}
    with SETTLEMENTS.open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            s, url = r["symbol"], r["source"]
            dt = datetime.fromisoformat(r["settlement_utc"])
            if (not asset(s) or s in times or dt.utcoffset() != timedelta(0)
                    or not START <= (dt-EPOCH)//MS < END or not url.startswith("https://www.binance.com/")):
                raise ValueError(f"cese inválido {s}")
            times[s], sources[s] = (dt-EPOCH)//MS, url
    return times, sources


@dataclass(frozen=True, slots=True)
class Pick:
    symbol: str
    strength: Decimal
    quote: Decimal
    median: Decimal
    rank: int
    midrank: Decimal
    group: int | None


@dataclass(frozen=True, slots=True)
class Outcome:
    pick: Pick
    entry: Decimal | None
    exit: Decimal | None
    result: Decimal | None
    status: str


def rank(eligible):
    ordered = sorted(eligible, key=lambda row: (row[1], row[0]))
    n = len(ordered)
    k = n // 5
    result = []
    for _, tied in groupby(ordered, key=lambda x: x[1]):
        tied = list(tied)
        mid = len(result) + Decimal(1+len(tied))/2
        for row in tied:
            i = len(result)
            group = None
            if n >= MINIMUM:
                group = 1 if i < k else 5 if i >= n-k else 2 + (i-k)*3//(n-2*k)
            result.append(Pick(*row, i+1, mid, group))
    return result


def select(markets, settlements):
    """La última vela de cada prefijo puede originar una selección sin precio futuro."""
    candidates = defaultdict(list)
    audit = []
    with localcontext(ACCOUNTING_CONTEXT):
        for s, bars in sorted(markets.items()):
            if not asset(s):
                continue
            history = deque(maxlen=LIQUIDITY)
            previous = None
            for t, bar in sorted(bars.items()):
                if (not START <= t < END or t % DAY or bar.timestamp != EPOCH+t*MS
                        or not bar.volume or not bar.number_of_trades or not bar.quote_asset_volume):
                    raise ValueError(f"vela no negociada o sin alinear {s} {t}")
                if previous != t-DAY:
                    history.clear()
                history.append(bar)
                previous = t
                d = t+DAY
                if d+DAY >= END:
                    continue
                adv = None
                score = None
                if t <= settlements.get(s, -1) <= d:
                    history.clear()
                    status = "settled"
                elif len(history) < LIQUIDITY:
                    status = "warmup"
                else:
                    adv = median(c.quote_asset_volume for c in history)
                    score = bar.close/history[-1-LOOKBACK].close - 1
                    if adv < MIN_MEDIAN:
                        status = "low_median"
                    elif bar.quote_asset_volume < MIN_LAST:
                        status = "low_last"
                    else:
                        status = "eligible"
                        candidates[d].append((s, score, bar.quote_asset_volume, adv))
                audit.append((d, s, len(history), bar.quote_asset_volume, adv, score, status))
    return {d: rank(candidates[d]) for d in sorted(candidates)}, audit


def outcomes(d, picks, markets, settlements):
    if not START <= d or d % DAY or d+DAY >= END:
        raise ValueError("la observación requeriría precios fuera del período")
    result = []
    with localcontext(ACCOUNTING_CONTEXT):
        for pick in picks:
            bars = markets[pick.symbol]
            current = bars.get(d)
            if current is None:
                result.append(Outcome(pick, None, None, None, "unfilled"))
                continue
            following = bars.get(d+DAY)
            terminal = following is None or d < settlements.get(pick.symbol, -1) <= d+DAY
            price = current.close if terminal else following.open
            result.append(Outcome(pick, current.open, price, price/current.open-1,
                                  "terminal" if terminal else "24h"))
    return result


def cross_section(rows):
    if len(rows) < MINIMUM or any(x.pick.group is None for x in rows):
        raise ValueError("universo insuficiente")
    observed = [x for x in rows if x.result is not None]
    ic = np.nan
    if len(observed) > 1:
        x = pd.Series([r.pick.strength for r in observed]).rank()
        y = pd.Series([r.result for r in observed]).rank()
        if x.min() != x.max() and y.min() != y.max():
            ic = x.corr(y)
    # Una entrada ausente conserva el peso original en efectivo.
    returns = np.array([float(x.result or 0)*10000 for x in rows])
    groups = np.array([x.pick.group for x in rows])
    means = {f"q{i}": returns[groups == i].mean() for i in range(1, 6)}
    return dict(eligible=len(rows), priced=len(observed), unfilled=len(rows)-len(observed),
                forced=sum(x.status == "terminal" for x in rows), ic=ic, **means,
                spread=means["q5"]-means["q1"], equal=returns.mean())


def intervals(frame):
    """Bloques de meses, medias ponderadas por días, sin unir ventanas ni crear retornos."""
    missing = (None, None)
    if frame.empty:
        return dict.fromkeys(frame.columns, missing)
    months = frame.index.year*12 + frame.index.month
    calendar = range(months.min(), months.max()+1)
    by_month = frame.groupby(months)
    sums = by_month.sum().reindex(calendar, fill_value=0).to_numpy(dtype=float)
    counts = by_month.count().reindex(calendar, fill_value=0).to_numpy()
    draws = np.random.default_rng(1200).integers(len(calendar), size=(10000, len(calendar)))
    ci = {}
    for j, name in enumerate(frame.columns):
        if np.count_nonzero(counts[:, j]) < 6:
            ci[name] = missing
            continue
        n = counts[:, j][draws].sum(axis=1)
        totals = sums[:, j][draws].sum(axis=1)
        ci[name] = tuple(map(float, np.quantile(totals[n > 0]/n[n > 0], [.025, .975])))
    return ci


def pairs(returns):
    joint = returns.notna().to_numpy(dtype=float)
    counts = joint.T @ joint
    rho = returns.corr(min_periods=60).to_numpy()
    i, j = np.where(np.triu(np.isfinite(rho), 1))
    return pd.DataFrame(dict(left=returns.columns[i], right=returns.columns[j],
                             days=counts[i, j].astype(int), correlation=rho[i, j]))


def regimes(btc):
    labels = {}
    for _, block in groupby(enumerate(sorted(btc)), key=lambda v: v[1]-DAY*v[0]):
        days = [t for _, t in block]
        states = classify([btc[t].close for t in days])
        labels.update(zip(days, states, strict=True))
    return labels


def btc_dependence(strategy, btc):
    valid = strategy.notna() & btc.notna()
    y, x = strategy[valid], btc[valid]
    if len(y) < 2 or x.min() == x.max():
        return None, None
    rho = float(y.corr(x)) if y.min() != y.max() else None
    return rho, float(y.cov(x)/x.var())


def diagnose(markets, settlements, ranked, last=END-2*DAY):
    if not START <= last <= END-2*DAY or last % DAY:
        raise ValueError("corte no admitido")
    btc = markets["BTCUSDT"]
    states = regimes(btc)
    observed, daily, calendar = {}, [], []
    for d in range(START, last+1, DAY):
        candidates = ranked.get(d, [])
        active = len(candidates) >= MINIMUM
        row = dict(date=EPOCH+d*MS, eligible=len(candidates), active=active)
        calendar.append(row.copy())
        if active:
            observed[d] = outcomes(d, candidates, markets, settlements)
            row.update(cross_section(observed[d]))
        if observed:
            if d not in btc or d+DAY not in btc:
                raise ValueError("faltan aperturas de BTC para el diagnóstico")
            trend, vol, _ = states[d]
            row.update(trend=trend, volatility=vol,
                       btc=float(btc[d+DAY].open/btc[d].open-1)*10000)
            daily.append(row)
    if not observed:
        raise ValueError("sin fechas con 20 elegibles")
    return (pd.DataFrame(daily).set_index("date"), observed, pd.DataFrame(calendar))


def spot_archives():
    start = date(2019, 9, 1)
    while start < date(2025, 1, 1):
        yield Archive("BTCUSDT", "1d", start, "monthly")
        start = next_month(start)


def spot_prices():
    spot, originals = {}, {}
    for ar in spot_archives():
        data, digest, checksum = ar.cached(Path("market-data"))
        originals[ar.url] = dict(sha256=digest, checksum_sha256=checksum)
        for t, values in ar.rows(data, ar.start, ar.end):
            ms = (t-EPOCH)//MS
            if ms in spot or ms >= END:
                raise ValueError("fecha spot inesperada")
            spot[ms] = parse_candle(t, values).open
    if sorted(spot) != list(range(START, END, DAY)):
        raise ValueError("hueco en BTC al contado")
    return spot, originals


def decision(annual, ci, reliable):
    sample = annual[annual.days >= 90]
    checks = {"robust_to_missing": bool(reliable)}
    joint = (sample.ic>0) & (sample.spread>0) & (sample.net>0)
    checks["joint_majority"] = bool(joint.sum()*2 > len(sample))
    for name in ("ic", "spread", "net"):
        low, _ = ci[name]
        checks[name+"_lower_positive"] = low is not None and bool(low > 0)
        checks[name+"_majority"] = bool((sample[name] > 0).sum()*2 > len(sample))
    return dict(hypothesis="CSM-01", checks=checks, favorable=all(checks.values()))


def periods(daily, main):
    if not daily.index.equals(main.index):
        raise ValueError("calendarios distintos")
    clean = daily.active & (daily.forced == 0) & (daily.unfilled == 0)
    full = clean & (main.estimates == 0) & (main.missing == 0)
    groups = [("all", "all", daily.active.notna())]
    groups.extend(("year", str(y), daily.index.year == y) for y in daily.index.year.unique())
    for column in ("trend", "volatility"):
        groups.extend((column, value, daily[column] == value) for value in sorted(daily[column].unique()))
    groups.extend([("coverage","clean",clean), ("coverage","observed_marks",full)])
    results = []
    for axis, label, keep in groups:
        block = daily.loc[keep]
        active = block[block.active]
        net = main.loc[keep, "net"]
        intervals_ = intervals(block[["ic", "spread"]].assign(net=net))
        rho, beta = btc_dependence(active.spread, active.btc)
        r_net, b_net = btc_dependence(net, block.btc)
        stats = dict(axis=axis, period=label, calendar=len(block), days=len(active),
                     eligible=active.eligible.mean(), forced=int(active.forced.sum()),
                     unfilled=int(active.unfilled.sum()), ic=active.ic.mean(),
                     spread=active.spread.mean(), net=net.mean(), ic_days=active.ic.count(),
                     positive_ic=(active.ic.dropna()>0).mean(), positive_spread=(active.spread>0).mean(),
                     median_spread=active.spread.median(), positive_net=(net>0).mean(),
                     corr_btc_spread=rho, beta_btc_spread=beta, corr_btc_net=r_net, beta_btc_net=b_net)
        for field, (lo, hi) in intervals_.items():
            stats[field+"_low"], stats[field+"_high"] = lo, hi
        for i in range(1,6):
            stats[f"q{i}"] = active[f"q{i}"].mean()
        results.append(stats)
    return pd.DataFrame(results)


def passive_returns(spot):
    factors = 1+spot/10000
    factors.iloc[0] /= float((1+econ.SLIP)*(1+econ.FEE))
    factors.iloc[-1] *= float((1-econ.SLIP)*(1-econ.FEE))
    return (factors-1)*10000


def benchmarks(daily, returns):
    results = []
    for method, frame in returns.groupby("strategy", sort=True):
        values = frame.drop(columns="strategy").astype(float)
        if not values.index.equals(daily.index):
            raise ValueError(f"calendario desalineado {method}")
        # BTC mantiene unidades. Para una tasa diaria dividir por el valor previo de la tenencia.
        gross_bp = daily.btc_spot if method == "btc_spot" else values.gross
        net_bp = passive_returns(daily.btc_spot) if method == "btc_spot" else values.net
        lo, hi = intervals(net_bp.to_frame("net"))["net"]
        rho, beta = btc_dependence(net_bp, daily.btc)
        costs = values.fees + values.slippage
        results.append(dict(strategy=method, days=len(values), gross_usdt=values.gross.mean(),
               fees=values.fees.mean(), slippage=values.slippage.mean(), funding_mark=values.funding.mean(),
               funding_proxy=values.proxy.mean(), net_usdt=values.net.mean(), gross_bp=gross_bp.mean(),
               unit_price_bp=gross_bp.mean()*(2 if method in econ.METHODS else 1),
               net_bp=net_bp.mean(), net_low=lo, net_high=hi,
               sum_net_usdt=values.net.sum(), turnover=values.turnover.mean()/float(econ.CAPITAL),
               rho_btc=rho, beta_btc=beta, payments=values.payments.sum(min_count=1),
               estimates=values.estimates.sum(min_count=1), missing=values.missing.sum(min_count=1),
               forced=values.forced.sum(min_count=1), alerts=values.alerts.sum(min_count=1),
               max_participation_bp=values.participation_bp.max(), max_nominal=values.exposure.max(),
               max_high_bound=values.high_bound.max(),
               min_price_buffer=(float(econ.CAPITAL)+values.adverse_gross-values.high_bound-costs).min()))
    return pd.DataFrame(results)


def run(output):
    if output.exists():
        raise FileExistsError(output)
    times, notices = read_settlements()
    markets, funding, inventory, repairs, anomalies = recovery.load()
    spot, originals = spot_prices()
    ranked, screening = select(markets, times)
    daily, obs, calendar = diagnose(markets, times, ranked)
    matched = pd.DataFrame.from_dict(
        {d:{r.pick.symbol:float(r.result) for r in rows if r.result is not None}
         for d,rows in obs.items()}, orient="index").sort_index(axis=1)
    correlations = pairs(matched)
    print(len(obs), "fechas con ranking", int(daily.eligible[daily.active].sum()), "observaciones",
          "IC", daily.ic.mean(), "diferencial", daily.spread.mean())

    dates = list(range(min(obs), END-DAY, DAY))
    with staging_directory(output) as path:
        report.registration(path, originals)
        coverage = report.publish_data(path, markets, funding, inventory, repairs, anomalies, times,
                                       notices, ranked, screening, obs)
        report.table(path, "calendar", calendar)
        report.table(path, "pairs", correlations)
        report.table(path, "priority", report.individual(markets, screening, obs))
        labels = {d: report.day(d) for d in dates}
        with report.compressed(path/"contributions.csv.gz", econ.LEDGER) as emit:
            results = econ.compare(dates, obs, markets, funding, times, spot,
                                   lambda row: emit((labels[row[0]], *row[1:])))
        report.table(path, "attribution", report.attribution(path/"contributions.csv.gz"))
        comparison = pd.DataFrame(results)
        comparison["day"] = pd.to_datetime(comparison.day, unit="ms", utc=True)
        comparison = comparison.set_index("day").sort_index(kind="stable")
        report.table(path, "economics", comparison.reset_index())
        main = comparison[comparison.strategy=="momentum"].drop(columns="strategy").astype(float)
        daily["btc_spot"] = [float(spot[d+DAY]/spot[d]-1)*10000 for d in dates]
        groups = periods(daily, main)
        compare = benchmarks(daily, comparison)
        report.table(path, "daily", daily.join(main.rename(columns={"forced":"forced_held"})).reset_index())
        report.table(path, "periods", groups)
        report.table(path, "benchmarks", compare)
        primary = groups.iloc[0]
        checks = ("ic", "spread", "net")
        bounds = {k:(primary[k+"_low"], primary[k+"_high"]) for k in checks}
        complete = groups[groups.axis=="coverage"]
        reliable = bool((complete[list(checks)]>0).all().all() and not main.missing.sum())
        audit = decision(groups[groups.axis=="year"], bounds, reliable)
        audit.update(coverage=coverage, active=len(obs), calendar_days=len(dates),
                     first=labels[dates[0]], last=labels[dates[-1]],
                     ranked=int(daily.loc[daily.active,"eligible"].sum()),
                     common_pairs=len(correlations), median_correlation=float(correlations.correlation.median()),
                     action="specify" if audit["favorable"] else "archive")
        _write_json(path/"audit.json", audit)
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(run(parser.parse_args().output))
