from collections.abc import Callable, Iterator
from contextlib import contextmanager
import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from http.client import IncompleteRead
from io import BytesIO, TextIOWrapper
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

from .data import parse_interval


ORIGIN = "https://data.binance.vision/data/spot"
SYMBOLS = {"BTC/USDT": "BTCUSDT", "ETH/USDT": "ETHUSDT"}
INTERVALS = ("15m", "1h", "4h", "1d")
TRANSIENT_CODES = {408, 429, 500, 502, 503, 504}
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
UNIT_CHANGE = date(2025, 1, 1)
Fetcher = Callable[[str], bytes]


def midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, UTC)


def next_month(day: date) -> date:
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1)


def download_bytes(url: str) -> bytes:
    for attempt in range(3):
        delay = 2 ** attempt
        try:
            request = Request(url, headers={"User-Agent": "Quant-Backtest/0.2 (public historical data)"})
            with urlopen(request, timeout=25) as response:
                return response.read()
        except HTTPError as exc:
            if exc.code not in TRANSIENT_CODES or attempt == 2:
                raise
            retry_after = exc.headers.get("Retry-After", "")
            if retry_after.isdecimal():
                delay = int(retry_after)
                if delay > 60:
                    raise
        except (URLError, ConnectionError, TimeoutError, IncompleteRead) as exc:
            if attempt == 2:
                raise OSError(f"falló la descarga después de 3 intentos: {url}: {exc}") from exc
        sleep(delay)
    raise AssertionError("reintentos agotados")


@contextmanager
def staging_directory(target: Path, *, temporary_parent: Path | None = None) -> Iterator[Path]:
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=temporary_parent or target.parent, prefix=".") as temporary:
        stage = Path(temporary)
        yield stage
        try:
            stage.rename(target)
        except OSError:
            if not target.is_dir():
                raise


@dataclass(frozen=True, slots=True)
class Archive:
    pair: str
    interval: str
    start: date
    frequency: str

    @property
    def end(self) -> date:
        return next_month(self.start) if self.frequency == "monthly" else self.start + timedelta(days=1)

    @property
    def period(self) -> str:
        return self.start.isoformat()[:7] if self.frequency == "monthly" else self.start.isoformat()

    @property
    def filename(self) -> str:
        return f"{self.pair}-{self.interval}-{self.period}.zip"

    @property
    def url(self) -> str:
        return f"{ORIGIN}/{self.frequency}/klines/{self.pair}/{self.interval}/{self.filename}"

    @property
    def timestamp_unit(self) -> str:
        return "us" if self.start >= UNIT_CHANGE else "ms"

    def cache_path(self, root: Path) -> Path:
        return root / "raw" / "binance-spot" / self.frequency / self.pair / self.interval / self.period

    def _checked_digests(self, payload: bytes, checksum: bytes) -> tuple[str, str]:
        parts = checksum.split()
        if (len(parts) != 2 or not re.fullmatch(rb"[0-9a-fA-F]{64}", parts[0])
                or parts[1].removeprefix(b"*") != self.filename.encode("ascii")):
            raise ValueError(f"CHECKSUM oficial inválido: {self.url}")
        actual = sha256(payload).hexdigest()
        if actual != parts[0].decode("ascii").lower():
            raise ValueError(f"SHA-256 del ZIP no coincide con CHECKSUM: {self.url}")
        return actual, sha256(checksum).hexdigest()

    def cached(self, root: Path) -> tuple[bytes, str, str]:
        path = self.cache_path(root)
        payload = (path / self.filename).read_bytes()
        checksum = (path / f"{self.filename}.CHECKSUM").read_bytes()
        archive_hash, checksum_hash = self._checked_digests(payload, checksum)
        return payload, archive_hash, checksum_hash

    def ensure_cached(self, root: Path, fetch: Fetcher) -> None:
        path = self.cache_path(root)
        if not path.exists():
            checksum = fetch(self.url + ".CHECKSUM")
            payload = fetch(self.url)
            self._checked_digests(payload, checksum)
            # Mantiene el ZIP temporal cerca y acorta la ruta en Windows.
            with staging_directory(path, temporary_parent=path.parents[3]) as stage:
                (stage / self.filename).write_bytes(payload)
                (stage / f"{self.filename}.CHECKSUM").write_bytes(checksum)
        self.cached(root)

    def rows(self, payload: bytes, start: date, end: date, *, include_flow: bool = False) -> Iterator[tuple[datetime, tuple[str, ...]]]:
        units_per_second = 1_000_000 if self.timestamp_unit == "us" else 1_000
        digits = 16 if self.timestamp_unit == "us" else 13
        step = int(parse_interval(self.interval).total_seconds()) * units_per_second
        first = (midnight(self.start) - EPOCH) // timedelta(seconds=1) * units_per_second
        limit = (midnight(self.end) - EPOCH) // timedelta(seconds=1) * units_per_second
        lower = (midnight(start) - EPOCH) // timedelta(seconds=1) * units_per_second
        upper = (midnight(end) - EPOCH) // timedelta(seconds=1) * units_per_second
        csv_name = self.filename.removesuffix(".zip") + ".csv"
        try:
            with ZipFile(BytesIO(payload)) as zipped:
                if zipped.namelist() != [csv_name]:
                    raise ValueError("el ZIP debe contener únicamente el CSV esperado")
                with zipped.open(csv_name) as stream, TextIOWrapper(stream, encoding="utf-8", newline="") as text:
                    for line, row in enumerate(csv.reader(text, strict=True), 1):
                        if len(row) != 12:
                            raise ValueError(f"fila {line}: se esperaban 12 columnas de Binance")
                        if not re.fullmatch(rf"[0-9]{{{digits}}}", row[0]):
                            raise ValueError(f"fila {line}: unidad de timestamp inválida, se esperaba {self.timestamp_unit}")
                        opened = int(row[0])
                        if not first <= opened < limit:
                            raise ValueError(f"fila {line}: apertura fuera del período")
                        if not lower <= opened < upper:
                            continue
                        if opened % step:
                            raise ValueError(f"fila {line}: apertura desalineada para {self.interval}")
                        if not re.fullmatch(rf"[0-9]{{{digits}}}", row[6]):
                            raise ValueError(f"fila {line}: unidad de cierre inválida, se esperaba {self.timestamp_unit}")
                        closed = int(row[6])
                        if closed != opened + step - 1 or closed >= limit:
                            raise ValueError(f"fila {line}: cierre incorrecto o vela incompleta")
                        values = row[1:6] + row[7:11] if include_flow else row[1:6]
                        yield EPOCH + timedelta(microseconds=opened * (1_000_000 // units_per_second)), tuple(values)
        except (ValueError, csv.Error, BadZipFile) as exc:
            raise ValueError(f"{self.filename}: {exc}") from exc
