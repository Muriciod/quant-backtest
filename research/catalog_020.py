"""Inventario reproducible de los originales y rangos continuos de 0.2.0."""

import csv
from datetime import date, datetime, timedelta
from io import BytesIO, TextIOWrapper
from itertools import product
from pathlib import Path
from zipfile import ZipFile

from quant_backtest.binance_vision import Archive, EPOCH, INTERVALS, SYMBOLS, midnight
from quant_backtest.data import parse_interval
from quant_backtest.datasets import Catalog, DatasetKey


START = date(2021, 1, 1)
HOLDOUT = date(2025, 1, 1)
END = date(2026, 1, 1)
DAY = timedelta(days=1)


def _inspect(archive: Archive, catalog: Catalog):
    archive.ensure_cached(catalog.root, catalog.fetch)
    payload, _, _ = archive.cached(catalog.root)
    unit = 1_000 if archive.timestamp_unit == "ms" else 1_000_000
    step = (parse_interval(archive.interval) // timedelta(seconds=1)) * unit
    expected = (midnight(archive.start) - EPOCH) // timedelta(seconds=1) * unit
    limit = (midnight(archive.end) - EPOCH) // timedelta(seconds=1) * unit

    def iso(timestamp: int) -> str:
        return (EPOCH + timedelta(microseconds=timestamp * (1_000_000 // unit))).isoformat()

    with ZipFile(BytesIO(payload)) as zipped, zipped.open(archive.filename.removesuffix(".zip") + ".csv") as stream:
        lines = csv.reader(TextIOWrapper(stream, encoding="utf-8"))
        for row in lines:
            opened, closed = int(row[0]), int(row[6])
            if opened != expected:
                if opened < expected:
                    raise ValueError(f"apertura duplicada o fuera de orden en {archive.filename}: {iso(opened)}")
                yield "missing_open", iso(expected), iso(opened)
            if closed != opened + step - 1:
                yield "irregular_close", iso(opened), iso(closed)
            expected = opened + step
    if expected < limit:
        yield "missing_open", iso(expected), iso(limit)


def write_csv(path: Path, rows: list[dict], headers: tuple[str, ...] | None = None) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=headers or tuple(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def prepare(catalog: Catalog, output: Path) -> tuple[date, date]:
    inventory = []
    anomalies = []
    excluded_from_study = set()
    for (symbol, pair), interval in product(SYMBOLS.items(), INTERVALS):
        excluded = set()
        for year, month in product(range(START.year, END.year), range(1, 13)):
            archive = Archive(pair, interval, date(year, month, 1), "monthly")
            for issue, start, observed in _inspect(archive, catalog):
                anomalies.append({"symbol": symbol, "interval": interval, "archive": archive.filename,
                                  "issue": issue, "timestamp_utc": start, "observed_utc": observed})
                first_bad_day = datetime.fromisoformat(start).date()
                excluded.add(first_bad_day)
                if issue == "missing_open":
                    last_bad_day = (datetime.fromisoformat(observed) - parse_interval(interval)).date()
                    excluded.update(first_bad_day + index * DAY for index in range((last_bad_day - first_bad_day).days + 1))
        if interval in {"1h", "4h"}:
            excluded_from_study.update(day for day in excluded if START <= day < HOLDOUT)
        cursor = START
        spans = []
        for boundary in sorted(excluded | {HOLDOUT, END}):
            if cursor < boundary:
                spans.append((cursor, boundary))
            cursor = boundary + DAY if boundary in excluded else boundary
        for first, last in spans:
            snapshot = catalog.download(DatasetKey(symbol, interval, first, last))
            catalog.verify(snapshot.path)
            inventory.append({"symbol": symbol, "interval": interval, "start_utc": first,
                              "end_utc_exclusive": last, "bars": snapshot.bars, "sha256": snapshot.sha256,
                              "dataset": snapshot.path.as_posix()})
    write_csv(output / "inventory.csv", inventory)
    write_csv(output / "archive_anomalies.csv", anomalies,
              ("symbol", "interval", "archive", "issue", "timestamp_utc", "observed_utc"))
    missing_days = sorted(excluded_from_study)
    starts = [START, *(missing + DAY for missing in missing_days)]
    stops = [*missing_days, HOLDOUT]
    first, end = max(zip(starts, stops, strict=True), key=lambda span: span[1] - span[0])
    return first, end
