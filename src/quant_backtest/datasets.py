from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from urllib.error import HTTPError

from .binance_vision import (
    Archive, Fetcher, INTERVALS, SYMBOLS, download_bytes, midnight, next_month, staging_directory,
)
from .data import MarketData, load_market, parse_candle, parse_interval


PROVIDER = "binance-spot-vision"
DEFAULT_ROOT = Path("market-data")
DAY = timedelta(days=1)


def parse_date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"fecha inválida {value!r}; usá AAAA-MM-DD") from exc
    if parsed.isoformat() != value:
        raise ValueError(f"fecha inválida {value!r}; usá AAAA-MM-DD")
    return parsed


@dataclass(frozen=True, slots=True)
class DatasetKey:
    symbol: str
    interval: str
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.symbol not in SYMBOLS or self.interval not in INTERVALS:
            raise ValueError("dataset Spot soportado: BTC/USDT o ETH/USDT; 15m, 1h, 4h o 1d")
        if not self.start < self.end:
            raise ValueError("el inicio debe ser anterior al fin exclusivo")

    def path(self, root: Path) -> Path:
        return root / "processed" / SYMBOLS[self.symbol] / self.interval / f"{self.start}_{self.end}"


@dataclass(frozen=True, slots=True)
class Snapshot:
    path: Path
    key: DatasetKey
    sha256: str
    manifest_sha256: str
    bars: int
    sources: tuple[dict, ...]

    @property
    def csv_path(self) -> Path:
        return self.path / "ohlcv.csv"


def read_snapshot(path: Path) -> Snapshot:
    manifest = (path / "manifest.json").read_bytes()
    try:
        record = json.loads(manifest)
        if record["schema"] != 1 or record["provider"] != PROVIDER:
            raise ValueError("esquema o proveedor incompatible")
        key = DatasetKey(record["symbol"], record["interval"], parse_date(record["start_utc"]), parse_date(record["end_utc_exclusive"]))
        expected = (key.end - key.start) // parse_interval(key.interval)
        if type(record["bars"]) is not int or record["bars"] != expected:
            raise ValueError("cobertura inválida")
        if not re.fullmatch("[0-9a-f]{64}", record["sha256"]):
            raise ValueError("SHA-256 inválido")
        if not isinstance(record["sources"], list) or not record["sources"] or not all(isinstance(item, dict) for item in record["sources"]):
            raise ValueError("procedencia inválida")
        return Snapshot(path, key, record["sha256"], sha256(manifest).hexdigest(), expected, tuple(record["sources"]))
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"manifiesto inválido en {path}: {exc}") from exc


def load_dataset(snapshot: Snapshot) -> MarketData:
    key = snapshot.key
    market = load_market(snapshot.csv_path, key.symbol, key.interval)
    if market.sha256 != snapshot.sha256:
        raise ValueError("SHA-256 del CSV procesado difiere del manifiesto")
    if (len(market.candles) != snapshot.bars or market.candles[0].timestamp != midnight(key.start)
            or market.candles[-1].timestamp + market.interval != midnight(key.end)):
        raise ValueError("la cobertura del CSV procesado difiere del manifiesto")
    return market


@dataclass(frozen=True, slots=True)
class SourceSlice:
    archive: Archive
    start: date
    end: date

    def metadata(self, zip_hash: str, checksum_hash: str) -> dict:
        return {
            "start_utc": self.start.isoformat(), "end_utc_exclusive": self.end.isoformat(),
            "frequency": self.archive.frequency, "archive_start_utc": self.archive.start.isoformat(),
            "url": self.archive.url, "checksum_url": self.archive.url + ".CHECKSUM",
            "zip_sha256": zip_hash, "checksum_sha256": checksum_hash,
            "timestamp_unit": self.archive.timestamp_unit,
        }


class Catalog:
    def __init__(self, root: Path = DEFAULT_ROOT, *, fetch: Fetcher = download_bytes) -> None:
        self.root = root
        self.fetch = fetch

    def download(self, key: DatasetKey) -> Snapshot:
        self._require_closed_days(key)
        path = key.path(self.root)
        if path.exists():
            return self._read_verified_csv(path, key)
        return self._publish(key, self._select_sources(key, key.start))

    def update(self, path: Path, end: date) -> Snapshot:
        prior = self.verify(path)
        if end <= prior.key.end:
            raise ValueError("el nuevo fin exclusivo debe ser posterior al del dataset existente")
        key = DatasetKey(prior.key.symbol, prior.key.interval, prior.key.start, end)
        self._require_closed_days(key)
        target = key.path(self.root)
        if target.exists():
            existing = self.verify(target)
            if existing.key != key or not existing.csv_path.read_bytes().startswith(prior.csv_path.read_bytes()):
                raise ValueError("el dataset destino tiene un prefijo distinto al original")
            return existing
        return self._publish(key, self._source_slices(prior) + self._select_sources(key, prior.key.end))

    def available(self) -> tuple[Snapshot, ...]:
        return tuple(read_snapshot(path.parent) for path in sorted(self.root.glob("processed/*/*/*/manifest.json")))

    def verify(self, path: Path) -> Snapshot:
        snapshot = self._read_verified_csv(path)
        rebuilt, sources = self._build_csv(snapshot.key, self._source_slices(snapshot))
        if sha256(rebuilt).hexdigest() != snapshot.sha256 or tuple(sources) != snapshot.sources:
            raise ValueError(f"el CSV o la procedencia difieren de los archivos originales: {path}")
        return snapshot

    @staticmethod
    def _require_closed_days(key: DatasetKey) -> None:
        if key.end > datetime.now(UTC).date():
            raise ValueError("el fin exclusivo debe corresponder a un rango de días UTC cerrado")

    @staticmethod
    def _read_verified_csv(path: Path, key: DatasetKey | None = None) -> Snapshot:
        snapshot = read_snapshot(path)
        if key is not None and snapshot.key != key:
            raise ValueError(f"el manifiesto y el rango solicitado difieren: {path}")
        if sha256(snapshot.csv_path.read_bytes()).hexdigest() != snapshot.sha256:
            raise ValueError(f"SHA-256 del CSV procesado inválido: {snapshot.csv_path}")
        return snapshot

    @staticmethod
    def _source_slices(snapshot: Snapshot) -> list[SourceSlice]:
        slices = []
        for source in snapshot.sources:
            try:
                frequency = source["frequency"]
                first = parse_date(source["archive_start_utc"])
                if frequency not in {"monthly", "daily"} or (frequency == "monthly" and first.day != 1):
                    raise ValueError("período de archivo inválido")
                archive = Archive(SYMBOLS[snapshot.key.symbol], snapshot.key.interval, first, frequency)
                slices.append(SourceSlice(archive, parse_date(source["start_utc"]), parse_date(source["end_utc_exclusive"])))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"procedencia inválida en {snapshot.path}: {exc}") from exc
        return slices

    def _select_sources(self, key: DatasetKey, start: date) -> list[SourceSlice]:
        pair = SYMBOLS[key.symbol]
        slices = []
        cursor = start
        while cursor < key.end:
            month = cursor.replace(day=1)
            month_end = next_month(month)
            stop = min(month_end, key.end)
            monthly = Archive(pair, key.interval, month, "monthly")
            daily = [Archive(pair, key.interval, cursor + day * DAY, "daily") for day in range((stop - cursor).days)]
            use_month = monthly.cache_path(self.root).exists() or (
                month_end <= datetime.now(UTC).date() and not any(item.cache_path(self.root).exists() for item in daily)
            )
            if use_month:
                try:
                    monthly.ensure_cached(self.root, self.fetch)
                except HTTPError as exc:
                    if exc.code != 404:
                        raise
                else:
                    slices.append(SourceSlice(monthly, cursor, stop))
                    cursor = stop
                    continue
            for archive in daily:
                try:
                    archive.ensure_cached(self.root, self.fetch)
                except HTTPError as exc:
                    if exc.code != 404:
                        raise
                    raise ValueError(f"archivo diario todavía no disponible: {archive.url}") from exc
                slices.append(SourceSlice(archive, archive.start, archive.end))
            cursor = stop
        return slices

    def _build_csv(self, key: DatasetKey, slices: list[SourceSlice]) -> tuple[bytes, list[dict]]:
        text = StringIO(newline="")
        writer = csv.writer(text, lineterminator="\n")
        writer.writerow(("Timestamp", "Open", "High", "Low", "Close", "Volume"))
        delta = parse_interval(key.interval)
        expected = midnight(key.start)
        metadata = []
        for source in slices:
            archive = source.archive
            if not archive.start <= source.start < source.end <= min(archive.end, key.end) or expected != midnight(source.start):
                raise ValueError(f"cobertura de procedencia inválida desde {expected.isoformat()}")
            payload, zip_hash, checksum_hash = archive.cached(self.root)
            stop = midnight(source.end)
            for opened, prices in archive.rows(payload, source.start, source.end):
                if opened != expected:
                    issue = "duplicado o desorden" if opened < expected else "hueco"
                    raise ValueError(f"{archive.filename}: {issue}, se esperaba {expected.isoformat()} y llegó {opened.isoformat()}")
                try:
                    parse_candle(opened, prices)
                except ValueError as exc:
                    raise ValueError(f"{archive.filename}, {opened.isoformat()}: {exc}") from exc
                writer.writerow((opened.isoformat(), *prices))
                expected += delta
            if expected != stop:
                raise ValueError(f"{archive.filename}: hueco a partir de {expected.isoformat()} hasta {stop.isoformat()}")
            metadata.append(source.metadata(zip_hash, checksum_hash))
        if expected != midnight(key.end):
            raise ValueError(f"hueco al final del dataset: {expected.isoformat()}")
        return text.getvalue().encode("utf-8"), metadata

    def _publish(self, key: DatasetKey, slices: list[SourceSlice]) -> Snapshot:
        csv_data, sources = self._build_csv(key, slices)
        digest = sha256(csv_data).hexdigest()
        record = {
            "schema": 1, "provider": PROVIDER, "symbol": key.symbol, "interval": key.interval,
            "start_utc": key.start.isoformat(), "end_utc_exclusive": key.end.isoformat(),
            "bars": (key.end - key.start) // parse_interval(key.interval), "sha256": digest, "sources": sources,
        }
        output = key.path(self.root)
        with staging_directory(output) as stage:
            (stage / "ohlcv.csv").write_bytes(csv_data)
            (stage / "manifest.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        snapshot = self._read_verified_csv(output, key)
        if snapshot.sha256 != digest or snapshot.sources != tuple(sources):
            raise ValueError(f"un proceso publicó una versión distinta del dataset: {output}")
        return snapshot
