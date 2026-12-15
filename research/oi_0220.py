"""OI-01. Factibilidad sobre observables y calendario. Sin etiquetas posteriores."""
import argparse
from math import sqrt
from pathlib import Path
import platform
from statistics import NormalDist

import numpy as np
import pandas as pd

from quant_backtest.binance_vision import staging_directory
from quant_backtest.bootstrap import block_starts
from quant_backtest.engine import RESEARCH_END
from quant_backtest.reporting import _write_json
from research import oi_data_0220 as data
from research.leadlag_0210 import H, liquid
from research.micro_data_0140 import digest
from research.report_0120 import table

PROTOCOL = "80b834b2e9828724a57923657b4e9e71903a44155d61ee2ecd287e94e18e51a8"
BANDS = {"price": 1.5, "vol": 1.5, "liquidity": 2.}
DAYS = pd.date_range("2024-01-01", periods=366, tz="UTC")


def calendar(t, delay):
    return t+(delay+8)*H < RESEARCH_END


def features(x, changes, btc):
    t = x.index
    price = 10000*(x.close/x.open-1).shift()
    price_cut = price.shift().rolling(720).quantile(.10)
    oi_cut = changes.shift().rolling(720, min_periods=648).quantile(.05)
    vol = np.sqrt(price.pow(2).rolling(24).mean())
    liquidity = x.quote.resample("D").sum().shift().rolling(20).median().reindex(t, method="ffill")
    trend = x.close.shift(2) >= x.open.shift(25)
    # Solo siete días UTC completos, sin la vela del día clasificado.
    daily = btc.resample("D")
    regime = daily.close.last().shift() >= daily.open.first().shift(7)
    eligible = (liquid(x) & price_cut.notna() & oi_cut.notna() & changes.notna()
                & (vol > 0) & calendar(t, 1))
    drop = eligible & (price < 0) & (price <= price_cut)
    contraction = eligible & (changes < 0) & (changes <= oi_cut)
    return pd.DataFrame(dict(price=price, change=changes, price_cut=price_cut, oi_cut=oi_cut,
                             vol=vol, liquidity=liquidity, trend=trend,
                             regime=regime.reindex(t, method="ffill"), eligible=eligible,
                             drop=drop, contraction=contraction, joint=drop & contraction))


def match(x):
    """Recorrido cronológico por activo. El control ya debió completar sus 8 h."""
    controls = x[x["drop"] & ~x.joint]
    blocked = set()
    last = None
    result = []
    for r in x[x.joint].itertuples():
        t = r.Index
        row = dict(time=t, status="overlap", control=pd.NaT, price=r.price, change=r.change,
                   vol=r.vol, liquidity=r.liquidity, trend=r.trend, regime=r.regime,
                   control_vol=np.nan, control_price=np.nan, control_liquidity=np.nan,
                   control_change=np.nan)
        result.append(row)
        if last is not None and t-last <= 8*H:
            continue
        last = t
        blocked.update(t+i*H for i in range(-8, 9))
        row["status"] = "unmatched"
        pool = controls.loc[t-90*24*H:t-10*H]
        pool = pool[(pool.index.hour//6 == t.hour//6) & (pool.trend == r.trend)
                    & (pool.regime == r.regime)]
        best = np.inf
        for c in reversed(list(pool.itertuples())):
            if c.Index in blocked:
                continue
            ratios = {}
            for k in BANDS:
                a, b = abs(getattr(c, k)), abs(getattr(r, k))
                ratios[k] = max(a, b)/min(a, b)
            if any(ratios[k] > b for k, b in BANDS.items()):
                continue
            distance = sum(abs(np.log(ratios[k]))/np.log(b) for k, b in BANDS.items())
            if distance < best:
                best = distance
                row.update(status="paired", control=c.Index, control_vol=c.vol, control_price=c.price,
                           control_liquidity=c.liquidity, control_change=c.change)
        if row["status"] == "paired":
            blocked.update(row["control"]+i*H for i in range(-8, 9))
    return pd.DataFrame(result, columns=["time", "status", "control", "price", "change", "vol",
                        "liquidity", "trend", "regime", "control_vol", "control_price",
                        "control_liquidity", "control_change"])


def anchors(t):
    anchor = None
    for stamp in t:
        if anchor is None or stamp >= anchor+8*H:
            anchor = stamp
        yield anchor


def effective(t, weights):
    t = pd.DatetimeIndex(t)
    w = pd.Series(np.asarray(weights))
    days = w.groupby(t.normalize()).sum()
    weeks = w.groupby(t.strftime("%G-%V")).sum()
    n = w.sum()
    return float(n*n/(.90*n+.09*(days@days)+.01*(weeks@weeks)))


def power(pairs, dependent):
    if pairs.empty:
        return dict(joint_lower=0., mde_bp=None)
    group = pairs.groupby("anchor")
    n = group.ngroups
    weights = 1/group.vol.transform("size")
    net_sd = sqrt(8*(weights*pairs.vol**2).sum()/n)
    excess_sd = sqrt(net_sd**2+8*(weights*pairs.control_vol**2).sum()/n)
    net_n = effective(group.size().index, np.ones(n)) if dependent else n
    excess_n = min(net_n, effective(pairs.control, weights)) if dependent else n
    dist = NormalDist()
    z = dist.inv_cdf(.95)

    def marginal(effect):
        return (dist.cdf(effect*sqrt(net_n)/net_sd-z),
                dist.cdf(effect*sqrt(excess_n)/excess_sd-z))

    low, high = 0., 4*excess_sd
    for _ in range(60):
        mid = (low+high)/2
        if sum(marginal(mid)) < 1.8:
            low = mid
        else:
            high = mid
    net, excess = marginal(20)
    return dict(effective_net=net_n, effective_excess=excess_n, net_sd=net_sd,
                excess_sd=excess_sd, net=net, excess=excess,
                joint_lower=max(0., net+excess-1), mde_bp=high)


def decision(quality, frequency, powered):
    if not quality:
        return "D"
    return "evaluate" if frequency and powered else "B"


def verify_pairs(x, records):
    """Recuento independiente mediante intervalos ocupados y distancias vectorizadas."""
    if list(x.index[x.joint]) != list(records.time):
        raise ValueError("eventos sin registrar")
    reserved = []
    candidates = x[x["drop"] & ~x.joint]
    for r in records.itertuples():
        t = r.time
        if any(abs(t-u) <= 8*H for u in reserved):
            if r.status != "overlap":
                raise ValueError("superposición")
            continue
        reserved.append(t)
        times = candidates.index
        mask = ((times >= t-pd.Timedelta(days=90)) & (times+9*H < t)
                & (times.hour//6 == t.hour//6) & (candidates.trend == r.trend)
                & (candidates.regime == r.regime))
        pool = candidates.loc[mask, list(BANDS)]
        ratios = pool / [r.price, r.vol, r.liquidity]
        ratios = ratios.where(ratios >= 1, 1/ratios)
        bounds = pd.Series(BANDS)
        scores = (np.log(ratios).abs()/np.log(bounds)).sum(axis=1)
        valid = ((ratios >= 1/bounds) & (ratios <= bounds)).all(axis=1)
        choices = [(scores.at[u], -u.value, u) for u in pool.index[valid]
                   if all(abs(u-v) > 8*H for v in reserved)]
        if choices:
            chosen = min(choices)[2]
            if r.status != "paired" or chosen != r.control:
                raise ValueError("control no conciliado")
            reserved.append(chosen)
        elif r.status != "unmatched":
            raise ValueError("par no conciliado")


def frequency_intervals(daily):
    if not daily.index.equals(DAYS):
        raise ValueError("reloj diario incompleto")
    starts = block_starts(len(DAYS), 7, 10000, 2200)
    sums = np.zeros((len(starts), daily.shape[1]))
    cumulative = np.vstack([np.zeros(daily.shape[1]), daily.cumsum().to_numpy()])
    for j, i in enumerate(starts.T):
        sums += cumulative[i+min(7, len(DAYS)-7*j)]-cumulative[i]
    total = daily.sum()
    n = sums[:, daily.columns.get_loc("eligible")]
    if not total.eligible or not n.min():
        return {}
    return {name: dict(value=float(total[name]/total.eligible), low=float(np.quantile(v/n, .05)),
                       high=float(np.quantile(v/n, .95)))
            for name, v in zip(daily.columns, sums.T, strict=True) if name != "eligible"}


def coverage(s, series, x, obs):
    for year in (2023, 2024):
        dates = series.index.year == year
        a, b, f = series.loc[dates], x.loc[dates], obs.loc[dates]
        yield dict(symbol=s, year=year, hours=len(a), missing_grid=a.incomplete.sum(),
                   bad_scale=(a.error_bp > 100).sum(), volume_errors=a.volume_error.sum(),
                   valid=a.change.count(), share=a.change.notna().mean(),
                   median_error_bp=a.error_bp.median(), p99_error_bp=a.error_bp.quantile(.99),
                   median_quantity=a.quantity.median(), payments=b.rate.count(),
                   missing_marks=b.rate.count()-b.payment_mark.count(), eligible=f.eligible.sum(),
                   drops=f["drop"].sum(), contractions=f.contraction.sum(), joint=f.joint.sum(),
                   median_price_cut=f.loc[f.eligible, "price_cut"].median(),
                   median_oi_cut=f.loc[f.eligible, "oi_cut"].median())


def exclusions(series, symbol):
    x = series.assign(symbol=symbol, previous_error_bp=series.error_bp.shift())
    return x.loc[x.change.isna()].drop(columns=["change", "quantity"]).rename_axis("time").reset_index()


def analyze(panel, entries, folder):
    inventory, audit, events, counts, excluded = [], [], [], [], []
    for s, x in panel.items():
        series, items = data.history(s, x, entries)
        excluded.append(exclusions(series, s))
        inventory.extend(items)
        obs = features(x, series.change, panel["BTCUSDT"])
        audit.extend(coverage(s, series, x, obs))
        y = obs.loc["2024"]
        # Otra ruta para ambos cuantiles, sin usar las columnas de cortes de la selección.
        prior = lambda a: np.lib.stride_tricks.sliding_window_view(a, 720)[-len(y)-1:-1]
        p, q = prior(obs.price), prior(obs.change)
        drops = (y.price < 0) & (y.price <= np.quantile(p, .1, axis=1))
        enough = np.isfinite(q).sum(axis=1) >= 648
        cut = np.full(len(y), np.nan)
        cut[enough] = np.nanquantile(q[enough], .05, axis=1)
        contraction = (y.change < 0) & (y.change <= cut)
        available = (enough & y.change.notna() & liquid(x).loc["2024"] & (y.vol > 0)
                     & (y.index+9*H < RESEARCH_END))
        if (not (available == y.eligible).all() or not ((available & drops) == y["drop"]).all()
                or not ((available & contraction) == y.contraction).all()):
            raise ValueError("recuento de colas no conciliado")
        pairs = match(y)
        verify_pairs(y, pairs)
        events.append(pairs.assign(symbol=s))
        daily = y[["eligible", "drop", "contraction", "joint"]].copy()
        for status in ("overlap", "unmatched", "paired"):
            daily[status] = daily.index.isin(pairs.time[pairs.status == status])
        counts.append(daily.resample("D").sum().assign(symbol=s))
    table(folder, "inventory", pd.DataFrame(inventory))
    table(folder, "exclusions_summary", pd.concat(excluded))
    quality = pd.DataFrame(audit)
    table(folder, "coverage", quality)
    a = quality[quality.year == 2024]
    valid = bool(((a.share >= .90) & (a.median_error_bp <= 10)).all())
    return valid, pd.concat(events, ignore_index=True), pd.concat(counts)


def summary(events, counts, valid, folder):
    ledger = events.sort_values(["time", "symbol"]).reset_index(drop=True)
    ledger["time"] = pd.to_datetime(ledger.time, utc=True)
    matched = ledger.status == "paired"
    times = pd.DatetimeIndex(ledger.loc[matched, "time"])
    ledger["entry"] = ledger.time+H
    ledger["assumed_available"] = ledger.time+H/2
    ledger["delayed_entry"] = ledger.time+2*H
    ledger["delayed_available"] = ledger.time+1.5*H
    ledger["delayed_ok"] = calendar(pd.DatetimeIndex(ledger.time), 2)
    ledger["anchor"] = pd.Series(list(anchors(times)), index=ledger.index[matched],
                                 dtype="datetime64[ns, UTC]")
    pairs = ledger[matched]
    table(folder, "events_summary", ledger)
    balance = pairs.groupby("symbol")[["price", "control_price", "vol", "control_vol",
                                       "liquidity", "control_liquidity", "change", "control_change"]]
    table(folder, "balance_summary", balance.mean().reset_index())
    monthly = counts.groupby(["symbol", counts.index.month.rename("month")]).sum().reset_index()
    table(folder, "counts", monthly)
    daily = counts.drop(columns="symbol").groupby(level=0).sum()
    groups = pairs.groupby("anchor").size()
    daily["groups"] = groups.groupby(groups.index.normalize()).size().reindex(DAYS, fill_value=0)
    table(folder, "daily_summary", daily.rename_axis("day").reset_index())
    retained = (ledger.status != "overlap").sum()
    fraction = len(pairs)/int(retained) if retained else 0.
    months = groups.index.month.nunique()
    freq = bool(len(groups) >= 100 and months >= 9 and fraction >= .30)
    estimates = {k: power(pairs, dep) for k, dep in (("independent", False), ("dependent", True))}
    powered = all(v["joint_lower"] >= .80 for v in estimates.values())
    by_day = daily.groups.sort_values(ascending=False)
    return dict(decision=decision(valid, freq, powered), quality=valid, frequency=freq,
                powered=powered, power=estimates, match_rate=fraction, retained=int(retained),
                clocks=times.nunique(), simultaneous=int((times.value_counts() > 1).sum()),
                multiactive_groups=int((groups > 1).sum()), max_assets=int(groups.max()) if len(groups) else 0,
                months=months, top_five_days_groups=int(by_day.head(5).sum()),
                active_days=int((by_day > 0).sum()), delayed_pairs=int(pairs.delayed_ok.sum()),
                delayed_events=int(ledger.delayed_ok.sum()), counts=daily.sum().to_dict(),
                frequency_intervals=frequency_intervals(daily), seed=2200, draws=10000, block_days=7)


def run(output):
    if output.exists():
        raise FileExistsError(output)
    if digest(Path("docs/protocolo-0.22.0.md")) != PROTOCOL:
        raise ValueError("registro previo alterado")
    with staging_directory(output) as folder:
        valid, ledger, counts = analyze(data.market(), data.catalog(), folder)
        report = summary(ledger, counts, valid, folder)
        report.update(protocol=PROTOCOL, catalog=data.MANIFEST, panel=data.PANEL,
                      inventory=digest(folder/"inventory.csv"), python=platform.python_version(),
                      numpy=np.__version__, pandas=pd.__version__)
        _write_json(folder/"preflight.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
