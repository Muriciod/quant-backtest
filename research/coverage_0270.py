"""Inventario A/B por metadatos, sin abrir precios, OI, pilotos o datos de la reserva."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path

from quant_terminal import market, spot
from quant_terminal.discovery.config import ASSETS, INTERVALS

PER_DAY = {"15m":96, "1h":24, "4h":6, "1d":1}
MINUTES = {"1m":1, "5m":5, "15m":15, "30m":30}
HOURS = {"1h":1, "4h":4, "1d":24}


def catalog(project, asset, interval):
    folder = project/f"market-data/processed/{asset}USDT/{interval}"
    manifests = spot._catalog(folder, f"spot-{asset.lower()}-{interval}", interval)
    days = set()
    n = PER_DAY[interval]
    size = rows = found = 0
    for name,raw in manifests.items():
        a,b = map(date.fromisoformat, name.split("_"))
        if not a < b <= date(2025,1,1):
            raise ValueError("Tramo fuera del calendario autorizado.")
        m = json.loads(raw)
        if m["symbol"] != asset+"/USDT" or m["interval"] != interval or m["bars"] != (b-a).days*n:
            raise ValueError("Manifiesto sin calendario completo.")
        try:
            path = spot._local(folder/name/"ohlcv.csv")
        except FileNotFoundError:
            continue
        if not path.is_file() or not 0 < path.stat().st_size <= 6_500_000:
            raise ValueError("Tamaño local fuera del catálogo.")
        days.update(range(a.toordinal(), b.toordinal()))
        rows += m["bars"]
        size += path.stat().st_size
        found += 1
    if not days:
        raise ValueError("Faltan todos los tramos del catálogo.")
    return dict(first=date.fromordinal(min(days)).isoformat(), last=date.fromordinal(max(days)).isoformat(),
                valid=len(days)*n, gaps=(max(days)-min(days)+1-len(days))*n, input_rows=rows, bytes=size,
                quality=f"{found}/{len(manifests)} CSV, manifiestos con SHA, conteo de calendario")


def inputs(project, local):
    spots = {(a,i):catalog(project,a,i) for a in ("BTC","ETH") for i in PER_DAY}
    folder = project/"results/carry-0.13.0"
    with spot._local(folder/"coverage.csv").open(encoding="utf8") as stream:
        checks = [(r["symbol"], r["first"][:10], r["last"][:10], int(r["hours"]), int(r["spot_missing"]))
                  for r in csv.DictReader(stream)]
    if checks != [(a+"USDT","2023-01-01","2024-12-31",17544,2) for a in ASSETS]:
        raise ValueError("No coincide el registro de cobertura horaria.")
    shared = spot._local(folder/"market.csv.gz").stat().st_size
    if shared != 9717319:
        raise ValueError("Tamaño inesperado del panel compartido.")
    files = market._catalog(market._MINUTES, market._source(project, market._MINUTES))
    folders = market._folders(project, local, market._MINUTES)
    sizes = {a:0 for a in ASSETS}
    for f in files.values():
        p = market._find(folders, f.name)
        if p is None or p.stat().st_size != f.size:
            raise ValueError("Falta una fuente de minutos del inventario de 0.15.0.")
        sizes[f.name.split("-")[0].removesuffix("USDT")] += f.size
    return spots, shared, sizes


def matrix(spots, shared, minutes):
    output = []
    for a in ASSETS:
        for instrument in ("spot", "perpetual"):
            for period in INTERVALS:
                row = dict(symbol=a+"USDT", instrument=instrument, interval=period, kind="original",
                           source="",first="",last="",valid=0,gaps=None,quality="",variables="",input_rows=0,bytes=0)
                base = "15m" if period == "30m" else period
                if instrument == "spot" and (a,base) in spots:
                    row.update(spots[a,base], source="Binance Vision spot "+base, variables="OHLCV")
                    if period == "30m":
                        row.update(kind="derivable", valid=row["valid"]//2, gaps=row["gaps"]//2)
                elif period in HOURS:
                    spot_side = instrument == "spot"
                    width = HOURS[period]
                    # El corte de las 12 y 13 UTC del 24/03/2023 cae en un único grupo de 4h o 1d.
                    missing = (2 if width == 1 else 1) if spot_side else 0
                    row.update(kind="panel" if width == 1 else "derivable", first="2023-01-01", last="2024-12-31",
                               source="Binance spot 0.13 1h" if spot_side else "Binance USD-M 0.13 1h",
                               valid=17544//width-missing, gaps=missing, input_rows=17544, bytes=shared,
                               variables="OHLCV, quote, operaciones"+("" if spot_side else ", marca, índice, pagos"),
                               quality="Cobertura archivada con dos horas ausentes" if spot_side else
                                       "Cobertura horaria archivada, marca de pagos parcial")
                elif instrument == "perpetual":
                    width = MINUTES[period]
                    missing = 1440//width if a == "BTC" else 0
                    row.update(kind="original" if width == 1 else "derivable", first="2023-11-01", last="2024-01-31",
                               source="Binance USD-M 0.15 1m", valid=132480//width-missing, gaps=missing,
                               input_rows=132480, bytes=minutes[a], variables="OHLCV, quote, operaciones, compra taker",
                               quality="10/11/2023 excluido" if a == "BTC" else "Corrección REST 14/11/2023")
                else:
                    row.update(kind="absent", quality="Sin serie continua inventariada")
                output.append(row)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--local", type=Path, default=Path.home()/"AppData/Local/QuantBacktest")
    args = parser.parse_args()
    rows = matrix(*inputs(Path(__file__).resolve().parents[1], args.local))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf8", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
