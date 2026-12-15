"""Datos de los dos paneles piloto. No ejecuta ni entrega el HTML de origen."""
from base64 import b64decode
from bisect import bisect_left
from datetime import UTC, datetime
from functools import lru_cache
import gzip
from hashlib import sha256
from io import BytesIO
import json
from math import isfinite
from pathlib import Path


_DAYS = ("2024-02-03", "2024-02-06")
_ASSETS = ("BTC", "ETH", "NEAR", "AVAX", "LINK")
_STEPS = {"BTC": 2, "ETH": .1}
_WIDTHS = (1, 5, 15)
_BOOK_DAY = "2024-06-01"
_FILES = {
    "footprint": "docs/flujo-0.14.0.html",
    "book": "L2-0170/0.17.0/liquidez.html",
}
_SHA256 = {
    "footprint": "4ce7eb0c22ff4849a6ef5e3f26f33c25a3aea732e300a8ba4d8428f185afe7d4",
    "book": "f0f76dc968ec5112c809e42c9e819f571eb2ead3137081507e1a8bab4414193d",
}
_BAR_FIELDS = ("minute", "open", "high", "low", "close", "volume", "buy", "sell",
               "delta", "cvd", "poc", "oi", "oi_time", "available", "post_spread_bp", "delay_ms")


def _read(root: Path, dataset_id: str) -> bytes:
    """Comprueba los mismos bytes que se van a interpretar, incluso con la caché caliente."""
    try:
        path = (root / _FILES[dataset_id]).absolute()
        if path.anchor.startswith("\\\\") or path.resolve() != path:
            raise ValueError("La ruta del panel debe ser local y sin redirecciones.")
        if not path.is_file():
            raise ValueError(f"Falta el panel local {_FILES[dataset_id]}.")
        with path.open("rb") as f:
            raw = f.read(11_000_001)
    except (OSError, RuntimeError) as exc:
        raise ValueError("No se pudo leer la ruta del panel local.") from exc
    if len(raw) > 11_000_000 or sha256(raw).hexdigest() != _SHA256[dataset_id]:
        raise ValueError("El SHA-256 del panel difiere del piloto autorizado.")
    return raw


def verify(project: Path, external: Path, dataset_id: str) -> dict:
    """Verificación del panel derivado. No implica reauditar los originales."""
    if dataset_id not in ("footprint", "book"):
        raise ValueError("Panel fuera del piloto.")
    raw = _read(project if dataset_id == "footprint" else external, dataset_id)
    return dict(bytes=len(raw), quality="SHA-256 del panel verificado",
                verified=datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"))


def inventory(project: Path, external: Path) -> list[dict]:
    """Las fechas son sesiones aisladas. El intervalo entre extremos no indica continuidad."""
    panels = [
        dict(id="footprint", label="Flujo ejecutado · 0.14.0", dates=list(_DAYS),
             assets=list(_ASSETS), intervals=["1m", "5m", "15m"], source="Binance USDⓈ-M",
             coverage="3 y 6 de febrero de 2024 UTC · 2 sesiones completas por activo"),
        dict(id="book", label="Libro histórico L2 · 0.17.0", dates=[_BOOK_DAY],
             assets=list(_STEPS), intervals=["1s"], source="Tardis · Binance Futures",
             coverage="00:00:01–00:10:00 UTC · 599 de 600 cortes por activo con puntas"),
    ]
    for item in panels:
        name = item["id"]
        item.update(path=_FILES[name], start=item["dates"][0], end=item["dates"][-1])
        try:
            item.update(verify(project, external, name), available=True, missing=None)
        except ValueError as exc:
            item.update(available=False, bytes=None, verified=None, quality="Sin verificar",
                        missing=str(exc))
    return panels


def _start(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp()) * 1000


def _member(html, marker, name):
    """Decodifica únicamente el valor JSON solicitado en el objeto del panel verificado."""
    key = json.dumps(name).encode("ascii")
    pos = html.index(key, html.index(marker) + len(marker)) + len(key)
    start = html.index(b":", pos) + 1
    text = html[start:html.index(b";", start)].decode("ascii")
    return json.JSONDecoder().raw_decode(text.lstrip())[0]


def _numbers(values):
    for v in values:
        if isinstance(v, list):
            _numbers(v)
        elif v is not None and (type(v) not in (int, float) or not isfinite(v)):
            raise ValueError("Dato no numérico en el panel.")


@lru_cache(maxsize=1)
def _session(encoded, symbol, day):
    """Una sola sesión de 0.14.0 descomprimida, compartida por las tres escalas."""
    with gzip.GzipFile(fileobj=BytesIO(b64decode(encoded, validate=True))) as f:
        raw = f.read(8_000_001)
    if len(raw) > 8_000_000:
        raise ValueError("Sesión demasiado grande.")
    data = json.loads(raw)
    bars, start = data["bars"], _start(day)
    frames = {width: [] for width in _WIDTHS}
    for values in bars["data"]:
        row = dict(zip(bars["columns"], values, strict=True))
        w = row["width"]
        if row["symbol"] != symbol or row["day"] != day or w not in frames:
            raise ValueError("Contrato, fecha o intervalo ajeno al piloto.")
        bar = {k: row[k] for k in _BAR_FIELDS}
        _numbers(bar.values())
        t = start + len(frames[w]) * w * 60000
        end = t + w * 60000
        if row["time"] != end or bar["minute"] != (t - start) // 60000:
            raise ValueError("Reloj o secuencia de velas inválidos.")
        oi, observed, published = bar["oi"], bar["oi_time"], bar["available"]
        if (oi, observed, published) != (None, None, None):
            if (None in (oi, observed, published) or observed < start
                    or published != observed + 300000 or not published <= end < published + 300000):
                raise ValueError("Publicación del interés abierto fuera de tiempo.")
        frames[w].append(dict(bar, t=t, price=bar["close"]))
    if any(len(frames[w]) * w != 1440 for w in _WIDTHS):
        raise ValueError("Sesión incompleta.")
    return frames, data["levels"]


def footprint(project: Path, asset: str, date: str, minute: int, width: int) -> dict:
    """t es la apertura UTC en ms. Volumen, delta, CVD y OI están en unidades base.

    Los datos de la vela se observan al cierre. El OI queda disponible a los
    cinco minutos de oi_time y post_spread_bp corresponde a una punta posterior.
    """
    if (asset not in _ASSETS or date not in _DAYS or type(minute) is not int
            or not 0 <= minute < 1440 or type(width) is not int or width not in _WIDTHS):
        raise ValueError("Activo, sesión, minuto o intervalo fuera del piloto.")
    symbol = asset + "USDT"
    encoded = _member(_read(project, "footprint"), b"const blobs=", symbol + "/" + date)
    frames, levels = _session(encoded, symbol, date)
    index = minute // width
    minute = index * width
    series = frames[width]
    # Mismas unidades enteras (10⁻⁴) y desempate por menor precio que en 0.14.0.
    totals = {}
    lo, hi = bisect_left(levels, [minute]), bisect_left(levels, [minute + width])
    for _, price, buy, sell in levels[lo:hi]:
        _numbers((price, buy, sell))
        pair = totals.setdefault(price, [0, 0])
        pair[0] += round(buy * 10000)
        pair[1] += round(sell * 10000)
    bar = series[index]
    if (not totals or max(sorted(totals), key=lambda p: sum(totals[p])) != bar["poc"]
            or any(sum(q[i] for q in totals.values()) != round(bar[k] * 10000)
                   for i, k in enumerate(("buy", "sell")))):
        raise ValueError("Los niveles no concuerdan con el volumen o el POC de la vela.")
    rows = [dict(price=p, buy=b / 10000, sell=s / 10000)
            for p, (b, s) in sorted(totals.items(), reverse=True)]
    return dict(asset=asset, date=date, width=width, minute=minute, index=index,
                series=[row.copy() for row in series], levels=rows)


def book(external: Path, asset: str) -> dict:
    """Cortes inclusivos por recepción, t en ms UTC. sync_ms = recepción − exchange.

    heat agrupa [precio inferior, bid, ask] en unidades base pendientes por celda
    de ancho step USDT. depth son pares bid/ask a 5, 10 y 25 pb. OBI usa 10 pb.
    Delta y CVD corresponden a ejecuciones. El panel 0.17.0 no incorpora OI.
    """
    if not isinstance(asset, str) or asset not in _STEPS:
        raise ValueError("Activo fuera del piloto L2.")
    rows = _member(_read(external, "book"), b"const data=", asset + "USDT")
    if len(rows) != 600:
        raise ValueError("Se esperaban 600 cortes L2.")
    first = _start(_BOOK_DAY)
    series = []
    for i, row in enumerate(rows, 1):
        cut = first + i * 1000
        b = row["book"] or {}
        point = {k: b.get(k) for k in ("bid", "ask", "mid", "depth", "obi", "heat", "edges")}
        point.update(t=cut, local_us=b.get("local"), exchange_us=b.get("exchange"),
                     spread_bp=b.get("spread"), sync_ms=None, oi=None, cvd=row["cvd"])
        _numbers(point.values())
        if point["edges"] is None:
            point["heat"] = None
        if b:
            local, exchange = b["local"], b["exchange"]
            if not ((cut - 2000) * 1000 <= local <= cut * 1000
                    and (first - 60000) * 1000 <= exchange < (first + 86400000) * 1000):
                raise ValueError("Relojes fuera del corte L2.")
            point["sync_ms"] = (local - exchange) / 1000
        point["delta"] = round(row["cvd"] - (series[-1]["cvd"] if series else 0), 8)
        series.append(point)
    return dict(asset=asset, date=_BOOK_DAY, step=_STEPS[asset], series=series)
