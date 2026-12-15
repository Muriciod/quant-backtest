"""Tablas, originales normalizados y trazabilidad del estudio CSM-01."""
from collections import Counter, defaultdict
from contextlib import contextmanager
import csv
from decimal import Decimal, localcontext
from gzip import GzipFile
from hashlib import sha256
from io import TextIOWrapper
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_backtest.reporting import _write_json
from research.um import EPOCH, MS
from research.um_0120 import DAY, END, PRIORITY, PROTOCOL, PROTOCOL_HASH, ROOT, asset


@contextmanager
def compressed(path, fields):
    with path.open("xb") as out, GzipFile(filename="", mode="wb", fileobj=out, mtime=0, compresslevel=2) as gz:
        with TextIOWrapper(gz, encoding="utf8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(fields)
            yield writer.writerow


def table(path, name, frame):
    frame.to_csv(path/f"{name}.csv", index=False, float_format="%.12g", lineterminator="\n")


def attribution(ledger):
    """Atribución ex post de los dos extremos. Incluye los costos al salir del grupo."""
    totals = defaultdict(Counter)
    with localcontext(ACCOUNTING_CONTEXT), GzipFile(ledger, "rb") as gz:
        for row in csv.DictReader(TextIOWrapper(gz, encoding="utf8", newline="")):
            if row["strategy"] != "momentum":
                continue
            record = totals[row["symbol"]]
            target = Decimal(row["target"])
            record["long_days"] += target > 0
            record["short_days"] += target < 0
            record["forced"] += row["status"] == "terminal"
            record["charges"] += int(row["charges"])
            record["estimated"] += int(row["estimated"])
            record["turnover"] += abs(Decimal(row["change"])) + abs(Decimal(row["close_change"]))
            for key in ("gross","fees","slippage","funding","proxy","net"):
                record[key] += Decimal(row[key])
            record["max_participation_bp"] = max(record["max_participation_bp"], Decimal(row["participation_bp"]))
    return pd.DataFrame([dict(symbol=s,**row) for s,row in sorted(totals.items())])


def day(t):
    return (EPOCH+t*MS).date().isoformat()


def lifetimes(markets, settlements):
    episodes = []
    for s, data in sorted(markets.items()):
        days = sorted(data)
        start = days[0]
        stop = settlements.get(s, -1)
        for i, t in enumerate(days):
            ends = t <= stop <= t+DAY
            if not ends and i+1 < len(days) and days[i+1] == t+DAY:
                continue
            reason = ("settled" if ends else "gap" if i+1 < len(days)
                      else "right_censored" if t+DAY == END else "unknown")
            episodes.append(dict(symbol=s, first=day(start), last=day(t), days=(t-start)//DAY+1,
                                 end_reason=reason, settlement_utc=EPOCH+stop*MS if ends else None))
            if i+1 < len(days):
                start = days[i+1]
    return episodes


def publish_data(path, data, payments, inventory, corrections, anomalies, settlements, sources,
                 ranked, eligibility, observed):
    original = data
    data = {s:m for s,m in original.items() if asset(s)}
    dates = {d:day(d) for d in range(min(min(x) for x in data.values()), END, DAY)}
    with compressed(path/"ohlcv.csv.gz", ("date","symbol","open","high","low","close","volume",
                    "quote_usdt","trades","buy_volume","buy_quote")) as emit:
        for s, bars in sorted(data.items()):
            for d, b in sorted(bars.items()):
                emit((dates[d], s, b.open, b.high, b.low, b.close, b.volume, b.quote_asset_volume,
                      b.number_of_trades, b.taker_buy_base_asset_volume, b.taker_buy_quote_asset_volume))
    with compressed(path/"funding.csv.gz", ("symbol","slot_ms","paid_ms","rate","mark")) as emit:
        for s in sorted(data):
            for slot, (ts, rate, mark) in sorted(payments[s].items()):
                emit((s, slot, ts, rate, mark))
    episodes = lifetimes(data, settlements)
    table(path, "episodes", pd.DataFrame(episodes))
    table(path, "repairs", pd.DataFrame(corrections, columns=[
        "symbol","date","issue","original_base","base","original_quote","quote_usdt"]))
    table(path, "invalid_marks", pd.DataFrame(anomalies, columns=["symbol","paid_ms","issue"]))
    table(path, "settlements", pd.DataFrame([dict(symbol=s, settlement_utc=EPOCH+t*MS,
          source=sources[s]) for s,t in settlements.items()]))

    by_asset = defaultdict(list)
    with compressed(path/"eligibility.csv.gz", ("date","symbol","consecutive","quote_usdt",
                    "median_20d","strength","status")) as emit:
        for d, s, count, quote, adv, score, status in eligibility:
            emit((dates[d], s, count, quote, adv, score, status))
            if status == "eligible":
                by_asset[s].append(d)
    with compressed(path/"ranking.csv.gz", ("date","symbol","strength","rank","midrank","group",
                    "quote_usdt","median_20d","entry","exit","return_bp","status")) as emit:
        for d, picks in ranked.items():
            for i, pick in enumerate(picks):
                row = observed[d][i] if d in observed else None
                measures = (None,None,None,"small_universe")
                if row is not None:
                    measures = (row.entry, row.exit, row.result*10000 if row.result is not None else None,
                                row.status)
                emit((dates[d],pick.symbol,pick.strength,pick.rank,pick.midrank,pick.group,
                      pick.quote,pick.median,*measures))

    for row in inventory:
        s = row["symbol"]
        bars, rates, eligible = original.get(s, {}), payments.get(s, {}), by_asset[s]
        first, last = (min(bars), max(bars)) if bars else (None, None)
        volume = [float(b.quote_asset_volume) for b in bars.values()]
        row.update(first_traded=day(first) if bars else None, last_traded=day(last) if bars else None,
                   settlement_utc=EPOCH+settlements[s]*MS if s in settlements else None,
                   settlement_source=sources.get(s),
                   status="index" if not asset(s) else "no_trades" if not bars
                   else "at_cutoff" if last+DAY == END else "settled" if s in settlements else "unknown",
                   eligible_days=len(eligible), first_eligible=day(eligible[0]) if eligible else None,
                   ranked_days=sum(t in observed for t in eligible),
                   first_ranked=next((day(t) for t in eligible if t in observed), None),
                   median_quote_usdt=np.median(volume) if volume else None,
                   p10_quote_usdt=np.quantile(volume,.1) if volume else None,
                   payments=len(rates), first_funding=EPOCH+min(rates)*MS if rates else None,
                   last_funding=EPOCH+max(rates)*MS if rates else None,
                   missing_marks=sum(mark is None for _,_,mark in rates.values()),
                   outside_trading_days=sum((slot//DAY)*DAY not in bars for slot in rates))
    table(path, "inventory", pd.DataFrame(inventory))
    table(path, "contracts", pd.DataFrame([r for r in inventory if r["status"] not in {"index","no_trades"}]))
    return dict(traded_contracts=len(data), daily_bars=sum(map(len,data.values())),
                recorded_payments=sum(len(payments[s]) for s in data),
                ever_eligible=len([days for days in by_asset.values() if days]),
                ever_ranked=sum(bool(r["ranked_days"]) for r in inventory),
                settlements=len(settlements), episodes=len(episodes), repairs=len(corrections),
                zero_marks=len(anomalies), alias_days=sum(r["alias_bars"] for r in inventory),
                funding_added=sum(r["funding_added"] for r in inventory),
                zero_volume=sum(r["zero_volume"] for r in inventory),
                historical_status=dict(Counter(r["status"] for r in inventory)))


def individual(market, eligibility, observed):
    records = []
    for s in PRIORITY:
        quotes = pd.Series({t: float(c.quote_asset_volume) for t,c in market[s].items()})
        screening = pd.DataFrame([(d, flag) for d,name,*_,flag in eligibility if name == s],
                                 columns=["day","flag"])
        rows = []
        for d, outcomes in observed.items():
            for x in outcomes:
                if x.pick.symbol == s:
                    rows.append((d, x.pick.group, (float(x.pick.midrank)-1)/(len(outcomes)-1),
                                 10000*float(x.result) if x.result is not None else None))
        panel = pd.DataFrame(rows, columns=["day","group","percentile","bps"])
        for period in ["all", *range(2019, 2025)]:
            a, b = (0, END) if period == "all" else (
                int(pd.Timestamp(f"{period}-01-01", tz="UTC").timestamp())*1000,
                int(pd.Timestamp(f"{period+1}-01-01", tz="UTC").timestamp())*1000)
            volume = quotes[(quotes.index >= a) & (quotes.index < b)]
            if volume.empty:
                continue
            sample = panel[(panel.day >= a) & (panel.day < b)]
            flags = screening[(screening.day >= a) & (screening.day < b)].flag
            bottom, top = sample[sample.group == 1], sample[sample.group == 5]
            records.append(dict(symbol=s, period=period, volume_days=len(volume), p10=volume.quantile(.1),
                   median=volume.median(), minimum=volume.min(), warmup=(flags == "warmup").sum(),
                   low_median=(flags == "low_median").sum(), low_last=(flags == "low_last").sum(),
                   eligible=(flags == "eligible").sum(), ranked=len(sample), avg_percentile=sample.percentile.mean(),
                   top_days=len(top), bottom_days=len(bottom), top_bps=top.bps.mean(), bottom_bps=bottom.bps.mean(),
                   all_bps=sample.bps.mean()))
    return pd.DataFrame(records)


def registration(path, spot):
    files = [Path("research")/f"{name}_0120.py" for name in
             ("um","recover","study","economics","report")]
    files += [Path("research/um.py"), Path("research/settlements_0120.csv")]
    files += [Path("src/quant_backtest")/f"{p}.py" for p in
              ("data","engine","regimes","execution","binance_vision","reporting","__init__")]
    manifests = [ROOT/"sources.json", ROOT/"vision/sources.json", ROOT/"supplements/sources.json"]
    def digests(items):
        return {p.as_posix(): sha256(p.read_bytes()).hexdigest() for p in items}
    (path/"protocol.md").write_bytes(PROTOCOL.read_bytes())
    _write_json(path/"registration.json", dict(protocol_sha256=PROTOCOL_HASH, version=__version__,
                python=python_version(), numpy=np.__version__, pandas=pd.__version__,
                code=digests(files), data=digests(manifests), spot=spot))
