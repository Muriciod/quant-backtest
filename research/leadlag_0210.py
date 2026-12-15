"""CML-01. Auditoría y preflight sin etiquetas, exclusivamente con datos locales."""
import argparse
from math import fsum, sqrt
from pathlib import Path
import platform
from statistics import NormalDist

import numpy as np
import pandas as pd

from quant_backtest.binance_vision import staging_directory
from quant_backtest.engine import RESEARCH_END
from quant_backtest.reporting import _write_json
from research import ofa_data_0150 as src
from research.flow_0160 import GAP, PRE, aggregate
from research.micro_data_0140 import digest, PRIORITY
from research.pilot_0140 import FUNDING
from research.preflight_0150 import minutes
from research.report_0120 import table

BTC, *TARGETS = PRIORITY
H = pd.Timedelta(hours=1)
CLOCK = pd.date_range(pd.Timestamp("2023-01-01", tz="UTC"), RESEARCH_END, freq=H, inclusive="left")
INVENTORY = PRE/"inventory.csv"
SOURCES = {
    Path("docs/protocolo-0.21.0.md"): "6479eaf5b4febea0782ca27734cf62d5a1a1ae1fd46fc301ffdb077ef9d5a094",
    FUNDING: "ea15199078c1c017bbf64fceb5e129d26ebcf2293968f861df677b61fa42befc",
    INVENTORY: "5617edcbc99fb28913362f971b8367c88eb92b6334887f9aac3496e2d4de390e",
}
FIELDS = "open high low close volume quote trades".split()
CONTROLS = ["move", "previous", "scale", "range", "momentum", "market"]


def validate(x, clock):
    if (not x.index.equals(clock) or str(clock.tz) != "UTC" or clock[-1] >= RESEARCH_END
            or not (clock.to_series().diff().iloc[1:] == H).all()):
        raise ValueError("grilla horaria inválida")
    if (not np.isfinite(x[FIELDS]).all().all() or (x[FIELDS] <= 0).any().any()
            or not x.open.between(x.low, x.high).all() or not x.close.between(x.low, x.high).all()):
        raise ValueError("vela sin negociación o inválida")
    slots = clock.hour % 8 == 0
    f = x.loc[slots]
    if (not x.paid_at.notna().eq(slots).all() or not x.rate.notna().eq(slots).all()
            or not f.rate.abs().lt(1).all() or not (f.paid_at >= f.index).all()
            or not (f.paid_at < f.index + pd.Timedelta(minutes=1)).all()
            or f.loc[f.index.year == 2024, "payment_mark"].isna().any()
            or not x.payment_mark.dropna().between(0, np.inf, inclusive="neither").all()):
        raise ValueError("funding inválido")


def load():
    for path, expected in SOURCES.items():
        if digest(path) != expected:
            raise ValueError(f"fuente modificada {path}")
    cols = ["symbol", "time", "paid_at", "payment_mark", "rate", *["perp_"+f for f in FIELDS]]
    data = pd.read_csv(FUNDING, usecols=cols).rename(columns=lambda c: c.removeprefix("perp_"))
    for c in ("time", "paid_at"):
        data[c] = pd.to_datetime(data[c], format="ISO8601", utc=True)
    panel = dict(list(data.set_index("time").groupby("symbol", sort=False)))
    if set(panel) != set(PRIORITY):
        raise ValueError("universo incompleto")
    for x in panel.values():
        validate(x, CLOCK)
    return panel


def quarters(panel):
    """Solo cobertura. Se reutilizan reparaciones y conciliación horaria de minutos."""
    for r in pd.read_csv(INVENTORY).itertuples():
        if r.kind == "trades":
            continue
        if r.kind == "rest":
            path = next(p for p, url in src.rest(r.symbol, r.date) if url == r.url)
        else:
            path = src.archive(r.symbol, r.date, r.kind)
        if digest(path) != r.sha256:
            raise ValueError(f"original alterado {path}")
    clocks = {}
    for s, x in panel.items():
        days = []
        for month in src.MONTHS:
            for day, bars in minutes(s, month):
                if (s, day) == GAP:
                    continue
                hourly = x.loc[day].rename(columns={"volume": "perp_volume"})
                five = aggregate(bars, hourly)
                if len(five) != 288 or not five.groupby(five.index//3).size().eq(3).all():
                    raise ValueError("grupo de 15 min incompleto")
                days.append(day)
        clocks[s] = days
    common = set.intersection(*(set(days) for days in clocks.values()))
    if common != set(src.DAYS) - {GAP[1]}:
        raise ValueError("cobertura común de minutos")
    return {s: len(days)*96 for s, days in clocks.items()}, len(common)*96


def calendar(clock):
    return (clock.year == (clock + H).year) & (clock + H < RESEARCH_END)


def liquid(x):
    daily = x.quote.resample("D").sum().shift()
    ok = (daily >= 5e6) & (daily.rolling(20).median() >= 10e6)
    return ok.reindex(x.index, method="ffill")


def features(x):
    # Índice t de apertura. Ni siquiera el open de t interviene en la señal.
    m = 10000*(x.close/x.open-1)
    return pd.DataFrame(dict(move=m, previous=m.shift(), scale=np.sqrt(m.shift().pow(2).rolling(24).mean()),
                             range=10000*(x.high-x.low)/x.open,
                             momentum=10000*(x.close/x.open.shift(23)-1))).shift()


def power(t, dependent):
    if not t.is_unique:
        raise ValueError("reloj repetido")
    n = len(t)
    if not n:
        return dict(effective=0, joint_lower=0, mde_bp=None)
    days = t.normalize().value_counts()
    weeks = t.strftime("%G-%V").value_counts()
    variance = .90*n + .09*int(days@days) + .01*int(weeks@weeks)
    effective = n*n/variance if dependent else n
    normal = NormalDist()
    z = normal.inv_cdf(.95)

    def marginal(effect):
        return [normal.cdf(effect*sqrt(effective)/sd-z) for sd in (120/sqrt(2), 120)]

    low, high = 0., 1000.
    for _ in range(50):
        mid = (low + high)/2
        if sum(marginal(mid)) >= 1.8:
            high = mid
        else:
            low = mid
    net, excess = marginal(10)
    return dict(effective=effective, net=net, excess=excess, joint_lower=max(0., net+excess-1),
                mde_bp=high)


def check_events(panel, selected):
    """Segundo recorrido por posiciones, sin rolling ni máscaras de selección."""
    from statistics import median

    clock = panel[BTC].index
    turnover = [x.quote.to_numpy().reshape(-1, 24).sum(axis=1) for x in panel.values()]
    btc = panel[BTC]
    m = [10000*(c/o-1) for o, c in zip(btc.open, btc.close, strict=True)]
    expected = []
    for day in range(20, len(clock)//24):
        if any(v[day-1] < 5e6 or median(v[day-20:day]) < 1e7 for v in turnover):
            continue
        for i in range(24*day, 24*(day+1)):
            if clock[i].strftime("%m%d%H") == "123123":
                continue
            sq = fsum(r*r for r in m[i-25:i-1])
            if sq and abs(m[i-1]) >= sqrt(sq/24):
                expected.append(clock[i])
    if expected != list(selected):
        raise ValueError("discrepancia en eventos")


def events(panel):
    f = {s: features(x) for s, x in panel.items()}
    b = f[BTC]
    t = b.index
    enough = pd.DataFrame({s: liquid(x) for s, x in panel.items()}).all(axis=1)
    valid = calendar(t)
    shock = (b.scale > 0) & (b.move.abs() >= b.scale)
    selected = t[valid & enough & shock]
    check_events(panel, selected)
    counts = pd.DataFrame(dict(boundary=~valid, liquidity_or_warmup=valid & ~enough,
                               quiet=valid & enough & ~shock, up=valid & enough & shock & (b.move > 0),
                               down=valid & enough & shock & (b.move < 0)), index=t)
    counts = counts.groupby([t.year.rename("year"), t.quarter.rename("quarter")]).sum().reset_index()
    moves = pd.DataFrame({s: f[s].move for s in TARGETS})
    return {s: f[s].assign(btc=b.move, market=moves.drop(columns=s).mean(axis=1)).loc[selected]
            for s in TARGETS}, counts


def design(x):
    return np.column_stack([np.ones(len(x)), x[[*CONTROLS, "btc"]]])


def preflight(f, counts):
    t = f[TARGETS[0]].index
    evaluation = t[t.year == 2024]
    estimates = {k: power(evaluation, dep) for k, dep in (("iid", False), ("cluster", True))}
    by_year = counts.groupby("year")[["up", "down"]].sum().reindex([2023, 2024], fill_value=0)
    quarters = counts.loc[counts.year == 2024, ["up", "down"]].sum(axis=1)
    scale = pd.DataFrame({s: x.scale for s, x in f.items()}).loc[evaluation].mean(axis=1)
    ranks = {s: int(np.linalg.matrix_rank(design(x.loc[t.year == 2023]))) if (t.year == 2023).any()
             else 0 for s, x in f.items()}
    median = float(scale.median()) if len(scale) else None
    checks = dict(frequency=bool((by_year >= 100).all().all() and (by_year.sum(axis=1) >= 500).all()
                                 and len(quarters) == 4 and quarters.min() >= 30),
                  rank=all(v == len(CONTROLS)+2 for v in ranks.values()),
                  scale=median is not None and median >= 22,
                  power=all(p["joint_lower"] >= .80 for p in estimates.values()))
    return {"pass": all(checks.values()), "checks": checks, "ranks": ranks,
            "median_scale_bp": median, "power": estimates, "evaluation_events": len(evaluation)}


def audit(folder):
    panel = load()
    available, common = quarters(panel)
    coverage, dependence = [], []
    for year in (2023, 2024):
        moves = {}
        for s, x in panel.items():
            a = x[x.index.year == year]
            groups = a.resample("4h")
            if not groups.size().eq(4).all():
                raise ValueError("bloque de cuatro horas incompleto")
            daily = a.quote.resample("D").sum()
            moves[s] = a.close/a.open-1
            coverage.append(dict(symbol=s, year=year, hours=len(a), four_hours=len(groups),
                                 daily_p10=daily.quantile(.1), daily_median=daily.median(),
                                 liquid_days=liquid(x).loc[a.index].sum()//24,
                                 payments=a.rate.count(), missing_marks=a.rate.count()-a.payment_mark.count(),
                                 mean_rate_bp=a.rate.mean()*10000))
        dependence.append(pd.DataFrame(moves).corr().rename_axis("symbol").reset_index().assign(year=year))
    f, counts = events(panel)
    report = preflight(f, counts)
    report.update(quarter_hours=available, common_quarter_hours=common,
                  sources={p.as_posix(): sha for p, sha in SOURCES.items()},
                  python=platform.python_version(), pandas=pd.__version__, numpy=np.__version__)
    _write_json(folder/"preflight.json", report)
    table(folder, "counts", counts)
    table(folder, "coverage", pd.DataFrame(coverage))
    table(folder, "correlation_summary", pd.concat(dependence))
    return panel, f, report["pass"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    if output.exists():
        raise FileExistsError(output)
    with staging_directory(output) as folder:
        audit(folder)
