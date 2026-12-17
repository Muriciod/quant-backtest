"""Proveedor sin red. Solo meses individuales de USD-M del período registrado."""
from calendar import monthrange
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, UTC
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from quant_backtest.data import MarketData, parse_candle
from ..config import digest
from ..journal import location, _safe
from .contract import ASSETS, HOUR, RECIPE, RECIPE_SHA
from .panel import Payment

SYNTHETIC_VERDICT = "bbdec25676ccf55f46c043946d93de66fe361a10"
KINDS = ("klines", "markPriceKlines", "fundingRate")
MAX_PAYLOAD = 512*1024
LIMITS = {"zip": MAX_PAYLOAD, "check": 4096, "rest": MAX_PAYLOAD}
EPOCH = datetime(1970,1,1,tzinfo=UTC)
MS = timedelta(milliseconds=1)
HEADER = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore"
RATES = "calc_time,funding_interval_hours,last_funding_rate"
TOLERANCE = Decimal(RECIPE["volume_tolerance_usdt"])


@dataclass(frozen=True)
class Month:
    asset: str
    kind: str
    period: str

    def __post_init__(self):
        if (self.asset not in ASSETS or self.kind not in KINDS or type(self.period) is not str
                or not re.fullmatch("202[12]-(0[1-9]|1[012])", self.period)):
            raise ValueError("Mes o contrato fuera del registro ASD-02.")

    @property
    def symbol(self):
        return self.asset+"USDT"

    @property
    def funding(self):
        return self.kind == "fundingRate"

    @property
    def start(self):
        return datetime.fromisoformat(self.period+"-01").replace(tzinfo=UTC)

    @property
    def ms(self):
        return (self.start-EPOCH)//MS

    @property
    def hours(self):
        return 24*monthrange(self.start.year, self.start.month)[1]

    @property
    def filename(self):
        return f"{self.symbol}-{'fundingRate' if self.funding else '1h'}-{self.period}.zip"

    @property
    def url(self):
        folder = "" if self.funding else "1h/"
        return f"https://data.binance.vision/data/futures/um/monthly/{self.kind}/{self.symbol}/{folder}{self.filename}"

    @property
    def api(self):
        interval = "" if self.funding else "&interval=1h"
        end = self.ms+self.hours*3600000-1
        return (f"https://fapi.binance.com/fapi/v1/{self.kind}?symbol={self.symbol}{interval}"
                f"&startTime={self.ms}&endTime={end}&limit=1000")


def catalog(design="full", assets=ASSETS):
    if design not in ("full", "short"):
        raise ValueError("Calendario histórico inválido.")
    for asset in assets:
        for year in ((2021,2022) if design == "full" else (2022,)):
            for month in range(1,13):
                for kind in KINDS:
                    yield Month(asset, kind, f"{year}-{month:02}")


def choose(valid):
    candidates = []
    for design in ("full","short"):
        assets = [asset for asset in ASSETS if all(m in valid for m in catalog(design, [asset]))]
        if set(RECIPE["required"]) <= set(assets):
            candidates.append((design,assets))
    return max(candidates, key=lambda x:len(x[1]), default=(None,[]))


def _ms(value):
    if type(value) not in (str,int) or not re.fullmatch("[0-9]{13}", str(value)):
        raise ValueError("La fecha debe estar en milisegundos.")
    return int(value)


def _parse(item, rows, api):
    step = 8 if item.funding else 1
    if type(rows) is not list or len(rows) != item.hours//step:
        raise ValueError("Mes incompleto o con filas adicionales.")
    # Antes de convertir precios o tasas, contrastar todos los relojes.
    start = item.ms
    for i, row in enumerate(rows):
        slot = start+i*step*3600000
        if item.funding:
            if api:
                if type(row) is not dict or row["symbol"] != item.symbol:
                    raise ValueError("Contrato incorrecto en financiación.")
                stamp = _ms(row["fundingTime"])
            else:
                if type(row) is not list or len(row) != 3 or row[1] != "8":
                    raise ValueError("Financiación fuera de la cadencia registrada.")
                stamp = _ms(row[0])
            if not 0 <= stamp-slot < RECIPE["payment_skew_ms"]:
                raise ValueError("Pago fuera de su intervalo UTC.")
        elif (type(row) is not list or len(row) != 12 or _ms(row[0]) != slot or _ms(row[6]) != slot+3599999):
            raise ValueError("Serie horaria incompleta, duplicada o mixta.")
    result = []
    for i, row in enumerate(rows):
        if item.funding:
            rate = Decimal(str(row["fundingRate"] if api else row[2]))
            value = row.get("markPrice") if api else None
            mark = Decimal(str(value)) if value not in (None,"") else None
            if (not rate.is_finite() or abs(rate) >= 1
                    or mark is not None and (not mark.is_finite() or mark <= 0)):
                raise ValueError("Tasa o marca de pago inválida.")
            at = EPOCH+_ms(row["fundingTime"] if api else row[0])*MS
            result.append(Payment(at,rate,mark))
        else:
            trade = item.kind == "klines"
            values = row[1:6]+row[7:11] if trade else row[1:6]
            bar = parse_candle(EPOCH+(start+i*3600000)*MS, tuple(map(str,values)))
            if trade and (bar.volume <= 0 or not bar.number_of_trades
                          or not bar.volume*bar.low-TOLERANCE <= bar.quote_asset_volume <= bar.volume*bar.high+TOLERANCE):
                raise ValueError("Hora sin actividad o nominal incompatible con OHLC.")
            result.append(bar)
    return result


def archive(item, payload, checksum):
    check = checksum.split()
    if (len(payload) > MAX_PAYLOAD or len(checksum) > LIMITS["check"] or len(check) != 2
            or check[0].lower() != sha256(payload).hexdigest().encode()
            or check[1].removeprefix(b"*") != item.filename.encode()):
        raise ValueError("CHECKSUM del proveedor inválido.")
    try:
        with ZipFile(BytesIO(payload)) as zipped:
            name = item.filename[:-3]+"csv"
            if zipped.namelist() != [name] or zipped.getinfo(name).file_size > 2*MAX_PAYLOAD:
                raise ValueError("Se exige un único CSV del mes autorizado.")
            raw = zipped.read(name)
        rows = list(csv.reader(StringIO(raw.decode("utf-8-sig"),newline=""),strict=True))
        if rows and rows[0] == (RATES if item.funding else HEADER).split(","):
            rows.pop(0)
        return _parse(item, rows, False)
    except (BadZipFile, csv.Error, InvalidOperation, KeyError, IndexError, RuntimeError, OverflowError) as exc:
        raise ValueError("ZIP de futuros defectuoso.") from exc


def rest(item, payload):
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("Respuesta mensual demasiado grande.")
    try:
        return _parse(item, json.loads(payload, parse_float=str), True)
    except (InvalidOperation, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Respuesta REST de futuros inválida.") from exc


def combine(item, zipped, page):
    if zipped is None and page is None:
        raise ValueError("No hay un mes íntegro verificable.")
    if zipped is not None and page is not None:
        if not item.funding or any((a.at,a.rate) != (b.at,b.rate) for a,b in zip(zipped,page,strict=True)):
            raise ValueError("Discrepancia de fuentes válidas.")
    return page if page is not None else zipped


def record(item, payload, checksum, api, local):
    info = dict(asset=item.asset, kind=item.kind, period=item.period)
    if payload is not None:
        info["archive"] = dict(url=item.url, local=local, sha256=sha256(payload).hexdigest(),
                               check_sha256=sha256(checksum).hexdigest(), bytes=len(payload))
    if api is not None:
        info["rest"] = dict(url=item.api,sha256=sha256(api).hexdigest(),bytes=len(api))
    return info


def data_root():
    return Path.home()/"QuantBacktest"/"ASD-02"/"data"


MISSING = "Faltan originales verificados de ASD-02 o cambió el manifiesto. Consultá el informe guardado."


def available(pinned):
    """Indicación rápida de presencia. Cada trabajador verifica todos los bytes antes del ajuste."""
    try:
        root = data_root()
        entries = manifest(root,pinned)
        for item, entry in entries.items():
            name = item.kind+"-"+item.filename
            if "archive" in entry:
                if (_safe(root/name).stat().st_size != entry["archive"]["bytes"]
                        or not _safe(root/(name+".CHECKSUM")).is_file()):
                    return False
            if "rest" in entry and _safe(root/(name+".rest.json")).stat().st_size != entry["rest"]["bytes"]:
                return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _root(root):
    if any(p.casefold() in ("oi-01","l2i-01") or re.fullmatch("20[2-9][0-9]", p) and int(p) >= 2023
           for p in root.parts):
        raise ValueError("Ubicación histórica no permitida.")
    return location(root)


def cache_file(root, item, part):
    if type(item) is not Month or part not in LIMITS:
        raise ValueError("Componente mensual desconocido.")
    name = item.kind+"-"+item.filename
    suffix = {"zip":"", "check":".CHECKSUM", "rest":".rest.json"}[part]
    return _safe(_root(root)/(name+suffix))


def _bytes(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit+1)
    if not 0 < len(data) <= limit:
        raise ValueError("Tamaño de entrada fuera del presupuesto.")
    return data


def load_month(root, item, entry):
    def read(part):
        return _bytes(cache_file(root,item,part),LIMITS[part])
    data = checksum = api = None
    if "archive" in entry:
        data,checksum = read("zip"),read("check")
    if "rest" in entry:
        api = read("rest")
    if record(item,data,checksum,api,entry.get("archive",{}).get("local",False)) != entry:
        raise ValueError("Los originales cambiaron respecto del registro ASD-02.")
    # Analizar exactamente los mismos bytes que se contrastaron con la huella.
    return combine(item, archive(item,data,checksum) if data else None, rest(item,api) if api else None)


def manifest(root, pinned):
    raw = _bytes(_safe(_root(root)/"manifest.json"),2*MAX_PAYLOAD)
    if sha256(raw).hexdigest() != pinned["sha256"]:
        raise ValueError("Cambió el manifiesto de ASD-02.")
    data = json.loads(raw)
    expected = list(catalog(pinned["design"],pinned["assets"]))
    if (not isinstance(data,dict) or set(data) != {"recipe","design","assets","records"}
            or data["recipe"] != RECIPE_SHA or data["design"] != pinned["design"]
            or data["assets"] != pinned["assets"] or len(data["records"]) != len(expected)
            or any((e["asset"],e["kind"],e["period"]) != (m.asset,m.kind,m.period)
                   for m,e in zip(expected,data["records"],strict=True))):
        raise ValueError("Contenido no autorizado en el manifiesto.")
    return dict(zip(expected,data["records"],strict=True))


def history(root, pinned):
    entries = manifest(root,pinned)
    for asset in pinned["assets"]:
        bars,marks,payments = [],[],{}
        records = []
        for item in catalog(pinned["design"],[asset]):
            entry = entries[item]
            values = load_month(root,item,entry)
            records.append(entry)
            if item.funding:
                for payment in values:
                    payments[len(payments)*8] = payment
            elif item.kind == "klines":
                bars.extend(values)
            else:
                marks.extend(values)
        yield MarketData(asset+"USDT",HOUR,tuple(bars),digest(records)),tuple(marks),payments
