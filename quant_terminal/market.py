"""Consulta local de perpetuos USDⓈ-M. La terminal solo acepta las fuentes registradas."""
from bisect import bisect_left
from calendar import monthrange
from collections import deque
import csv
from datetime import UTC, datetime
from functools import lru_cache
import gzip
from hashlib import sha256
from io import BytesIO, StringIO, TextIOWrapper
from itertools import groupby
import json
import math
import os
from pathlib import Path
import stat
from typing import NamedTuple
from zipfile import ZipFile

_ASSETS = ("BTC", "ETH", "NEAR", "AVAX", "LINK")
_MINUTE = 60_000
_HOUR = 60 * _MINUTE
_DAY = 24 * _HOUR
_STEPS = {"1m": _MINUTE, "5m": 5*_MINUTE, "15m": 15*_MINUTE,
          "1h": _HOUR, "4h": 4*_HOUR, "1d": _DAY}
_START, _STOP = 1_672_531_200_000, 1_735_689_600_000  # UTC [2023, 2025)
_GAP = 1_699_574_400_000  # BTC · 10 nov 2023
_REPAIR = _GAP + 4*_DAY
_HOURLY, _MINUTES, _OI = "um-hourly", "um-minute", "um-oi"
_PATH = {
    _HOURLY: "results/carry-0.13.0/market.csv.gz",
    _MINUTES: "results/ofa-preflight-0.15.0/inventory.csv",
    _OI: "results/oi-0.22.0/inventory.csv",
}
_SHA = {
    _HOURLY: "ea15199078c1c017bbf64fceb5e129d26ebcf2293968f861df677b61fa42befc",
    _MINUTES: "5617edcbc99fb28913362f971b8367c88eb92b6334887f9aac3496e2d4de390e",
    _OI: "2981c08022196248be61d558ff9523c3b1681d9e26d3039395e458f74638c68e",
}
_INFO = {
    _HOURLY: dict(label="Perpetuos · horario", intervals=["1h", "4h", "1d"],
                  source="Binance USDⓈ-M · panel 0.13.0", coverage="17.544 h por activo",
                  missing="Sin volumen por lado agresor."),
    _MINUTES: dict(label="Perpetuos · minutos", intervals=["1m", "5m", "15m"],
                   source="Binance USDⓈ-M · velas y correcciones 0.15.0",
                   coverage="459 sesiones UTC · REST validado el 14 nov 2023 salvo BTC",
                   missing="BTC sin sesión el 10 nov 2023. Sin interpolación."),
    _OI: dict(label="Interés abierto · cantidad", intervals=["5m"],
              source="Binance USDⓈ-M · métricas diarias 0.22.0",
              coverage="3.654 ZIP · 1.051.120 observaciones válidas en origen",
              missing="Huecos, incluido NEAR el 18 dic 2023. Publicación sin confirmar."),
}
_KLINE = ("open_time,open,high,low,close,volume,close_time,quote_volume,count,"
          "taker_buy_volume,taker_buy_quote_volume,ignore")
_METRICS = ("create_time,symbol,sum_open_interest,sum_open_interest_value,"
            "count_toptrader_long_short_ratio,sum_toptrader_long_short_ratio,"
            "count_long_short_ratio,sum_taker_long_short_vol_ratio")


def _dates(dataset):
    return ("2023-11-01", "2024-01-31") if dataset == _MINUTES else ("2023-01-01", "2024-12-31")


def _midnight(day, dataset):
    start, end = _dates(dataset)
    if type(day) is not str or len(day) != 10 or not start <= day <= end:
        raise ValueError(f"Fuera de cobertura ({start} a {end} UTC). 2025 reservado.")
    try:
        stamp = datetime.fromisoformat(day)
        if stamp.date().isoformat() != day:
            raise ValueError
    except ValueError:
        raise ValueError("Fecha UTC inválida. Usá AAAA-MM-DD.") from None
    return int(stamp.replace(tzinfo=UTC).timestamp()) * 1000


def _safe(path):
    path = path.absolute()
    if path.anchor.startswith("\\\\") or ".." in path.parts:
        raise ValueError("Se requiere una ruta local directa.")
    # Rechazar también las uniones de directorios en Windows, antes de seguirlas.
    for part in reversed((path, *path.parents[:-1])):
        info = part.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_reparse_tag", None) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1)):
            raise ValueError("No se admiten enlaces ni redirecciones.")
    return path


class _File(NamedTuple):
    name: str
    digest: str
    size: int
    usable: int = 0

    def payload(self, path):
        # Hash y análisis de los mismos bytes. El archivo más grande mide 9,72 MB.
        if not 0 < self.size <= 10_000_000 or not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError(f"Tamaño fuera del límite · {self.name}")
        with path.open("rb") as stream:
            raw = stream.read(self.size+1)
        if len(raw) != self.size or sha256(raw).hexdigest() != self.digest:
            raise ValueError(f"Falló SHA-256 · {self.name}")
        return raw


def _source(root, dataset):
    path = _safe(root / _PATH[dataset])
    return _File(path.name, _SHA[dataset], path.stat().st_size).payload(path)


@lru_cache(maxsize=2)
def _catalog(dataset, raw):
    # Los nombres se forman con el contrato y el calendario, sin seguir URLs del CSV.
    files = {}
    for row in csv.DictReader(StringIO(raw.decode("utf-8"))):
        symbol = row["symbol"]
        asset = symbol.removesuffix("USDT")
        if asset not in _ASSETS or symbol != asset+"USDT":
            raise ValueError("Contrato ajeno al inventario.")
        if dataset == _OI:
            day = row["day"]
            _midnight(day, dataset)
            if row["listed"] != "True":
                continue
            name = f"{symbol}-metrics-{day}.zip"
        elif row["kind"] == "1m":
            month = row["date"]
            _midnight(month+"-01", dataset)
            name = f"{symbol}-1m-{month}.zip"
        elif row["kind"] == "rest" and asset != "BTC" and row["date"] == "2023-11-14":
            prefix = f"{symbol}-2023-11-14-"
            name = prefix + ("720.json" if prefix+"0.json" in files else "0.json")
        else:
            continue
        if name in files:
            raise ValueError("Inventario duplicado.")
        files[name] = _File(name, row["sha256"], int(row.get("json_bytes") or row["zip_bytes"]),
                            int(row.get("usable", 0)))
    return files


def _folders(root, local, dataset):
    if local is None:
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "QuantBacktest"
    raw = root / "market-data/raw"
    if dataset == _MINUTES:
        return (_safe(local / "um-0150"),)
    folders = []
    for folder in (local / "oi-0220", local / "um-0150", raw / "micro-0140",
                   raw / "um-0100/metrics", raw / "um-0110/metrics"):
        try:
            folders.append(_safe(folder))
        except FileNotFoundError:
            continue
    return folders


def _find(folders, name):
    for folder in folders:
        path = folder / name
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError("Se requiere un archivo local sin enlaces.")
            return path
        except FileNotFoundError:
            continue
    return None


def _status(root, local, dataset, check):
    start, end = _dates(dataset)
    info = dict(_INFO[dataset], id=dataset, path=_PATH[dataset], assets=list(_ASSETS),
                start=start, end=end, verified=None, bytes=None, available=False)
    try:
        if dataset == _HOURLY:
            size = len(_source(root, dataset))
            found = total = 1
        else:
            files = _catalog(dataset, _source(root, dataset))
            folders = _folders(root, local, dataset)
            size = found = 0
            total = len(files)
            for item in files.values():
                path = _find(folders, item.name)
                if path is None:
                    continue
                if path.stat().st_size != item.size:
                    raise ValueError(f"Tamaño incorrecto · {item.name}")
                if check:
                    item.payload(path)
                size += item.size
                found += 1
            info["coverage"] += f" · {found}/{total} archivos locales"
        if not found or check and found != total:
            raise ValueError(f"Faltan archivos locales ({found}/{total} disponibles).")
        quality = "Sin verificar" if found == total else "Cobertura local parcial"
        info.update(available=True, bytes=size, quality=quality)
        if check or dataset == _HOURLY:
            info.update(verified=datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
                        quality="SHA-256 verificado")
    except (ValueError, OSError) as exc:
        reason = "Fuente local ausente o inaccesible." if isinstance(exc, OSError) else str(exc)
        if check:
            raise ValueError(reason) from exc
        info.update(quality="No disponible", missing=reason+" "+info["missing"])
    return info


def inventory(root: Path, *, local: Path | None = None) -> list[dict]:
    return [_status(root, local, dataset, False) for dataset in _PATH]


def verify(root: Path, dataset_id: str, *, local: Path | None = None) -> dict:
    if type(dataset_id) is not str or dataset_id not in _PATH:
        raise ValueError("Fuente desconocida.")
    return _status(root, local, dataset_id, True)


class _Candle(NamedTuple):
    t: int
    o: float
    h: float
    l: float
    c: float
    v: float
    quote: float
    delta: float | None


def _candle(t, prices, quote, buy=None):
    o, h, low, c, v = map(float, prices)
    q = float(quote)
    if not (0 < low <= min(o, c) <= max(o, c) <= h and 0 < v and 0 < q
            and all(map(math.isfinite, (o, h, low, c, v, q)))):
        raise ValueError("Precio o volumen inválido.")
    if buy is not None and not 0 <= buy <= v:
        raise ValueError("Volumen de compra inválido.")
    return _Candle(t, o, h, low, c, v, q, None if buy is None else 2*buy-v)


def _time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo != UTC or stamp.microsecond % 1000:
        raise ValueError("Se requiere hora UTC con precisión de milisegundos.")
    t = round(stamp.timestamp()*1000)
    if not _START <= t < _STOP:
        raise ValueError("Registro fuera del período autorizado. 2025 reservado.")
    return t


def _read_hourly(raw, *, overview=False):
    prices = {asset: deque(maxlen=48) if overview else [] for asset in _ASSETS}
    payments = {asset: [] for asset in _ASSETS}
    with gzip.open(BytesIO(raw), "rt", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            asset = row["symbol"].removesuffix("USDT")
            t = _time(row["time"])
            if asset not in prices or row["symbol"] != asset+"USDT" or t % _HOUR:
                raise ValueError("Contrato u hora inválidos.")
            bars = prices[asset]
            if bars and bars[-1].t+_HOUR != t:
                raise ValueError("Reloj horario discontinuo.")
            ohlcv = (row["perp_"+k] for k in ("open", "high", "low", "close", "volume"))
            bars.append(_candle(t, ohlcv, row["perp_quote"]))
            if row["paid_at"] or row["rate"]:
                paid, rate = _time(row["paid_at"]), float(row["rate"])
                if not t <= paid < t+_HOUR or not math.isfinite(rate):
                    raise ValueError("Pago de financiación inválido.")
                if not overview:
                    payments[asset].append((paid, rate))
    if not all(prices.values()):
        raise ValueError("Panel horario incompleto.")
    return prices, payments


@lru_cache(maxsize=1)
def _panel(raw):
    return _read_hourly(raw)


def latest(root: Path, *, local: Path | None = None) -> dict:
    """Últimas 48 horas archivadas por símbolo, sin calcular rendimientos."""
    try:
        prices, _ = _read_hourly(_source(root, _HOURLY), overview=True)
    except OSError as exc:
        raise ValueError("Panel horario ausente o inaccesible.") from exc
    return {asset: dict(t=bars[-1].t, price=bars[-1].c, closes=[b.c for b in bars])
            for asset, bars in prices.items()}


def _rows(name, data, header):
    with ZipFile(BytesIO(data)) as archive:
        entry, = archive.infolist()
        if entry.filename != name.removesuffix(".zip")+".csv":
            raise ValueError("Nombre de CSV incorrecto.")
        with archive.open(entry) as stream:
            rows = csv.reader(TextIOWrapper(stream, encoding="utf-8"))
            if next(rows, None) != header.split(","):
                raise ValueError("Columnas de mercado incorrectas.")
            yield from rows


def _minute_input(root, local, asset):
    files = _catalog(_MINUTES, _source(root, _MINUTES))
    folder, = _folders(root, local, _MINUTES)
    return tuple((name, item.payload(folder / name)) for name, item in files.items()
                 if name.startswith(asset+"USDT-"))


def _minutes(asset, sources):
    rest = [row for name, data in sources if name.endswith(".json") for row in json.loads(data)]
    if rest and len(rest) != 1440:
        raise ValueError("Reparación de minutos incompleta.")
    previous = None
    for name, data in sources:
        if not name.endswith(".zip"):
            continue
        month = name[-11:-4]
        start = _midnight(month+"-01", _MINUTES)
        stop = start + monthrange(int(month[:4]), int(month[5:]))[1]*_DAY
        for row in _rows(name, data, _KLINE):
            t = int(row[0])
            if not start <= t < stop or t % _MINUTE or int(row[6]) != t+_MINUTE-1:
                raise ValueError("Reloj de minutos inválido o reservado (2025).")
            if previous is not None and previous+_MINUTE != t:
                raise ValueError("Minutos ausentes o duplicados.")
            previous = t
            if asset == "BTC" and _GAP <= t < _GAP+_DAY:
                continue
            if asset != "BTC" and _REPAIR <= t < _REPAIR+_DAY:
                if not rest:
                    raise ValueError("Falta la reparación de minutos del 14 nov 2023.")
                row = rest[(t-_REPAIR)//_MINUTE]
                if int(row[0]) != t or int(row[6]) != t+_MINUTE-1:
                    raise ValueError("Reparación de minutos desalineada.")
            yield _candle(t, row[1:6], row[7], float(row[9]))


class _Point(NamedTuple):
    t: int
    o: float
    h: float
    l: float
    c: float
    v: float
    ema: float | None
    vwap: float
    delta: float | None
    cvd: float | None
    gap: bool


@lru_cache(maxsize=1)
def _series(asset, step, source):
    # La semilla y los acumulados pertenecen al historial, no a la ventana de pantalla.
    hourly = step >= _HOUR
    base = _HOUR if hourly else _MINUTE
    rows = _panel(source)[0][asset] if hourly else _minutes(asset, source)
    points = []
    for t, group in groupby(rows, key=lambda r: r.t//step*step):
        bars = list(group)
        if len(bars) != step//base or bars[0].t != t:
            raise ValueError("No se puede agregar una vela parcial.")
        gap = bool(points and points[-1].t+step != t)
        if not points or gap:
            ema = bars[-1].c
            count = 0
        if not points or gap or t % _DAY == 0:
            volume = quote = cvd = 0.0
        count += 1
        ema += 2*(bars[-1].c-ema)/21
        v = math.fsum(b.v for b in bars)
        volume += v
        quote += math.fsum(b.quote for b in bars)
        delta = None if hourly else round(math.fsum(b.delta for b in bars), 8)
        if delta is not None:
            cvd = round(cvd+delta, 8)
        points.append(_Point(t, bars[0].o, max(b.h for b in bars), min(b.l for b in bars),
                             bars[-1].c, v, ema if count >= 20 else None, quote/volume,
                             delta, None if hourly else cvd, gap))
    return points


@lru_cache(maxsize=64)
def _oi_day(asset, day, item, raw):
    # Solo cantidad abierta observada. El nominal sirve para descartar registros inválidos.
    quantities = {}
    for row in _rows(item.name, raw, _METRICS):
        if len(row) != 8 or row[1] != asset+"USDT" or row[0][:10] != day:
            raise ValueError("Contrato o fecha de interés abierto inválidos.")
        t = _time(row[0]+"+00:00")
        if t % (5*_MINUTE):
            continue
        try:
            q, nominal = map(float, row[2:4])
        except ValueError:
            q = nominal = 0
        valid = t not in quantities and 0 < q < math.inf and 0 < nominal < math.inf
        quantities[t] = q if valid else None
    if sum(v is not None for v in quantities.values()) != item.usable:
        raise ValueError("El interés abierto no concuerda con el inventario registrado.")
    return quantities


def _interest(root, local, asset, bars, step):
    try:
        files = _catalog(_OI, _source(root, _OI))
    except FileNotFoundError:
        return {}
    folders = _folders(root, local, _OI)
    result = {}
    observations = (b.t+step-30*_MINUTE for b in bars)
    for day_start, ticks in groupby(observations, key=lambda t: t//_DAY*_DAY):
        day = datetime.fromtimestamp(day_start/1000, UTC).date().isoformat()
        item = files.get(f"{asset}USDT-metrics-{day}.zip")
        if item is None:
            continue
        path = _find(folders, item.name)
        if path:
            grid = _oi_day(asset, day, item, item.payload(path))
            result.update((t, grid[t]) for t in ticks if grid.get(t) is not None)
    return result


def _notes(hourly, causal, has_oi, has_funding):
    flow = ("El panel horario no separa el volumen por lado agresor." if hourly
            else "Compras agresoras menos ventas agresoras en unidades base · velas 0.15.0.")
    oi = ("Cantidad abierta, sin interpolar · métrica 0.22.0 tomada 30 min antes del cierre. "
          "Demora supuesta. Publicación sin verificar." if has_oi
          else "Sin observaciones válidas de interés abierto para esta ventana.")
    if causal:
        oi = "Oculto en replay. No hay constancia del instante de publicación."
    return dict(ema="EMA 20 al cierre, desde el primer cierre. Requiere 20 velas consecutivas.",
                vwap="Volumen cotizado / volumen base acumulados desde las 00:00 UTC.",
                v="Volumen negociado en unidades del activo base.",
                delta=flow, cvd=flow if hourly else "Delta acumulado desde las 00:00 UTC.",
                funding=("Última tasa firmada pagada dentro de cada vela · panel 0.13.0."
                         if has_funding else "Sin panel horario para verificar las tasas pagadas."),
                oi=oi, gap="BTC sin minutos el 10 nov 2023. EMA reiniciada tras el hueco."
                if not hourly else "Velas horarias consecutivas.")


def read(root: Path, asset: str, interval: str, date: str, limit: int = 400,
         causal: bool = False, *, timestamp_ms: int | None = None,
         local: Path | None = None) -> dict:
    """La apertura UTC identifica la vela ya cerrada. El replay termina en la seleccionada."""
    if type(asset) is not str or asset not in _ASSETS:
        raise ValueError("Activo no disponible.")
    if type(interval) is not str or interval not in _STEPS:
        raise ValueError("Intervalo no disponible.")
    if type(limit) is not int or not 1 <= limit <= 2000 or type(causal) is not bool:
        raise ValueError("Ventana inválida. Elegí entre 1 y 2.000 velas.")
    step = _STEPS[interval]
    hourly = step >= _HOUR
    dataset = _HOURLY if hourly else _MINUTES
    start, end = _dates(dataset)
    target = _midnight(date, dataset)
    if timestamp_ms is not None:
        target = timestamp_ms
        if (type(target) is not int or target % step
                or not _midnight(start, dataset) <= target < _midnight(end, dataset)+_DAY):
            raise ValueError("Apertura UTC inválida o fuera de cobertura. 2025 reservado.")
    if not hourly and asset == "BTC" and _GAP <= target < _GAP+_DAY:
        raise ValueError("BTC sin sesión de minutos el 10 nov 2023. No se interpolan huecos.")

    try:
        panel = _source(root, _HOURLY)
    except FileNotFoundError:
        panel = None
    except OSError as exc:
        raise ValueError("Panel horario inaccesible.") from exc
    if hourly and not panel:
        raise ValueError("Falta el panel horario de 0.13.0.")
    try:
        source = panel if hourly else _minute_input(root, local, asset)
        series = _series(asset, step, source)
        index = bisect_left(series, target, key=lambda b: b.t)
        if index == len(series) or series[index].t != target:
            raise ValueError("Sin vela completa en esa apertura.")
        stop = index+1 if causal else min(len(series), max(limit, index+limit-limit//2))
        first = max(0, stop-limit)
        visible = series[first:stop]
        oi = {} if causal else _interest(root, local, asset, visible, step)
        payments = _panel(panel)[1][asset] if panel else ()
    except OSError as exc:
        raise ValueError("Faltan archivos de mercado o no se pueden abrir.") from exc

    funding = {paid//step*step: (paid, rate) for paid, rate in payments
               if visible[0].t <= paid < visible[-1].t+step}
    bars = []
    for point in visible:
        paid, rate = funding.get(point.t, (None, None))
        observed = point.t+step-30*_MINUTE
        quantity = oi.get(observed)
        bars.append(dict(point._asdict(), funding=rate, paid_at=paid, oi=quantity,
                         oi_at=observed if quantity is not None else None))
    return dict(bars=bars, index=index-first, source=_INFO[dataset]["source"],
                notes=_notes(hourly, causal, any(b["oi"] is not None for b in bars), bool(panel)),
                asset=asset, interval=interval, step_ms=step, start=start, end=end,
                previous_ms=series[index-1].t if index else None,
                next_ms=series[index+1].t if index+1 < len(series) else None)
