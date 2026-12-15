"""Conciliación REST / archivos de CSM-01 sin seleccionar por rentabilidad."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, UTC
from decimal import Decimal, localcontext
from hashlib import sha256
import re

from quant_backtest.data import parse_candle
from quant_backtest.execution import ACCOUNTING_CONTEXT
from research import um, um_0120 as src

HOUR = 3_600_000
MIN = 60_000
EXTRA = src.ROOT / "supplements"


def month(t):
    return (um.EPOCH + t*um.MS).strftime("%Y-%m")


def archive(cache, symbol, period, kind):
    if not src.contract(symbol) or not re.fullmatch(r"20(?:19|2[0-4])-\d\d(?:-\d\d)?", period):
        raise ValueError("archivo fuera de muestra")
    stamp = datetime.fromisoformat(period+"-01" if len(period) == 7 else period).replace(tzinfo=UTC)
    if not src.START <= (stamp-um.EPOCH)//um.MS < src.END:
        raise ValueError(period)
    if kind == "fundingRate":
        folder = f"monthly/fundingRate/{symbol}"
    elif kind == "1d":
        folder = f"monthly/klines/{symbol}/1d"
    elif kind == "1m":
        folder = f"daily/klines/{symbol}/1m"
    elif kind == "trades":
        folder = f"daily/trades/{symbol}"
    else:
        raise ValueError(kind)
    filename = f"{symbol}-{kind}-{period}.zip"
    name = f"{kind}/{filename}"
    url = f"{um.BASE}/{folder}/{filename}"
    checksum = cache.read(name+".CHECKSUM", url+".CHECKSUM")
    payload = cache.read(name, url)
    if checksum.split() != [sha256(payload).hexdigest().encode(), filename.encode()]:
        raise ValueError(f"CHECKSUM incorrecto {name}")
    if kind == "trades":
        return um.rows(cache.root / name)
    rows = list(um.rows(cache.root / name))
    if rows and rows[0][0] in ("open_time", "calc_time"):
        rows.pop(0)
    if not rows:
        raise ValueError(f"ZIP vacío {name}")
    return rows


def from_trades(original, rows):
    start = int(original[0])
    stream = iter(rows)
    if next(stream) != ["id", "price", "qty", "quote_qty", "time", "is_buyer_maker"]:
        raise ValueError("cabecera de transacciones inválida")
    prices, previous = [], (-1, -1)
    base = quote = buy = taker = Decimal(0)
    for ident, price, qty, amount, clock, maker in stream:
        t = int(clock)
        if not start <= t < start+MIN:
            continue
        p, v, q = map(Decimal, (price, qty, amount))
        if (int(ident) <= previous[0] or t < previous[1] or maker.lower() not in ("true", "false")
                or not all(x.is_finite() and x > 0 for x in (p, v, q))
                or abs(q-p*v) > Decimal(".000001")):
            raise ValueError("transacción inconsistente")
        previous = int(ident), t
        prices.append(p)
        base += v
        quote += q
        if maker.lower() == "false":
            buy += v
            taker += q
    if not prices or (prices[0], max(prices), min(prices), prices[-1]) != tuple(map(Decimal, original[1:5])):
        raise ValueError("OHLC incompatible con transacciones")
    return [*original[:5], base, original[6], quote, len(prices), buy, taker, 0]


def repaired(original, minutes, trades=None):
    start = int(original[0])
    if start % src.DAY or len(minutes) != 1440:
        raise ValueError("serie de minutos incompleta")
    bars = []
    for i, row in enumerate(minutes):
        t = start+i*MIN
        if len(row) != 12 or int(row[0]) != t or int(row[6]) != t+MIN-1:
            raise ValueError("minuto ausente o desalineado")
        def checked(r):
            bar = parse_candle(um.EPOCH + t*um.MS, tuple(map(str, r[1:6]+r[7:11])))
            src.validate_volume(bar)
            return bar
        try:
            bars.append(checked(row))
        except ValueError:
            if trades is None:
                raise
            minutes[i] = from_trades(row, trades())
            bars.append(checked(minutes[i]))
    prices = (bars[0].open, max(b.high for b in bars), min(b.low for b in bars), bars[-1].close)
    if prices != tuple(map(Decimal, original[1:5])):
        raise ValueError("la reconstrucción cambia OHLC")
    sums = [sum(Decimal(r[idx]) for r in minutes) for idx in (5, 7, 8, 9, 10)]
    return src.daily_bar([start, *prices, sums[0], start+src.DAY-1, *sums[1:], 0])


def join_bars(rest, supplements):
    data = {int(r[0]): r for r in rest}
    seen = set()
    for row in supplements:
        t = int(row[0])
        if t in seen or t in data and int(data[t][8]) > 0:
            raise ValueError(f"vela duplicada {t}")
        seen.add(t)
        data[t] = row
    yield from (data[t] for t in sorted(data))


def parse_payment(row):
    ts = row["fundingTime"]
    slot = ts // HOUR * HOUR
    if not src.START <= ts < src.END:
        raise ValueError("funding fuera de muestra")
    _, rate, mark = um.payment(row, row["symbol"], um.EPOCH + slot*um.MS)
    return slot, ts, rate, mark


def historical_rates(cache):
    payments = defaultdict(dict)
    errors = []
    for a, b in src.quarters():
        for r in src.rates(cache, a, b):
            s = r["symbol"]
            if not src.contract(s):
                continue
            if r["markPrice"] and Decimal(r["markPrice"]) == 0:
                errors.append((s, r["fundingTime"], "zero_mark"))
                r = r | {"markPrice": ""}
            slot, ts, rate, mark = parse_payment(r)
            if slot in payments[s]:
                raise ValueError(f"pago duplicado {s} {slot}")
            payments[s][slot] = (ts, rate, mark)
    return payments, errors


def missing_prices(rest, months):
    # Si REST retuvo solo el último listado, restaurar los meses anteriores completos.
    by_month = defaultdict(list)
    for r in rest:
        by_month[month(r[0])].append(r)
    missing = {m for m in months if not any(int(z[8]) for z in by_month[m])}
    if rest and missing and min(missing) < month(rest[0][0]) and month(rest[0][0]) in months:
        missing.add(month(rest[0][0]))
    return sorted(missing)


def restore(cache, symbol, rest, months):
    extra = []
    active = {row[0] for row in rest if int(row[8])}
    for period in missing_prices(rest, months):
        rows = archive(cache, symbol, period, "1d")
        if any(month(int(r[0])) != period for r in rows):
            raise ValueError(f"mes incorrecto {symbol} {period}")
        extra.extend(row for row in rows if int(row[0]) not in active)
    bars, repairs = {}, []
    for row in join_bars(rest, extra):
        t = int(row[0])
        try:
            bar = src.daily_bar(row)
        except ValueError as exc:
            day = (um.EPOCH+t*um.MS).date().isoformat()
            minutes = archive(cache, symbol, day, "1m")
            bar = repaired(row, minutes, lambda: archive(cache, symbol, day, "trades"))
            repairs.append((symbol, day, str(exc), row[5], bar.volume, row[7], bar.quote_asset_volume))
        bars[t] = bar
    return bars, repairs


def supplement_funding(cache, s, bars, payments):
    # Buscar en el archivo solo meses en que faltan slots principales entre días negociados.
    traded = {t for t,b in bars.items() if b.volume}
    missing = {month(t+h*HOUR) for t in traded if t-src.DAY in traded
               for h in (0, 8, 16) if t+h*HOUR not in payments}
    added = 0
    available = set()
    for year in sorted({int(m[:4]) for m in missing}):
        available.update(src.vision(cache, s, year, "fundingRate"))
    for period in sorted(available & missing):
        data = archive(cache, s, period, "fundingRate")
        seen = set()
        for clock, hours, value in data:
            ts = int(clock)
            slot = ts//HOUR*HOUR
            rate = Decimal(value)
            if (month(ts) != period or slot in seen or int(hours) not in (1, 2, 4, 8)
                    or ts-slot >= MIN or not rate.is_finite() or abs(rate) >= 1):
                raise ValueError(f"tasa inválida {s} {clock}")
            seen.add(slot)
            if slot in payments:
                if payments[slot][:2] != (ts, rate):
                    raise ValueError(f"tasas incompatibles {s} {ts}")
            else:
                payments[slot] = (ts, rate, None)
                added += 1
    return added


def load(fetch=False):
    if sha256(src.PROTOCOL.read_bytes()).hexdigest() != src.PROTOCOL_HASH:
        raise ValueError("cambió el registro")
    rest = src.Cache()
    metadata = src.Cache(src.ROOT / "vision")
    cache = src.Cache(EXTRA, src.network() if fetch else None)
    aliases = defaultdict(set)
    symbols = src.catalog(rest, aliases)
    if symbols != src.catalog(metadata):
        raise ValueError("catálogos incompatibles")
    first = {s: src.first_minute(metadata, s) for s in src.PRIORITY}
    payments, anomalies = historical_rates(rest)
    all_symbols = sorted(set(symbols) | set(payments) | set(aliases))
    current = set(symbols)

    def retrieve(s):
        with localcontext(ACCOUNTING_CONTEXT):
            months = set()
            if s in current:
                for year in range(2019, 2025):
                    months.update(src.vision(metadata, s, year))
            api_rows = list(src.prices(rest, s))
            bars, repairs = restore(cache, s, api_rows, months)
            filled = 0
            for alias in sorted(aliases[s]):
                for row in src.prices(cache, alias):
                    t = row[0]
                    if int(row[8]) and (t not in bars or not bars[t].volume):
                        bars[t] = src.daily_bar(row)
                        filled += 1
            bars = dict(sorted(bars.items()))
            added = supplement_funding(cache, s, bars, payments[s])
            market = {t: b for t,b in bars.items() if b.volume}
            if s in first and market[min(market)].timestamp.date() != first[s].date():
                raise ValueError(f"alta diaria inconsistente {s}")
            meta = dict(symbol=s, rest_bars=len(api_rows), vision_months=len(months),
                        aliases="|".join(sorted(aliases[s])), alias_bars=filled,
                        recovered_months=len(missing_prices(api_rows, months)),
                        bars=len(bars), traded_days=len(market), zero_volume=len(bars)-len(market),
                        funding_added=added, repaired_days=len(repairs), first_minute=first.get(s))
            return s, market, meta, repairs

    prices, inventory, corrections = {}, [], []
    with ThreadPoolExecutor(6) as pool:
        for i, (s, market, meta, repairs) in enumerate(pool.map(retrieve, all_symbols), 1):
            if market:
                prices[s] = market
            inventory.append(meta)
            corrections.extend(repairs)
            if fetch and i % 100 == 0:
                print(i, "contratos revisados", len(cache.records), "originales complementarios")
    for group in (rest, metadata, cache):
        group.seal()
    return prices, payments, inventory, corrections, anomalies


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    markets, payments, _, repairs, anomalies = load(parser.parse_args().fetch)
    print(len(markets), "símbolos", sum(map(len, markets.values())), "velas con volumen",
          sum(map(len, payments.values())), "pagos", len(repairs), "correcciones", len(anomalies), "marcas nulas")
