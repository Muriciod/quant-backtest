"""Originales complementarios de FRC-02, con catálogo acotado y SHA-256."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from quant_backtest.binance_vision import download_bytes

from . import um

ROOT = Path("market-data/raw/um-0110")
WARMUP = datetime(2022, 12, 1, tzinfo=UTC)
STEP = timedelta(minutes=5)


def catalog():
    for symbol in um.SYMBOLS:
        yield symbol, "fundingRate", f"{um.BASE}/monthly/fundingRate/{symbol}/{symbol}-fundingRate-2022-12.zip"
        for year in (2023, 2024):
            for month in range(1, 13):
                name = f"{symbol}-metrics-{year}-{month:02}-01.zip"
                yield symbol, "metrics", f"{um.BASE}/daily/metrics/{symbol}/{name}"


def archive(record, fetch=False):
    _, kind, url = record
    name = url.rsplit("/", 1)[1]
    legacy = um.ROOT / kind / name
    path = legacy if legacy.exists() else ROOT / kind / name
    checksum = path.with_suffix(".zip.CHECKSUM")
    if not (path.exists() and checksum.exists()) and not fetch:
        return None, {"status": "missing"}
    data = path.read_bytes() if path.exists() else download_bytes(url)
    check = checksum.read_bytes() if checksum.exists() else download_bytes(url + ".CHECKSUM")
    digest = sha256(data).hexdigest()
    if check.split() != [digest.encode(), name.encode()]:
        raise ValueError(f"CHECKSUM inválido {url}")
    if fetch:
        path.parent.mkdir(exist_ok=True, parents=True)
        for target, payload in ((path, data), (checksum, check)):
            if not target.exists():
                with target.open("xb") as stream:
                    stream.write(payload)
    return path, dict(status="verified", path=path.as_posix(), bytes=len(data), sha256=digest,
                      checksum_sha256=sha256(check).hexdigest())


def fetch():
    def download(record):
        try:
            archive(record, fetch=True)
        except OSError as error:
            return f"{record[2]}: {error}"
        return None

    with ThreadPoolExecutor(6) as pool:
        return [failure for failure in pool.map(download, catalog()) if failure]


def warmup(path):
    rows = um.rows(path)
    if next(rows) != ["calc_time", "funding_interval_hours", "last_funding_rate"]:
        raise ValueError(path)
    values = []
    for i, (ms, hours, rate) in enumerate(rows):
        slot = WARMUP + i * 8 * um.H
        instant = um.EPOCH + int(ms) * um.MS
        value = Decimal(rate)
        if (hours != "8" or not slot <= instant < slot + timedelta(minutes=1)
                or not value.is_finite() or abs(value) >= 1):
            raise ValueError(path)
        values.append(value)
    if len(values) != (um.START - WARMUP) // (8 * um.H):
        raise ValueError(path)
    return values


def interest(path, symbol):
    rows = um.rows(path)
    if next(rows)[:4] != ["create_time", "symbol", "sum_open_interest", "sum_open_interest_value"]:
        raise ValueError(path)
    start = datetime.fromisoformat(path.stem[-10:]).replace(tzinfo=UTC)
    observed = {}
    for stamp, pair, units, nominal, *_ in rows:
        time = datetime.fromisoformat(stamp).replace(tzinfo=UTC)
        value, notional = Decimal(units), Decimal(nominal)
        if pair != symbol or time in observed or any(not x.is_finite() or x <= 0 for x in (value, notional)):
            raise ValueError(path)
        observed[time] = value
    if sorted(observed) != [start + i * STEP for i in range(288)]:
        raise ValueError(path)
    return {slot: 100 * (observed[slot + 11 * STEP] / observed[slot + 10 * STEP] - 1)
            for slot in (start + i * 8 * um.H for i in range(3))}


def extras():
    seeds, oi, ledger = {}, defaultdict(dict), {}
    for record in catalog():
        symbol, kind, url = record
        path, ledger[url] = archive(record)
        if path is None:
            continue
        if kind == "fundingRate":
            seeds[symbol] = warmup(path)
        else:
            oi[symbol].update(interest(path, symbol))
    return seeds, oi, ledger
