"""Inventario histórico local sin acceder a la reserva ni a la red."""

import argparse
import csv
from datetime import date, datetime, timedelta
from io import BytesIO, TextIOWrapper
from zipfile import ZipFile
from itertools import product
from pathlib import Path

from catalog_020 import DAY, write_csv
from quant_backtest.binance_vision import Archive, EPOCH, INTERVALS, SYMBOLS, next_month, midnight
from quant_backtest.data import parse_interval
from quant_backtest.datasets import Catalog, DatasetKey
from quant_backtest.lab import _offline


def inspect_grid(archive, payload, *, end_exclusive=date(2022, 1, 1)):
    """Contrasta con la grilla UTC, incluso si el proveedor cambió el origen intradía."""
    if archive.end > min(end_exclusive, date(2025, 1, 1)):
        raise ValueError("archivo fuera de la ampliación")
    ms = timedelta(milliseconds=1)
    first = (midnight(archive.start) - EPOCH) // ms
    end = (midnight(archive.end) - EPOCH) // ms
    step = parse_interval(archive.interval) // ms
    expected = first
    previous = first - 1
    def iso(t):
        return (EPOCH + t * ms).isoformat()
    with ZipFile(BytesIO(payload)) as z, z.open(archive.filename[:-4]+".csv") as f:
        for row in csv.reader(TextIOWrapper(f, encoding="utf-8")):
            opened, closed = int(row[0]), int(row[6])
            if not previous < opened < end:
                raise ValueError("duplicado, orden o unidad inválidos")
            previous = opened
            if opened % step:
                yield "misaligned_open", iso(opened), iso(closed)
                continue
            if opened > expected:
                yield "missing_open", iso(expected), iso(opened)
            if closed != opened + step - 1:
                yield "irregular_close", iso(opened), iso(closed)
            expected = opened + step
    if expected < end:
        yield "missing_open", iso(expected), iso(end)


def prepare(output):
    catalog = Catalog(Path("market-data"), fetch=_offline)
    issues, archives, spans = [], [], []
    for (symbol, pair), interval in product(SYMBOLS.items(), INTERVALS):
        for cohort, start, end in (("pre2021", date(2017, 8, 1), date(2021, 1, 1)),
                                    ("new2021", date(2021, 1, 1), date(2022, 1, 1))):
            bad = set()
            month = start
            while month < end:
                archive = Archive(pair, interval, month, "monthly")
                payload, digest, checksum = archive.cached(catalog.root)
                archives.append(dict(cohort=cohort, symbol=symbol, interval=interval, month=month,
                                     url=archive.url, sha256=digest, checksum_sha256=checksum))
                for issue, first, observed in inspect_grid(archive, payload):
                    day = datetime.fromisoformat(first).date()
                    last = day
                    if issue == "missing_open":
                        last = (datetime.fromisoformat(observed) - parse_interval(interval)).date()
                    while day <= last:
                        bad.add(day)
                        day += DAY
                    issues.append(dict(cohort=cohort, symbol=symbol, interval=interval,
                                       file=archive.filename, issue=issue, timestamp=first, observed=observed))
                month = next_month(month)
            cursor = start
            for stop in sorted(bad | {end}):
                if stop > cursor:
                    key = DatasetKey(symbol, interval, cursor, stop)
                    snapshot = catalog.verify(catalog.download(key).path)
                    spans.append(dict(cohort=cohort, symbol=symbol, interval=interval, start=cursor, end=stop,
                                      days=(stop-cursor).days, bars=snapshot.bars, sha256=snapshot.sha256,
                                      dataset=snapshot.path.as_posix()))
                cursor = stop + DAY
            print(symbol, interval, cohort, "excluded days", len(bad), flush=True)
    output.mkdir(exist_ok=False, parents=True)
    for name, rows in (("sources", archives), ("issues", issues), ("segments", spans)):
        write_csv(output / f"{name}.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    prepare(parser.parse_args().output)
