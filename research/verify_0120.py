"""Conciliación independiente por matrices y comparación byte a byte de CSM-01."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
import pandas as pd

ONE = pd.Timedelta(days=1)
LIMIT = pd.Timestamp("2025-01-01", tz="UTC")


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def originals(manifest):
    files = json.loads(manifest.read_bytes())
    for name,details in files.items():
        raw = manifest.parent/name
        if raw.stat().st_size != details["bytes"] or digest(raw) != details["sha256"]:
            raise ValueError(f"original modificado {raw}")
    return len(files)


def correlations(prices, published):
    # Los productos con la máscara restringen también las medias a los días comunes.
    ok = prices.notna().to_numpy(float)
    x = prices.fillna(0).to_numpy(float)
    counts = ok.T @ ok
    sums = x.T @ ok
    squares = (x*x).T @ ok
    numerator = (x.T @ x)*counts - sums*sums.T
    variance = squares*counts - sums**2
    i,j = np.where(np.triu((counts>=60) & (variance>0) & (variance.T>0),1))
    expected = numerator[i,j]/np.sqrt(variance[i,j]*variance[j,i])
    if list(zip(published.left,published.right)) != list(zip(prices.columns[i],prices.columns[j])):
        raise ValueError("pares distintos")
    check("días comunes",counts[i,j],published.days)
    check("correlación por par",expected,published.correlation)


def replica(first, second):
    if first.resolve() == second.resolve():
        raise ValueError("se requieren dos corridas")
    def hashes(path):
        return {p.relative_to(path):digest(p) for p in path.rglob("*") if p.is_file()}
    a, b = hashes(first), hashes(second)
    if not a or a != b:
        raise ValueError(f"réplica diferente: {[k for k in a.keys() | b.keys() if a.get(k)!=b.get(k)]}")
    return len(a)


def eligible(volumes, settlements):
    prior = volumes.shift(1).copy()
    for s, expiry in settlements.items():
        d = (expiry-ONE.resolution).normalize()+ONE
        if s in prior and d in prior.index:
            prior.loc[d,s] = np.nan
    return (prior >= 5e6) & (prior.rolling(20).median() >= 1e7)


def cross_section(strength, prices):
    scores = strength.round(13)
    order = scores.rank(axis=1,method="first")
    n = scores.count(axis=1)
    k = n//5
    low, high = order.le(k,axis=0), order.gt(n-k,axis=0)
    groups = order.sub(k+1,axis=0).mul(3).floordiv(n-2*k,axis=0)+2
    groups = groups.mask(high,5).mask(low,1)
    ranks = scores.rank(axis=1)
    centered = ranks.sub(ranks.mean(axis=1),axis=0)
    methods = {"momentum":(high.astype(float)-low.astype(float)).div(k,axis=0)*2500,
               "equal":scores.notna().div(n,axis=0)*5000,
               "centered":centered.div(centered.abs().sum(axis=1),axis=0)*5000}
    # Se congelan los pesos y grupos antes de observar qué aperturas existen.
    invested = {name:w.where(prices.notna(),0.) for name,w in methods.items()}
    realized = prices.fillna(0.)
    means = {q:realized.where(groups.eq(q)).mean(axis=1) for q in range(1,6)}
    measurable = scores.where(prices.notna()).rank(axis=1)
    ic = measurable.corrwith(prices.round(10).rank(axis=1),axis=1)
    return groups, ic, means, invested


def short_gaps(ticks):
    """Un hueco corto aislado requiere revisión. No supone una tasa ni una frecuencia fijas."""
    elapsed = ticks.groupby("symbol").slot.diff()
    step = elapsed/2
    deltas = elapsed.groupby(ticks.symbol)
    middle = ticks.slot-step
    suspect = (step.isin(pd.to_timedelta([1,2,4],unit="h")) & (middle.dt.hour%8!=0)
               & step.eq(deltas.shift(1)) & step.eq(deltas.shift(-1)))
    return set(zip(ticks.symbol[suspect],middle[suspect]))


def in_window(flows, slots, forced, notices):
    # Sin reapertura ni cese fechado se aproxima la salida al cierre previo a medianoche.
    cutoff = flows.symbol.map(notices)
    keep = ~((cutoff>flows.date) & (slots>cutoff)) if notices else pd.Series(True,index=flows.index)
    for i,j in np.argwhere(forced.to_numpy()):
        day, symbol = forced.index[i], forced.columns[j]
        if not day < notices.get(symbol,day) <= day+ONE:
            keep &= ~((flows.symbol==symbol) & (slots==day+ONE))
    return keep


def money(targets, opens, exits, forced):
    qty = (targets/opens).fillna(0)
    held = qty.mask(forced, 0).shift(1, fill_value=0)
    trade = (qty-held)*opens
    last = forced.copy()
    last.iloc[-1] = True
    finish = (-qty*exits).where(last, 0)
    volume = trade.abs().sum(axis=1)+finish.abs().sum(axis=1)
    fees = (volume + .0002*(trade.sum(axis=1)+finish.sum(axis=1)))*.0005
    return pd.DataFrame(dict(gross=(qty*(exits-opens)).sum(axis=1), turnover=volume,
                             slippage=.0002*volume, fees=fees))


def check(name, a, b):
    if not np.allclose(a, b, rtol=1e-10, atol=1e-8, equal_nan=True):
        diff = ~np.isclose(a, b, rtol=1e-10, atol=1e-8, equal_nan=True)
        raise ValueError(f"{name}: {diff.sum()} diferencias, primera en {np.argwhere(diff)[0]}")


def bounds(values):
    # Verificación independiente por frecuencia de cada mes en cada réplica.
    sums = values.resample("MS").sum()
    counts = values.resample("MS").count()
    m = len(sums)
    limits = pd.DataFrame(np.nan, index=values.columns, columns=["low","high"])
    if m < 6:
        return limits
    sample = np.random.default_rng(1200).integers(m, size=(10000,m))
    freq = np.bincount((sample+np.arange(len(sample))[:,None]*m).ravel(),
                       minlength=10000*m).reshape(-1,m)
    for name in values:
        if (counts[name]>0).sum() >= 6:
            n = freq @ counts[name].to_numpy()
            total = freq @ sums[name].to_numpy()
            limits.loc[name] = np.percentile(total[n>0]/n[n>0], [2.5,97.5])
    return limits


def criteria(annual, limits, reliable):
    checks = {"robust_to_missing": bool(reliable)}
    years = annual[annual.days>=90]
    checks["joint_majority"] = bool(years[["ic","spread","net"]].gt(0).all(axis=1).mean()>.5)
    for field in ("ic","spread","net"):
        checks[field+"_majority"] = bool((years[field]>0).mean() > .5)
        checks[field+"_lower_positive"] = bool(limits.loc[field,"low"] > 0)
    return checks


def inference(daily, periods, audit):
    fields = ["ic","spread","net"]
    clean = daily.active & daily.forced.eq(0) & daily.unfilled.eq(0)
    marked = clean & daily.estimates.eq(0) & daily.missing.eq(0)
    subsets = {"all":daily, "clean":daily[clean], "observed_marks":daily[marked]}
    for axis in (daily.index.year, "trend", "volatility"):
        subsets.update({str(key):g for key,g in daily.groupby(axis)})
    if set(periods.period) != set(subsets) or len(periods) != len(subsets):
        raise ValueError("estratos incompletos")
    for key,frame in subsets.items():
        row = periods.loc[periods.period==key].iloc[0]
        check(key+" fechas", [row.days,row.calendar], [frame.active.sum(),len(frame)])
        check(key+" medias", row[fields].to_numpy(float), frame[fields].mean())
        limits = bounds(frame[fields])
        for field in fields:
            check(key+" "+field, [row[field+"_low"],row[field+"_high"]], limits.loc[field])
    reliable = all(daily.loc[mask,fields].mean().gt(0).all() for mask in (clean,marked))
    checks = criteria(periods[periods.axis=="year"], bounds(daily[fields]),
                      reliable and daily.missing.sum()==0)
    favorable = all(checks.values())
    if (audit["checks"] != checks or audit["favorable"] != favorable
            or audit["action"] != ("specify" if favorable else "archive")):
        raise ValueError("decisión inconsistente")


def ledger(path, economics):
    pieces, assets = [], []
    keys = ["gross","slippage","fees","funding","proxy","net"]
    for chunk in pd.read_csv(path/"contributions.csv.gz", chunksize=60000):
        check("precio", chunk.gross, chunk.quantity*(chunk.exit-chunk.entry))
        check("cambio", chunk.change, (chunk.quantity-chunk.previous_qty)*chunk.entry)
        check("neto por símbolo",chunk.net,chunk.gross+chunk.funding+chunk.proxy-chunk.fees-chunk.slippage)
        chunk["turnover"] = chunk.change.abs()+chunk.close_change.abs()
        check("costo por símbolo",chunk.fees,(chunk.turnover+.0002*(chunk.change+chunk.close_change))*.0005)
        chunk.day = pd.to_datetime(chunk.day, utc=True)
        pieces.append(chunk.groupby(["day","strategy"])[keys+["turnover"]].sum())
        detail = chunk[chunk.strategy=="momentum"].copy()
        detail["long_days"] = detail.quantity>0
        detail["short_days"] = detail.quantity<0
        detail["forced"] = detail.status=="terminal"
        fields = keys+["turnover","long_days","short_days","forced","charges","estimated"]
        assets.append(detail.groupby("symbol")[fields].sum())
    asset_totals = pd.concat(assets).groupby(level=0).sum()
    attribution = pd.read_csv(path/"attribution.csv").set_index("symbol")
    if not attribution.index.equals(asset_totals.index):
        raise ValueError("atribución por símbolo incompleta")
    check("aportes por símbolo",asset_totals,attribution[asset_totals.columns])
    summed = pd.concat(pieces).groupby(level=[0,1]).sum()
    want = economics[economics.strategy.isin(["equal","momentum","centered"])].set_index(["day","strategy"])
    if len(summed.index.difference(want.index)):
        raise ValueError("aportes fuera del período")
    check("totales del registro", summed.reindex(want.index,fill_value=0), want[summed.columns])


def verify(path):
    audit = json.loads((path/"audit.json").read_bytes())
    version = json.loads((path/"registration.json").read_bytes())
    for name, expected in (version["data"] | version["code"] | {"protocol.md":version["protocol_sha256"]}).items():
        if digest(path/name if name == "protocol.md" else Path(name)) != expected:
            raise ValueError(f"cambió {name}")
    raw_count = sum(originals(Path(manifest)) for manifest in version["data"])
    for url,info in version["spot"].items():
        filename = url.split("/")[-1]
        raw = Path("market-data/raw/binance-spot/monthly/BTCUSDT/1d")/filename[-11:-4]/filename
        if digest(raw)!=info["sha256"] or digest(raw.with_suffix(".zip.CHECKSUM"))!=info["checksum_sha256"]:
            raise ValueError(f"histórico spot modificado {filename}")

    def read(file, column="date"):
        frame = pd.read_csv(path/file)
        frame[column] = pd.to_datetime(frame[column], utc=True)
        if not (frame[column]<LIMIT).all():
            raise ValueError("reserva invadida")
        return frame

    notices = read("settlements.csv","settlement_utc").set_index("symbol").settlement_utc.to_dict()
    bars = read("ohlcv.csv.gz")
    if (bars.volume <= 0).any() or (bars.quote_usdt <= 0).any() or (bars.trades <= 0).any():
        raise ValueError("vela sin transacciones")
    if not set(bars.symbol) == set(pd.read_csv(path/"contracts.csv").symbol):
        raise ValueError("catálogo inconsistente")
    full = pd.date_range("2019-09-01", "2024-12-31", tz="UTC")
    close = bars.pivot(index="date",columns="symbol",values="close").reindex(full).sort_index(axis=1)
    columns = close.columns

    def wide(table, field, index):
        return table.pivot(index="date",columns="symbol",values=field).reindex(index=index,columns=columns)

    volume = wide(bars,"quote_usdt",full)
    choices = eligible(volume, notices).iloc[:-1]
    momentum = (close.shift(1)/close.shift(8)-1).iloc[:-1].where(choices)
    raw_rank = momentum.round(13).rank(axis=1,method="first")
    published = read("ranking.csv.gz")
    check("fuerza", wide(published,"strength",choices.index),momentum)
    check("selección y orden", wide(published,"rank",choices.index),raw_rank)
    n = choices.sum(axis=1)
    check("elegibles por día",read("calendar.csv").set_index("date").eligible.reindex(choices.index), n)
    daily = read("daily.csv").set_index("date")
    active = n>=20
    dates = n.index[active]
    if (not daily.index.equals(pd.date_range(dates[0],full[-2]))
            or not dates.equals(daily.index[daily.active])):
        raise ValueError("fechas mal alineadas")
    check("conteo de días clasificados",daily.eligible,n.loc[daily.index])
    last_btc = close.BTCUSDT.shift(1)
    move = last_btc.pct_change(20,fill_method=None).loc[daily.index]
    volatility = last_btc.pct_change(fill_method=None).rolling(20).std().loc[daily.index]*np.sqrt(365)
    if (not np.array_equal(np.select([move>.1,move<-.1],["bull","bear"],default="sideways"),daily.trend)
            or not np.array_equal(np.where(volatility>=.70,"high","low"),daily.volatility)):
        raise ValueError("régimen de BTC inconsistente")

    opens = wide(bars, "open", full)
    end = opens.shift(-1)
    for s,expiry in notices.items():
        end.loc[(expiry-ONE.resolution).normalize(),s] = np.nan
    forced = opens.notna() & end.isna() & choices.reindex(full, fill_value=False)
    end = end.fillna(close)
    prices = (end/opens-1).where(choices).loc[dates]*10000
    check("retorno BTC", (opens.BTCUSDT.shift(-1)/opens.BTCUSDT-1).loc[daily.index]*10000,daily.btc)
    check("retornos posteriores",wide(published,"return_bp",dates),prices)
    correlations(prices,pd.read_csv(path/"pairs.csv"))
    check("cierres aproximados",daily.loc[dates,"forced"],forced.loc[dates].sum(axis=1))
    check("entradas sin precio",daily.loc[dates,"unfilled"],n.loc[dates]-prices.count(axis=1))
    groups, ic, means, methods = cross_section(momentum.loc[dates],prices)
    check("IC diario",ic,daily.loc[dates,"ic"])
    spread = means[5]-means[1]
    check("diferencial",spread,daily.loc[dates,"spread"])
    check("quintiles", wide(published,"group",dates),groups)
    for q in range(1,6):
        check(f"Q{q}",means[q],daily.loc[dates,f"q{q}"])
    economics = read("economics.csv","day")

    # Agrupar cada slot en la fecha que lo cruza, incluidos los de medianoche.
    flows = pd.read_csv(path/"funding.csv.gz")
    slots = pd.to_datetime(flows.slot_ms,unit="ms",utc=True)
    actual = pd.to_datetime(flows.paid_ms,unit="ms",utc=True)
    if ((actual>=LIMIT).any() or (slots>=LIMIT).any() or (slots<full[0]).any()
            or not actual.dt.floor("h").equals(slots) or flows.duplicated(["symbol","slot_ms"]).any()):
        raise ValueError("funding duplicado o fuera de rango")
    for symbol,stamp in short_gaps(pd.DataFrame(dict(symbol=flows.symbol,slot=slots))):
        day = stamp.normalize()
        if (day in dates and pd.notna(prices.at[day,symbol])
                and not day < notices.get(symbol,day) < stamp):
            raise ValueError(f"revisar posible hueco de funding {symbol} {stamp}")
    flows["date"] = (slots-pd.Timedelta(milliseconds=1)).dt.normalize()
    flows = flows.loc[in_window(flows,slots,forced,notices)].copy()
    flows["mark_flow"] = (-flows.rate*flows.mark).fillna(0.)
    flows["approx"] = -flows.rate.where(flows.mark.isna(),0.)
    sums = flows.groupby(["date","symbol"])[["mark_flow","approx"]].sum().reset_index()
    calendar = daily.index
    known = wide(sums,"mark_flow",calendar)
    proxy = wide(sums,"approx",calendar)
    for label,target in methods.items():
        w = target.reindex(calendar,fill_value=0).fillna(0)
        predicted = money(w,opens.loc[calendar],end.loc[calendar],forced.loc[calendar])
        predicted["funding"] = (known*w/opens.loc[calendar]).sum(axis=1)
        predicted["proxy"] = (proxy*w).sum(axis=1)
        predicted["net"] = predicted.gross+predicted.funding+predicted.proxy-predicted.slippage-predicted.fees
        observed = economics[economics.strategy==label].set_index("day").reindex(calendar)
        for col in predicted:
            check(f"{label} {col}",predicted[col],observed[col])
        check(label+" nominal",w.abs().sum(axis=1),observed.exposure)
        if (observed.exposure>10000).any() or observed.missing.sum():
            raise ValueError("exposición o financiación sin conciliar")
        if label=="momentum":
            check("neto principal",predicted.net,daily.net)
    ledger(path,economics)
    passive = economics[economics.strategy=="btc_spot"].net.sum()
    check("BTC al contado",passive,10000*(np.prod(1+daily.btc_spot/10000)*.9998*.9995/(1.0002*1.0005)-1))
    check("efectivo",economics[economics.strategy=="cash"].net,0.)
    check("observaciones", [len(dates),len(calendar),n.loc[dates].sum()],
          [audit["active"],audit["calendar_days"],audit["ranked"]])
    inference(daily, pd.read_csv(path/"periods.csv"), audit)
    return dict(originals=raw_count, contracts=len(columns), origins=len(dates), ranked=int(n.loc[dates].sum()),
                mean_ic=float(ic.mean()), spread=float(spread.mean()), net=float(daily.net.mean()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path, nargs="?")
    args = parser.parse_args()
    print(verify(args.first))
    if args.second:
        print(replica(args.first,args.second), "archivos idénticos")
