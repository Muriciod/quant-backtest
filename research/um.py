"""Caché pública acotada a FRC-01. Solo python -m research.um --fetch usa red."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile

from quant_backtest.binance_vision import EPOCH, download_bytes, next_month
from quant_backtest.data import parse_candle
from quant_backtest.reporting import _write_json

ROOT = Path("market-data/raw/um-0100")
BASE = "https://data.binance.vision/data/futures/um"
CAT = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=data/futures/um"
SYMBOLS = ("BTCUSDT", "ETHUSDT")
START = datetime(2023, 1, 1, tzinfo=UTC)
END = datetime(2025, 1, 1, tzinfo=UTC)
H = timedelta(hours=1)
MS = timedelta(milliseconds=1)
KINDS = ("klines", "markPriceKlines", "indexPriceKlines", "fundingRate")


def urls():
    for symbol in SYMBOLS:
        for year in (2023, 2024):
            yield f"{CAT}/daily/metrics/{symbol}/{symbol}-metrics-{year}-"
            for month in (1, 7):
                start = datetime(year, month, 1, tzinfo=UTC)
                end = datetime(year + (month == 7), 7 if month == 1 else 1, 1, tzinfo=UTC)
                yield (f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={symbol}"
                       f"&startTime={(start-EPOCH)//MS}&endTime={(end-EPOCH)//MS-1}&limit=1000")
                yield f"{BASE}/daily/metrics/{symbol}/{symbol}-metrics-{year}-{month:02}-01.zip"
            for month in range(1, 13):
                for kind in KINDS:
                    stem = "fundingRate" if kind == "fundingRate" else "1h"
                    folder = "" if kind == "fundingRate" else "1h/"
                    yield f"{BASE}/monthly/{kind}/{symbol}/{folder}{symbol}-{stem}-{year}-{month:02}.zip"


def supplements():
    # Días completos ausentes de los ZIP mensuales en el inventario inicial.
    for symbol in SYMBOLS:
        for kind, key in (("markPriceKlines", "symbol"), ("indexPriceKlines", "pair")):
            dates = ["02-24"]
            if key == "pair" and symbol == "BTCUSDT":
                dates += ["02-13", "04-07", "04-08"]
            for day in dates:
                start = (datetime.fromisoformat(f"2023-{day}T00:00:00+00:00")-EPOCH)//MS
                yield (f"https://fapi.binance.com/fapi/v1/{kind}?{key}={symbol}&interval=1h"
                       f"&startTime={start}&endTime={start+86400000-1}&limit=24")


def corrections():
    for symbol in SYMBOLS:
        yield (f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval=1h"
               "&startTime=1730145600000&endTime=1730149199999&limit=1")


def correct(month, replacement):
    row, = replacement
    result = list(month)
    i, = (i for i, old in enumerate(month) if int(old[0]) == int(row[0]))
    if Decimal(month[i][5]) != 0 or Decimal(row[5]) <= 0:
        raise ValueError("corrección OHLCV incompatible")
    result[i] = row
    return result


def path_for(url):
    if url.startswith(CAT):
        return ROOT / (url.split("/")[-1] + "list.xml")
    if url.startswith(BASE):
        _, kind, *_, filename = url.removeprefix(BASE+"/").split("/")
        return ROOT / kind / filename
    endpoint = urlsplit(url)
    params = parse_qs(endpoint.query)
    symbol, = params.get("symbol") or params["pair"]
    directory = ROOT / endpoint.path.split("/")[-1] if "interval" in params else ROOT
    return directory / f"{symbol}-{params['startTime'][0]}.json"


def original(url, fetch=False):
    path = path_for(url)
    def read(file, source):
        if not file.exists() and fetch:
            payload = download_bytes(source)
            file.parent.mkdir(exist_ok=True, parents=True)
            with file.open("xb") as f:
                f.write(payload)
        return file.read_bytes()
    data = read(path, url)
    digest = sha256(data).hexdigest()
    record = dict(path=path.as_posix(), bytes=len(data), sha256=digest)
    if url.endswith(".zip"):
        checksum = read(Path(str(path)+".CHECKSUM"), url+".CHECKSUM")
        if checksum.split() != [digest.encode(), path.name.encode()]:
            raise ValueError(f"CHECKSUM inválido {url}")
        record["checksum_sha256"] = sha256(checksum).hexdigest()
    return record


def sources(fetch=False, catalog=urls, name="sources.json"):
    with ThreadPoolExecutor(6) as pool:
        records = dict(zip(catalog(), pool.map(lambda u: original(u, fetch), catalog()), strict=True))
    manifest = ROOT / name
    if fetch and not manifest.exists():
        _write_json(manifest, records)
    if json.loads(manifest.read_bytes()) != records:
        raise ValueError("cambió un original de Binance")
    return records


def payment(row, symbol, slot):
    instant = EPOCH + row["fundingTime"] * MS
    rate = Decimal(row["fundingRate"])
    mark = Decimal(row["markPrice"]) if row["markPrice"] else None
    if (row["symbol"] != symbol or not slot <= instant < slot + timedelta(minutes=1)
            or not rate.is_finite() or abs(rate) >= 1
            or mark is not None and (not mark.is_finite() or mark <= 0)):
        raise ValueError(f"funding inválido {symbol} {slot}")
    return instant, rate, mark


def bar(row, slot, *, contract=False):
    if (len(row) != 12 or int(row[0]) != (slot-EPOCH)//MS
            or int(row[6]) != (slot+H-EPOCH)//MS-1):
        raise ValueError(f"vela horaria faltante o desalineada {slot}")
    values = row[1:6] + row[7:11] if contract else row[1:6]
    return parse_candle(slot, tuple(map(str, values)))


def rows(path):
    with ZipFile(path) as z:
        name = path.with_suffix(".csv").name
        if z.namelist() != [name]:
            raise ValueError(f"contenido inesperado {path}")
        with z.open(name) as stream, TextIOWrapper(stream, encoding="utf8", newline="") as f:
            yield from csv.reader(f, strict=True)




def hourly(data, start, end, *, contract=False):
    return {slot: bar(row, slot, contract=contract) for slot, row in zip(
        (start+i*H for i in range((end-start)//H)), data, strict=True)}


def funding(symbol, api, archive, start, end):
    result = {}
    slots = (start+i*8*H for i in range((end-start)//(8*H)))
    for slot, row, (ms, hours, rate) in zip(slots, api, archive, strict=True):
        paid = payment(row, symbol, slot)
        if hours != "8" or paid[:2] != (EPOCH+int(ms)*MS, Decimal(rate)):
            raise ValueError(f"discrepancia API/ZIP {symbol} {slot}")
        result[slot] = paid
    return result


def interest(symbol, paths):
    listed, samples = 0, {}
    for path in paths:
        if path.suffix == ".xml":
            catalog = ElementTree.fromstring(path.read_bytes())
            names = {node.text.split("/")[-1] for node in catalog.findall(".//{*}Key")}
            year = int(path.stem.split("-")[2])
            day = START.replace(year=year)
            while day.year == year:
                name = f"{symbol}-metrics-{day.date()}.zip"
                if {name, name+".CHECKSUM"} <= names:
                    listed += 1
                day += 24*H
        elif path.parent.name == "metrics":
            data = rows(path)
            if next(data)[:4] != ["create_time", "symbol", "sum_open_interest", "sum_open_interest_value"]:
                raise ValueError(path)
            start = datetime.fromisoformat(path.stem[-10:]).replace(tzinfo=UTC)
            times = []
            for stamp, pair, oi, value, *_ in data:
                if pair != symbol or any(not Decimal(x).is_finite() or Decimal(x) <= 0 for x in (oi, value)):
                    raise ValueError(path)
                times.append(datetime.fromisoformat(stamp).replace(tzinfo=UTC))
            if sorted(times) != [start+i*timedelta(minutes=5) for i in range(288)]:
                raise ValueError(path)
            samples[str(start.date())] = dict(rows=len(times), ordered=times == sorted(times))
    return dict(listed_days=listed, samples=samples)


def load(symbol):
    if symbol not in SYMBOLS:
        raise ValueError(symbol)
    paths = [path_for(url) for url in urls() if symbol in url]
    api = [row for p in paths if p.suffix == ".json" for row in json.loads(p.read_bytes())]
    hourly_data = {kind: {} for kind in KINDS[:3]}
    rates = []
    for path in paths:
        kind = path.parent.name
        if kind not in KINDS:
            continue
        data = rows(path)
        header = next(data)
        start = datetime.strptime(path.stem[-7:], "%Y-%m").replace(tzinfo=UTC)
        end = next_month(start)
        if kind == "fundingRate":
            if header != ["calc_time", "funding_interval_hours", "last_funding_rate"]:
                raise ValueError(path)
            month = list(data)
            if len(month) != (end-start)//(8*H):
                raise ValueError(path)
            rates.extend(month)
            continue
        if header[:7] != ["open_time", "open", "high", "low", "close", "volume", "close_time"]:
            raise ValueError(path)
        month = list(data)
        if kind == "klines" and start.strftime("%Y-%m") == "2024-10":
            url, = (url for url in corrections() if symbol in url)
            month = correct(month, json.loads(path_for(url).read_bytes()))
        for url in supplements():
            if kind in url and symbol in url:
                stamp = EPOCH + int(path_for(url).stem.split("-")[-1])*MS
                if start <= stamp < end:
                    extra = json.loads(path_for(url).read_bytes())
                    hourly(extra, stamp, stamp+24*H)
                    month.extend(extra)
        month.sort(key=lambda r: int(r[0]))
        hourly_data[kind].update(hourly(month, start, end, contract=kind == "klines"))
    if any(len(series) != (END-START)//H for series in hourly_data.values()):
        raise ValueError("cobertura incompleta")
    paid = funding(symbol, api, rates, START, END)
    marks = hourly_data["markPriceKlines"]
    outside = [t.isoformat() for t, (_, _, m) in paid.items()
               if m is not None and not marks[t].low <= m <= marks[t].high]
    if any(not b.volume for b in hourly_data["klines"].values()):
        raise ValueError("vela de contrato sin operaciones")
    audit = dict(hours={key: len(series) for key, series in hourly_data.items()},
                 corrected_zero_volume=["2024-10-28T20:00:00+00:00"], outside_mark_bar=outside,
                 payments=len(paid), missing_marks=sum(m is None for _, _, m in paid.values()),
                 first_mark=next((t.isoformat() for t, _, m in paid.values() if m is not None), None),
                 max_delay_ms=max((t-slot)//MS for slot,(t, _, _) in paid.items()),
                 open_interest=interest(symbol, paths))
    return hourly_data, paid, audit


def inventory(fetch=False):
    return (sources(fetch) | sources(fetch, supplements, "supplements.json")
            | sources(fetch, corrections, "corrections.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    records = inventory(parser.parse_args().fetch)
    print(len(records), "originales", sum(r["bytes"] for r in records.values()), "bytes")
    for symbol in SYMBOLS:
        print(symbol, load(symbol)[2])
