"""Auditar los ZIP locales y exportar recortes de 15m sin modificar el catálogo OHLCV."""
import argparse
import csv
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO, TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

from catalog_020 import DAY, write_csv
from catalog_041 import inspect_grid
from quant_backtest.binance_vision import Archive, INTERVALS, SYMBOLS, midnight, next_month
from quant_backtest.data import CANDLE_VALUES, FLOW_VALUES, parse_candle
from quant_backtest.engine import RESEARCH_END
from quant_backtest.order_flow import STEP

START = date(2017, 8, 1)
STOP = RESEARCH_END.date()


def read_archive(archive):
    if archive.start < START or archive.end > STOP:
        raise ValueError("archivo fuera de la investigación")
    return archive.cached(Path("market-data"))


def export(pair, start, stop, output):
    path = output / f"{pair}_{start}_{stop}.csv"
    expected = midnight(start)
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("timestamp", *CANDLE_VALUES, *FLOW_VALUES))
        month = start.replace(day=1)
        while month < stop:
            a = Archive(pair, "15m", month, "monthly")
            payload, _, _ = read_archive(a)
            for ts, values in a.rows(payload, start, stop, include_flow=True):
                if ts != expected:
                    raise ValueError(f"datos discontinuos desde {expected}")
                writer.writerow((ts.isoformat(), *values))
                expected += STEP
            month = next_month(month)
    if expected != midnight(stop):
        raise ValueError("tramo truncado")
    return path


def prepare(output):
    output.mkdir(parents=True, exist_ok=False)
    sources, issues, segments = [], [], []
    for symbol, pair in SYMBOLS.items():
        bad = set()
        for interval in INTERVALS:
            month = START
            while month < STOP:
                a = Archive(pair, interval, month, "monthly")
                payload, digest, checksum = read_archive(a)
                count = empty = 0
                with ZipFile(BytesIO(payload)) as z, z.open(a.filename[:-4]+".csv") as f:
                    for row in csv.reader(TextIOWrapper(f, encoding="utf-8"), strict=True):
                        if len(row) != 12:
                            raise ValueError(f"formato inesperado en {a.filename}")
                        bar = parse_candle(midnight(month), tuple(row[1:6]+row[7:11]))
                        count += 1
                        empty += bar.volume == 0
                sources.append(dict(symbol=symbol, interval=interval, month=month, url=a.url, sha256=digest,
                                    checksum_sha256=checksum, rows=count, zero_volume=empty))
                if interval == "15m":
                    for issue, first, observed in inspect_grid(a, payload, end_exclusive=STOP):
                        day = datetime.fromisoformat(first).date()
                        last = (datetime.fromisoformat(observed)-STEP).date() if issue=="missing_open" else day
                        while day <= last:
                            bad.add(day)
                            day += DAY
                        issues.append(dict(symbol=symbol, file=a.filename, issue=issue, first=first, observed=observed))
                month = next_month(month)
        cursor = START
        for end in sorted(bad | {STOP}):
            if cursor < end:
                path = export(pair, cursor, end, output)
                segments.append(dict(symbol=symbol, start=cursor, end=end, file=path.name, bars=(end-cursor).days*96,
                                     sha256=sha256(path.read_bytes()).hexdigest()))
            cursor = end + DAY
    write_csv(output/"sources.csv", sources)
    write_csv(output/"issues.csv", issues)
    write_csv(output/"segments.csv", segments)
    print(len(sources), "ZIP,", len(segments), "tramos,", sum(r["bars"] for r in segments), "velas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    prepare(parser.parse_args().output)
