"""Originales públicos de CSM-01. La red se habilita únicamente con --fetch."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import quote
from xml.etree import ElementTree

from quant_backtest.binance_vision import EPOCH, download_bytes
from quant_backtest.data import parse_candle
from quant_backtest.engine import RESEARCH_END
from quant_backtest.reporting import _write_json
from research.um import CAT, MS

ROOT = Path("market-data/raw/um-0120")
PROTOCOL = Path("docs/protocolo-0.12.0.md")
PROTOCOL_HASH = "2fee6997b972c8d14c22b457ff15b2efdc7877a25b1e5a73e1a1b557769731a0"
DAY = 86_400_000
START = (datetime(2019, 9, 1, tzinfo=UTC) - EPOCH) // MS
END = (RESEARCH_END - EPOCH) // MS
INDICES = {"BTCDOMUSDT", "DEFIUSDT", "BLUEBIRDUSDT", "FOOTBALLUSDT"}
UNAVAILABLE = {-1121, -1122}
PRIORITY = ("BTCUSDT", "ETHUSDT", "NEARUSDT", "AVAXUSDT", "LINKUSDT")


def contract(symbol):
    return bool(re.fullmatch("[A-Z0-9]+USDT", symbol)) and symbol not in INDICES


def asset(symbol):
    # El catálogo original también incluye el índice compuesto DOTECO.
    return contract(symbol) and symbol != "DOTECOUSDT"


def alias_base(symbol):
    match = re.fullmatch(r"([A-Z0-9]+USDT)(?:_?SETTLED)+", symbol)
    return match[1] if match and contract(match[1]) else None


def windows():
    boundary = START + 1000 * DAY
    return ((START, boundary), (boundary, END))


def api(kind, start, stop, symbol=None):
    if not START <= start < stop <= END:
        raise ValueError("fuera del período registrado")
    if kind == "klines" and symbol and (contract(symbol) or alias_base(symbol)) and stop-start <= 1000*DAY:
        prefix = f"symbol={symbol}&interval=1d&"
    elif kind == "fundingRate" and (symbol is None or contract(symbol)):
        prefix = f"symbol={symbol}&" if symbol else ""
    else:
        raise ValueError("consulta no admitida")
    return (f"https://fapi.binance.com/fapi/v1/{kind}?{prefix}"
            f"startTime={start}&endTime={stop-1}&limit=1000")


def paginate(page, start, stop, limit=1000):
    # Una página llena puede cortar a varios contratos en el mismo milisegundo.
    while start < stop:
        rows = page(start)
        times = [r["fundingTime"] for r in rows]
        if (len(times) > limit or times != sorted(times)
                or times and not (start <= times[0] <= times[-1] < stop)):
            raise ValueError("fechas o tamaño de página de funding inválidos")
        if len(rows) < limit:
            yield from rows
            return
        if times[-1] <= start:
            raise ValueError("paginación sin avance")
        start = times[-1]
        yield from (r for r in rows if r["fundingTime"] < start)


def daily_bar(row):
    if (len(row) != 12 or not START <= int(row[0]) < END or int(row[0]) % DAY
            or int(row[6]) != int(row[0]) + DAY - 1):
        raise ValueError("vela diaria desalineada o fuera de muestra")
    bar = parse_candle(EPOCH + int(row[0])*MS, tuple(map(str, row[1:6] + row[7:11])))
    validate_volume(bar)
    return bar


def validate_volume(bar):
    buy, quote = bar.taker_buy_base_asset_volume, bar.taker_buy_quote_asset_volume
    tolerance = Decimal("0.000001")
    for base, amount in ((bar.volume, bar.quote_asset_volume), (buy, quote),
                         (bar.volume-buy, bar.quote_asset_volume-quote)):
        if not bar.low*base - tolerance <= amount <= bar.high*base + tolerance:
            raise ValueError("volumen cotizado incompatible con el rango OHLC")


class Cache:
    def __init__(self, root=ROOT, fetch=None):
        self.root = root
        self.fetch = fetch
        self.manifest = root / "sources.json"
        self.pinned = json.loads(self.manifest.read_bytes()) if self.manifest.exists() else None
        self.records = {}

    def read(self, name, url):
        path = self.root / name
        if self.pinned is not None and name not in self.pinned:
            raise ValueError(f"original no registrado {name}")
        if not path.exists() and self.fetch is not None:
            payload = self.fetch(url)
            if not isinstance(payload, bytes) or not payload:
                raise ValueError(f"descarga vacía {name}")
            if self.pinned is not None and sha256(payload).hexdigest() != self.pinned[name]["sha256"]:
                raise ValueError(f"la descarga ya no coincide con el original {name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=path.parent) as tmp:
                part = Path(tmp) / "data"
                part.write_bytes(payload)
                part.rename(path)
        data = path.read_bytes()
        record = dict(url=url, bytes=len(data), sha256=sha256(data).hexdigest())
        if (self.pinned is not None and self.pinned.get(name) != record
                or self.pinned is None and self.fetch is None):
            raise ValueError(f"original sin verificar o alterado {name}")
        self.records[name] = record
        return data

    def seal(self):
        if self.pinned is not None:
            if self.pinned != self.records:
                raise ValueError("inventario incompleto")
        elif self.fetch and self.records:
            _write_json(self.manifest, self.records)
        else:
            raise ValueError("inventario ausente")


def catalog(cache, aliases=None):
    symbols = set()
    for kind in ("klines", "fundingRate"):
        marker = ""
        page = 0
        while True:
            url = f"{CAT}/monthly/{kind}/&delimiter=/&max-keys=1000"
            if marker:
                url += "&marker=" + quote(marker)
            xml = ElementTree.fromstring(cache.read(f"{kind}-{page}.xml", url))
            for node in xml.findall("{*}CommonPrefixes/{*}Prefix"):
                symbol = node.text.rstrip("/").split("/")[-1]
                if contract(symbol):
                    symbols.add(symbol)
                elif aliases is not None and alias_base(symbol):
                    aliases[alias_base(symbol)].add(symbol)
            if xml.findtext("{*}IsTruncated") == "false":
                break
            tail = xml.findtext("{*}NextMarker")
            if not tail or tail <= marker:
                raise ValueError("paginación de catálogo inválida")
            marker = tail
            page += 1
    if not symbols:
        raise ValueError("catálogo vacío")
    return sorted(symbols)


def prices(cache, symbol):
    for start, stop in windows():
        data = json.loads(cache.read(f"bars/{symbol}-{start}.json", api("klines", start, stop, symbol)))
        if isinstance(data, dict) and data.get("code") in UNAVAILABLE:
            continue
        if not isinstance(data, list) or len(data) > 1000:
            raise ValueError(f"respuesta inesperada {symbol}")
        previous = start-1
        for row in data:
            if not previous < row[0] < stop:
                raise ValueError(f"fechas OHLCV inválidas {symbol}")
            previous = row[0]
            yield row


def quarters():
    for year in range(2019, 2025):
        for month in (1, 4, 7, 10):
            a = datetime(year, month, 1, tzinfo=UTC)
            b = datetime(year+(month == 10), 1 if month == 10 else month+3, 1, tzinfo=UTC)
            if (b-EPOCH)//MS > START:
                yield max(START, (a-EPOCH)//MS), (b-EPOCH)//MS


def rates(cache, start, stop):
    def page(t):
        url = api("fundingRate", t, stop)
        return json.loads(cache.read(f"rates/{t}.json", url))
    return paginate(page, start, stop)


def listed_months(payload, symbol, year, kind="1d"):
    xml = ElementTree.fromstring(payload)
    if not 2019 <= year < 2025 or xml.findtext("{*}IsTruncated") != "false":
        raise ValueError("listado incompleto o fuera del período")
    names = {item.text for item in xml.findall("{*}Contents/{*}Key")}
    result = set()
    for i in range(1, 13):
        month = f"{year}-{i:02}"
        directory = f"klines/{symbol}/1d" if kind == "1d" else f"fundingRate/{symbol}"
        key = f"data/futures/um/monthly/{directory}/{symbol}-{kind}-{month}.zip"
        if {key, key+".CHECKSUM"} <= names:
            names.difference_update({key, key+".CHECKSUM"})
            if month >= "2019-09":
                result.add(month)
    if names:
        raise ValueError(f"listado con nombres o CHECKSUM inválidos {names}")
    return result


def vision(cache, symbol, year, kind="1d"):
    if not contract(symbol) or year not in range(2019, 2025) or kind not in ("1d", "fundingRate"):
        raise ValueError("consulta de archivo inválida")
    directory = f"klines/{symbol}/1d" if kind == "1d" else f"fundingRate/{symbol}"
    url = f"{CAT}/monthly/{directory}/{symbol}-{kind}-{year}-"
    return listed_months(cache.read(f"{year}/{symbol}.xml", url), symbol, year, kind)


def first_minute(cache, symbol):
    if symbol not in PRIORITY:
        raise ValueError(symbol)
    url = (f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval=1m"
           f"&startTime={START}&endTime={END-1}&limit=1")
    row, = json.loads(cache.read(f"{symbol}-first.json", url))
    if (not START <= row[0] < END or row[0] % 60000 or row[6] != row[0]+59999
            or not parse_candle(EPOCH+row[0]*MS, tuple(map(str, row[1:6]+row[7:11]))).volume):
        raise ValueError("primera operación inválida")
    return EPOCH+row[0]*MS


def scan_vision(fetch=False):
    cache = Cache(ROOT / "vision", network() if fetch else None)
    symbols = catalog(cache)
    for symbol in PRIORITY:
        print(symbol, first_minute(cache, symbol))
    errors = []
    # Solo metadatos de los años permitidos. No se depende de que REST retenga el símbolo.
    with ThreadPoolExecutor(6) as pool:
        jobs = {pool.submit(vision, cache, s, y): (s, y) for s in symbols for y in range(2019, 2025)}
        for i, job in enumerate(as_completed(jobs), 1):
            try:
                job.result()
            except Exception as exc:
                errors.append((jobs[job], str(exc)))
                print("ERROR", errors[-1])
            if i % 250 == 0 or i == len(jobs):
                print("catálogos", i, "/", len(jobs))
    if errors:
        raise ValueError(f"{len(errors)} consultas incompletas. Reanudar con --vision --fetch")
    cache.seal()
    print("SHA-256 del inventario de archivos", sha256(cache.manifest.read_bytes()).hexdigest())


def network():
    # Límites independientes para funding y velas. Un acceso en bruto por URL.
    locks = {key: Lock() for key in ("fundingRate?", "klines?")}
    last = dict.fromkeys(locks, 0.0)

    def fetch(url):
        for key, delay in (("fundingRate?", .70), ("klines?", .20)):
            if key in url:
                with locks[key]:
                    sleep(max(0, last[key] + delay - monotonic()))
                    last[key] = monotonic()
        try:
            return download_bytes(url)
        except HTTPError as exc:
            if exc.code == 400 and "/klines?" in url:
                body = exc.read()
                if json.loads(body).get("code") in UNAVAILABLE:
                    return body
            raise
    return fetch


def acquire(fetch=False):
    if sha256(PROTOCOL.read_bytes()).hexdigest() != PROTOCOL_HASH:
        raise ValueError("cambió el protocolo")
    cache = Cache(fetch=network() if fetch else None)
    symbols = catalog(cache)
    print(len(symbols), "símbolos candidatos en directorios históricos")
    errors = []

    def pull_prices(symbol):
        return sum(1 for _ in prices(cache, symbol))

    def pull_rates(period):
        return {r["symbol"] for r in rates(cache, *period) if contract(r["symbol"])}

    def collect(futures, kind):
        names = set()
        for i, job in enumerate(as_completed(futures), 1):
            try:
                result = job.result()
                if isinstance(result, set):
                    names.update(result)
            except Exception as exc:
                errors.append((futures[job], str(exc)))
                print("ERROR", errors[-1])
            if i % 50 == 0 or i == len(futures) or kind == "tasas":
                print(kind, i, "/", len(futures), "originales", len(cache.records))
        return names

    with ThreadPoolExecutor(5) as bars, ThreadPoolExecutor(4) as funding:
        requests = {bars.submit(pull_prices, s): s for s in symbols}
        periods = {funding.submit(pull_rates, period): period for period in quarters()}
        collect(requests, "velas")
        extra = collect(periods, "tasas") - set(symbols)
        collect({bars.submit(pull_prices, s): s for s in sorted(extra)}, "extra")
    if errors:
        raise ValueError(f"{len(errors)} consultas incompletas. Reanudar con --fetch")
    cache.seal()
    print("SHA-256 del manifiesto", sha256(cache.manifest.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--vision", action="store_true")
    args = parser.parse_args()
    (scan_vision if args.vision else acquire)(args.fetch)
