import csv
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re


COLUMNS = {"timestamp", "open", "high", "low", "close", "volume"}
TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})"
)
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
CANDLE_VALUES = ("open", "high", "low", "close", "volume")
FLOW_VALUES = ("quote_asset_volume", "number_of_trades", "taker_buy_base_asset_volume",
               "taker_buy_quote_asset_volume")
SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


@dataclass(frozen=True, slots=True)
class Candle:
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    quote_asset_volume: Decimal | None = None
    number_of_trades: int | None = None
    taker_buy_base_asset_volume: Decimal | None = None
    taker_buy_quote_asset_volume: Decimal | None = None


@dataclass(frozen=True, slots=True)
class MarketData:
    symbol: str
    interval: timedelta
    candles: tuple[Candle, ...]
    sha256: str


def parse_interval(value: str) -> timedelta:
    match = re.fullmatch(r"([1-9][0-9]*)([smhdw])", value) if isinstance(value, str) else None
    if match is None:
        raise ValueError("intervalo inválido; usá un entero positivo seguido de s, m, h, d o w")
    amount, unit = match.groups()
    try:
        return timedelta(seconds=int(amount) * SECONDS[unit])
    except (ValueError, OverflowError) as exc:
        raise ValueError("intervalo fuera de rango") from exc


def _parse_timestamp(value: str) -> datetime:
    if not TIMESTAMP.fullmatch(value):
        raise ValueError("timestamp ISO 8601 inválido o sin zona explícita")
    try:
        if value[-6:-5] in {"+", "-"} and (int(value[-5:-3]) >= 24 or int(value[-2:]) >= 60):
            raise ValueError
        return datetime.fromisoformat(value).astimezone(UTC)
    except (ValueError, OverflowError) as exc:
        raise ValueError("timestamp o zona fuera de rango") from exc


def _number(value: str, column: str) -> Decimal:
    value = value.strip()
    if not NUMBER.fullmatch(value):
        raise ValueError(f"{column} faltante o inválido")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"{column} faltante o inválido") from exc
    if not number.is_finite() or number < 0 or (not column.endswith("volume") and number == 0):
        raise ValueError(f"{column} fuera de rango")
    return number


def parse_candle(timestamp: datetime, ohlcv: tuple[str, ...]) -> Candle:
    values = [_number(value, key) for key, value in zip(CANDLE_VALUES, ohlcv[:5], strict=True)]
    if len(ohlcv) > 5:
        quote, count, buy, taker_quote = ohlcv[5:]
        if not re.fullmatch(r"[0-9]+", count):
            raise ValueError("number_of_trades inválido")
        quote = _number(quote, FLOW_VALUES[0])
        buy = _number(buy, FLOW_VALUES[2])
        taker_quote = _number(taker_quote, FLOW_VALUES[3])
        volume = values[-1]
        if (buy > volume or taker_quote > quote or bool(volume) != bool(int(count))
                or bool(volume) != bool(quote)):
            raise ValueError("volúmenes agresores, totales o número de operaciones inconsistentes")
        values.extend([quote, int(count), buy, taker_quote])
    candle = Candle(timestamp, *values)
    if candle.low > min(candle.open, candle.close) or candle.high < max(candle.open, candle.close):
        raise ValueError("inconsistencia OHLC")
    return candle


def load_market(path: str | Path, symbol: str, interval: str, *, expected_sha256: str | None = None) -> MarketData:
    path = Path(path)
    delta = parse_interval(interval)
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("symbol debe identificar el activo")
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("El SHA-256 del histórico no coincide con el registro autorizado.")
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: codificación UTF-8 inválida en el byte {exc.start}") from exc
    reader = csv.reader(StringIO(content, newline=""), strict=True)
    candles = []
    seen = set()
    try:
        header = [name.strip().lower() for name in next(reader, [])]
        if len(header) != len(set(header)) or set(header) not in (COLUMNS, COLUMNS.union(FLOW_VALUES)):
            raise ValueError("encabezado inválido; se requieren Timestamp, Open, High, Low, Close y Volume")
        fields = CANDLE_VALUES + FLOW_VALUES if len(header) > len(COLUMNS) else CANDLE_VALUES
        for row in reader:
            if len(row) != len(header):
                raise ValueError("cantidad de columnas incorrecta")
            values = dict(zip(header, row, strict=True))
            timestamp = _parse_timestamp(values["timestamp"].strip())
            if timestamp in seen:
                raise ValueError("timestamp duplicado")
            if candles:
                elapsed = timestamp - candles[-1].timestamp
                if elapsed <= timedelta(0):
                    raise ValueError("orden cronológico inválido")
                if elapsed != delta:
                    raise ValueError(f"intervalo irregular: esperado {delta}, observado {elapsed}")
            candle = parse_candle(timestamp, tuple(values[key] for key in fields))
            candles.append(candle)
            seen.add(timestamp)
        if not candles:
            raise ValueError("el CSV no contiene velas")
        # El último cierre también tiene que ser representable.
        _ = candles[-1].timestamp + delta
    except (ValueError, csv.Error, OverflowError) as exc:
        raise ValueError(f"{path}, fila {max(1, reader.line_num)}: {exc}") from exc
    return MarketData(symbol, delta, tuple(candles), digest)
