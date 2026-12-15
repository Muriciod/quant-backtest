"""Auditoría reproducible de sesiones RESEARCH de 0.20.0."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from itertools import groupby
import json
from pathlib import Path
import shutil
from statistics import median

from quant_backtest.l2 import BANDS, SECOND
from research.live import KINDS, MIB, SYMBOLS
from research.live_features import features
from research.live_store import encode, location, segments, verified, verify

HOUR = 3600
MIN_VALID = 82_080
WS = (*KINDS["public"], *KINDS["market"])
RETAINED = ("depthUpdate", "aggTrade", "markPriceUpdate", "snapshot", "openInterest")


def utc(second):
    return datetime.fromtimestamp(second, timezone.utc).isoformat(timespec="seconds")


def summarize(values):
    if not values:
        return None
    values = sorted(values)
    return dict(n=len(values), min=values[0], median=median(values),
                p95=values[(95*len(values)+99)//100-1], max=values[-1])


def gaps(first, planned, present):
    runs = []
    for second in range(first, first+planned):
        if second not in present:
            if runs and runs[-1][0]+runs[-1][1] == second:
                runs[-1][1] += 1
            else:
                runs.append([second, 1])
    return [dict(first_utc=utc(t), seconds=n) for t, n in runs]


def replay(symbol, group):
    counts, connections, interruptions, refresh = Counter(), Counter(), Counter(), Counter()
    clock, resources, rates = [], [], []
    start = end = previous = None
    ticker_second = None
    drift = 0

    def observed():
        nonlocal start, end, previous, ticker_second, drift
        for _, row in group:
            kind, data = row["kind"], row["data"]
            mono, t = row["monotonic_us"], row["received_us"]
            counts[kind] += 1
            if previous:
                drift = max(drift, abs((t-previous[0])-(mono-previous[1])))
            previous = (t, mono)
            if kind == "start":
                start = data
                rates.append((mono, {}))
            elif kind == "end":
                end = data
                rates.append((mono, data["counts"]))
            elif kind == "bookTicker":
                if ticker_second == t//SECOND:
                    raise ValueError("Más de un bookTicker por segundo y contrato")
                ticker_second = t//SECOND
            elif kind == "connected":
                connections[data["route"]] += 1
            elif kind == "interruption":
                interruptions["local" if data.get("local") else data["route"]] += 1
            elif kind == "refresh":
                refresh[data.get("cause", "unknown")] += 1
            elif kind == "clock":
                clock.append(data)
            elif kind == "metrics":
                resources.append(dict(received_us=t, cpu=data["cpu"], rss=data["rss"],
                                      bytes=data["bytes"]))
                rates.append((mono, data["asset"]["counts"]))
            yield row

    digest = hashlib.sha256()
    coverage = Counter()
    buckets = {}
    observed_seconds = defaultdict(set)
    spreads = []
    for row in features(symbol, observed()):
        digest.update(encode(row))
        second = row["cut_us"]//SECOND
        first = start["started_us"]//SECOND+1
        planned = start["planned_s"]
        if not first <= second < first+planned:
            continue
        interval = 10 if planned < HOUR else HOUR
        bucket = second//interval*interval
        slot = buckets.setdefault(bucket, Counter())
        flags = dict(book=row["synchronized"], clock_ok=row["clock_ok"],
                     signal=row["signal"] is not None, replayed=True)
        for index, bp in enumerate(BANDS):
            flags[f"both_{bp}"] = bool(row["depth"] and None not in row["depth"][index])
        flags["valid"] = flags["book"] and flags["clock_ok"] and flags["both_10"] and flags["signal"]
        coverage.update({key: int(value) for key, value in flags.items()})
        slot.update({key: int(value) for key, value in flags.items()})
        for field in ("valid", "book", "clock_ok", "replayed"):
            if flags[field]:
                observed_seconds[field].add(second)
        if row["spread_bp"] is not None:
            spreads.append(row["spread_bp"])
    first = start["started_us"]//SECOND+1
    planned = start["planned_s"]
    if start["profile"] != "RESEARCH" or set(start["symbols"]) != set(SYMBOLS):
        raise ValueError("Contrato o perfil distinto del declarado")
    reported = end["counts"]
    received = {kind: reported.get(kind, 0) for kind in WS}
    if (any(counts[kind] != reported.get(kind, 0) for kind in RETAINED)
            or not counts["bookTicker"] <= received["bookTicker"]
            or sum(received.values()) != reported.get("messages", 0)):
        raise ValueError(f"Recuentos del cierre inconsistentes en {symbol}")
    interval = 10 if planned < HOUR else HOUR
    timeline = {}
    for bucket in range(first//interval*interval, first+planned, interval):
        expected = min(bucket+interval, first+planned)-max(bucket, first)
        timeline[utc(bucket)] = dict(expected=expected, **buckets.get(bucket, {}))
    rates_by_channel = {kind: [] for kind in WS}
    for (before, left), (after, right) in zip(rates, rates[1:]):
        if after > before:
            for kind in WS:
                rates_by_channel[kind].append(
                    (right.get(kind, 0)-left.get(kind, 0))*SECOND/(after-before))
    return dict(first_cut_s=first, planned_s=planned, completed=end["reason"] == "duration"
                and end["elapsed_us"] >= planned*SECOND, end_reason=end["reason"],
                elapsed_us=end["elapsed_us"], received=received, records=counts,
                connections=connections, reconnects={route: max(0, connections[route]-1) for route in KINDS},
                interruptions=interruptions, resyncs=max(0, counts["synced"]-1), refresh=refresh,
                coverage=dict({k: coverage[k] for k in
                              ("replayed", "book", "clock_ok", "signal", "both_5", "both_10", "both_25", "valid")},
                              invalid=planned-coverage["valid"], absent=planned-coverage["replayed"]),
                gaps={field: gaps(first, planned, observed_seconds[field])
                      for field in ("valid", "book", "clock_ok", "replayed")}, timeline=timeline,
                spread_bp=summarize(spreads), clock=dict(samples=clock, max_adjacent_drift_us=drift),
                missing_agg_ids=reported.get("missing_trades", 0),
                activity_per_s={kind: summarize(series) for kind, series in rates_by_channel.items()},
                resources=resources, peak_cpu=end["peak_cpu"], peak_rss=end["peak_rss"],
                replay_sha256=digest.hexdigest())


def audit(root, session, prior_inventory=None):
    root = location(root)
    files = sorted(segments(root, session), key=lambda f: (f.parent.name, f))
    inventory, hourly = [], Counter()
    for file in files:
        meta_file = file.with_suffix(".meta")
        raw_meta = meta_file.read_bytes()
        meta = json.loads(raw_meta)
        if file.suffix != ".zst" or meta["profile"] != "RESEARCH":
            raise ValueError("Se esperaba un archivo RESEARCH l2-v1")
        size = file.stat().st_size + len(raw_meta)
        hourly[utc(meta["first_us"]//SECOND//HOUR*HOUR)] += size
        inventory.append(dict(path=file.relative_to(root).as_posix(), bytes=size,
                              sha256=meta["sha256"], meta_sha256=hashlib.sha256(raw_meta).hexdigest()))
    if prior_inventory is not None and inventory != prior_inventory:
        raise ValueError("El inventario difiere de la copia externa")
    integrity = verify(root, session)
    assets = {symbol: replay(symbol, group) for (symbol, _), group in
              groupby(verified(files), key=lambda item: item[0])}
    if set(assets) != set(SYMBOLS) or len(set((a["first_cut_s"], a["planned_s"]) for a in assets.values())) != 1:
        raise ValueError("Faltan contratos o el calendario de cortes difiere")
    for (symbol, _), group in groupby(verified(files), key=lambda item: item[0]):
        digest = hashlib.sha256()
        for row in features(symbol, (row for _, row in group)):
            digest.update(encode(row))
        if digest.hexdigest() != assets[symbol]["replay_sha256"]:
            raise ValueError("Replay no determinista")
    first = assets[SYMBOLS[0]]["first_cut_s"]
    last = first+assets[SYMBOLS[0]]["planned_s"]-1
    for hour in range(first//HOUR*HOUR, last+1, HOUR):
        hourly.setdefault(utc(hour), 0)
    pilot_complete = all(a["completed"] and a["planned_s"] == 86_400 for a in assets.values())
    return dict(session=session, profile="RESEARCH", integrity=integrity,
                inventory=inventory, archive_bytes=hourly.total(), hourly_bytes=dict(sorted(hourly.items())),
                assets=assets, deterministic=True, pilot_complete=pilot_complete,
                technical_95pct=pilot_complete and all(a["coverage"]["valid"] >= MIN_VALID for a in assets.values()))


def charts(report):
    assets = report["assets"]
    width, height = 820, 540
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
           'role="img" aria-labelledby="title"><title id="title">Disponibilidad y recursos RESEARCH</title>',
           f'<rect width="{width}" height="{height}" fill="#f8fafc"/>',
           '<g font-family="system-ui, sans-serif" fill="#162737">']

    def label(x, y, text, size=14):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}">{text}</text>')

    def series(values, row, color, upper):
        top = 64 + row*91
        step = 510/max(len(values), 1)
        svg.append(f'<path d="M265 {top}H775 M265 {top+47}H775" stroke="#cbd5e1"/>')
        for i, value in enumerate(values):
            h = 47*value/upper if upper else 0
            svg.append(f'<rect x="{265+i*step:.2f}" y="{top+47-h:.2f}" width="{step*.87:.2f}" '
                       f'height="{h:.2f}" fill="{color}"/>')

    label(24, 33, "Disponibilidad y recursos  ·  RESEARCH", 21)
    for i, (symbol, asset) in enumerate(assets.items()):
        slots = asset["timeline"].values()
        valid = [s.get("valid", 0)/s["expected"] for s in slots]
        bilateral = [s.get("both_10", 0)/s["expected"] for s in slots]
        top = 64+i*91
        label(24, top+20, symbol)
        label(24, top+40, "Bilateral 10 pb / válido", 12)
        label(777, top+8, "100 %", 11)
        series(bilateral, i, "#94a3b8", 1)
        series(valid, i, "#115e59", 1)
    first = next(iter(assets[SYMBOLS[0]]["timeline"]))
    last = next(reversed(assets[SYMBOLS[0]]["timeline"]))
    label(265, 220, first[:19].replace("T", " ")+" UTC", 11)
    label(646, 220, last[:19].replace("T", " ")+" UTC", 11)
    samples = assets[SYMBOLS[0]]["resources"]
    for row, field, title, color, divisor, unit in (
            (2,"cpu","CPU · % de un núcleo","#1d4ed8",1,"%"),
            (3,"rss","RAM residente · MiB","#7c3aed",MIB,"MiB")):
        values = [sample[field]/divisor for sample in samples]
        maximum = max(values, default=0)
        label(24, 64+row*91+20, title)
        label(24, 64+row*91+40, f"Pico de bloques: {maximum:.1f} {unit}" if values else "Sin muestras", 12)
        series(values, row, color, maximum)
    hourly = [value/MIB for value in report["hourly_bytes"].values()]
    label(24, 448, "Archivo por hora UTC · MiB")
    label(24, 468, f"Máximo: {max(hourly):.2f} MiB", 12)
    series(hourly, 4, "#9a3412", max(hourly))
    label(24, 520, "Gris: bilateral · verde: válido · CPU y RAM en bloques de ~10 s", 12)
    return "\n".join([*svg, "</g></svg>", ""])


def write_report(root, session, output, prior_inventory=None, *, reserve=0):
    output = location(output)
    if output.is_relative_to(root.resolve()) or root.resolve().is_relative_to(output) or output.exists():
        raise ValueError("Usá un directorio nuevo fuera de los originales")
    report = audit(root, session, prior_inventory)
    summary, graphic = encode(report), charts(report).encode("utf8")
    output.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(output.parent).free < reserve+len(summary)+len(graphic):
        raise OSError("Espacio insuficiente para auditar y conservar la reserva")
    output.mkdir()
    (output/"audit.json").write_bytes(summary)
    (output/"recursos.svg").write_bytes(graphic)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--session", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compare", type=Path, help="Informe guardado con el inventario externo")
    args = parser.parse_args()
    prior = json.loads(args.compare.read_bytes())["inventory"] if args.compare else None
    print(write_report(args.root, args.session, args.output, prior))


if __name__ == "__main__":
    main()
