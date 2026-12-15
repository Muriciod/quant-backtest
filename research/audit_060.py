"""Auditoría descriptiva de la señal archivada usando solo información al cierre."""
import argparse
import csv
from datetime import date
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_backtest.binance_vision import Archive, SYMBOLS, next_month
from quant_backtest.engine import RESEARCH_END

LEGACY = Path("results/order-flow-0.5.0")


def archived_manifest():
    return pd.read_csv(LEGACY/"inputs/sources.csv").query('interval == "15m"').set_index(["symbol","month"])


def describe(g):
    volume = g.volume
    sales = g.aggressive_share
    return {
        "bars": len(g), "positive_volume": int(volume.gt(0).sum()),
        "baseline_ready": int(g.baseline_ready.sum()), "extreme": int(g.extreme.sum()),
        "old_signal": int(g.old_signal.sum()), "zero_volume": int(volume.eq(0).sum()),
        "median_trades": g.trades.median(), "median_base_volume": volume.median(),
        "median_quote_volume": g.quote.median(),
        "buyer_p10": sales.quantile(.1), "buyer_median": sales.median(), "buyer_p90": sales.quantile(.9),
        "share_quote_extreme": g.quote_extreme.sum(),
        "median_intra_range_bp": g.range_bp.median(),
        "signal_trade_median": g.loc[g.old_signal, "trades"].median(),
        "signal_quote_median": g.loc[g.old_signal, "quote"].median(),
        "signals_per_1000": 1000*g.old_signal.mean(),
    }


def audit(output):
    manifest = archived_manifest()
    all_rows, coverage = [], []
    for symbol, pair in SYMBOLS.items():
        month = date(2017,8,1)
        while month < RESEARCH_END.date():
            archive = Archive(pair,"15m",month,"monthly")
            payload, digest, checksum = archive.cached(Path("market-data"))
            row = manifest.loc[symbol,str(month)]
            if row.sha256 != digest or row.checksum_sha256 != checksum:
                raise ValueError("cambió un ZIP archivado")
            with ZipFile(BytesIO(payload)) as z, z.open(archive.filename[:-4]+".csv") as f:
                raw = pd.read_csv(f, header=None)
            t = pd.to_datetime(raw[0], unit="ms", utc=True)
            if (t.dt.month.ne(month.month).any() or t.dt.year.ne(month.year).any()
                    or raw.shape[1]!=12 or not (raw[0] < 10**13).all()
                    or raw.isna().any().any() or not np.isfinite(raw).all().all()):
                raise ValueError("unidades, rango o esquema inválidos")
            v, q, trades, buy, buy_q = (raw[i] for i in (5,7,8,9,10))
            activity_ok = ((v>0)==(q>0)) & ((v>0)==(trades>0))
            bounds = activity_ok & (buy>=0) & (buy<=v) & (buy_q>=0) & (buy_q<=q)
            if not bounds.all() or trades.lt(0).any() or trades.mod(1).ne(0).any():
                raise ValueError("flujo incompatible")
            def price_check(base, quote):
                slack = (trades+1)*1e-8 + quote.abs()*1e-12
                return ((quote >= base*raw[3]-slack) & (quote <= base*raw[2]+slack)).sum()
            coverage.append(dict(symbol=symbol, month=str(month), rows=len(raw), valid_schema=len(raw),
                                 first=t.min().isoformat(), last=t.max().isoformat(),
                                 quote_vwap_in_range=price_check(v,q),
                                 buy_vwap_in_range=price_check(buy,buy_q),
                                 sell_vwap_in_range=price_check(v-buy,q-buy_q),
                                 grid_aligned=raw[0].mod(900000).eq(0).sum(),
                                 full_close=(raw[6]-raw[0]).eq(899999).sum()))
            month = next_month(month)
    segments = csv.DictReader((LEGACY/"inputs/segments.csv").read_text().splitlines())
    for row in segments:
        if not row["start"] < row["end"] <= "2025-01-01":
            raise ValueError("rango reservado")
        path = LEGACY/"inputs"/row["file"]
        from hashlib import sha256
        if sha256(path.read_bytes()).hexdigest()!=row["sha256"]:
            raise ValueError("cambió el recorte archivado")
        x = pd.read_csv(path)
        timestamp = pd.to_datetime(x.timestamp, utc=True)
        q = (x.volume*1e8).round().astype("int64")
        b = (x.taker_buy_base_asset_volume*1e8).round().astype("int64")
        prior = q.shift().rolling(96).sum()
        all_rows.append(pd.DataFrame(dict(
            symbol=row["symbol"], year=timestamp.dt.year, month=x.timestamp.str[:7],
            volume=x.volume, quote=x.quote_asset_volume, trades=x.number_of_trades,
            aggressive_share=(b/q.where(q>0)), extreme=(q>0)&(5*b<=q),
            quote_extreme=(x.quote_asset_volume>0)&(5*x.taker_buy_quote_asset_volume<=x.quote_asset_volume),
            baseline_ready=prior.gt(0), old_signal=(q>0)&(5*b<=q)&prior.gt(0)&(96*q>=prior),
            range_bp=10000*(x.high-x.low)/x.open)))
    data = pd.concat(all_rows, ignore_index=True)
    frozen = pd.read_csv(LEGACY/"events/counts.csv")
    expected = frozen.iloc[:,2:].sum(axis=1)
    totals = data.groupby(["year","symbol"]).old_signal.sum()
    for (year,symbol), count in zip(zip(frozen.year,frozen.symbol), expected):
        if totals[year,symbol]!=count:
            raise ValueError("el recuento difiere de 0.5.0")
    output.mkdir(parents=True,exist_ok=False)
    for name, fields in (("yearly", ["year","symbol"]), ("monthly", ["month","symbol"])):
        rows = [dict(zip(fields,key))|describe(g) for key,g in data.groupby(fields)]
        pd.DataFrame(rows).to_csv(output/f"{name}.csv",index=False,lineterminator="\n")
    pd.DataFrame(coverage).to_csv(output/"coverage.csv",index=False,lineterminator="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    audit(parser.parse_args().output)
