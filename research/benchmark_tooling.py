"""Auditoría local y offline, con dependencias de laboratorio (docs/tooling-audit.md)."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter, process_time
from uuid import uuid4

import psutil

BASE = Path.home() / "QuantBacktest"
SESSION = "1d94cbf4cc2340ebac61e2f7276c0409"
ROOT = BASE / "Live-0190-FULL" / "pilot"
START = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()) * 1_000_000
ENGINES = ("pandas", "arrow", "polars", "duckdb")
COLUMNS = ["ordinal", "received_us", "value"]


def pilot_events():
    from research.live_store import segments, verified

    files = sorted(segments(ROOT, SESSION), key=lambda path: (path.parent.name, path))
    for (symbol, _), row in verified(files):
        if row["received_us"] < START:
            raise ValueError("Fecha fuera de la muestra autorizada")
        yield symbol, row


def replay():
    from itertools import groupby

    from research.live_features import features
    from research.live_store import encode

    result = {}
    for symbol, events in groupby(pilot_events(), key=lambda item: item[0]):
        sha = hashlib.sha256()
        for row in features(symbol, (row for _, row in events)):
            sha.update(encode(row))
        result[symbol] = sha.hexdigest()
    return result


def stage(root):
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq

    from research.live_store import encode

    original = defaultdict(hashlib.sha256)
    rows = []
    for ordinal, (symbol, row) in enumerate(pilot_events()):
        payload = encode(row)
        original[symbol].update(payload)
        rows.append(dict(ordinal=ordinal, symbol=symbol, received_us=row["received_us"],
                         selected=row["kind"] in ("snapshot", "depthUpdate"), value=payload))
    events = pa.Table.from_pylist(rows)
    n = np.arange(1_000_000, dtype=np.int64)
    trades = pa.table(dict(ordinal=n, received_us=START + n // 3,
                           selected=(n % 53 == 0), value=1 + n % 100_003))
    expected = {}
    trade_cut = 499_998
    reference_events = ((r["ordinal"], r["received_us"], r["value"]) for r in rows if r["selected"])
    reference_trades = ((i, START + i // 3, 1 + i % 100_003)
                        for i in range(0, len(n), 53) if i >= trade_cut)
    workloads = (("l2", events, START, reference_events),
                 ("trades", trades, START + trade_cut // 3, reference_trades))
    for name, table, cutoff, reference in workloads:
        path = root / f"{name}.parquet"
        pq.write_table(table, path, compression="zstd", compression_level=5, row_group_size=32_768)
        if not pq.read_table(path).equals(table):
            raise ValueError(f"Tabla alterada: {name}")
        expected[name] = dict(rows=table.num_rows, bytes=path.stat().st_size,
                              cutoff=cutoff, **signature(reference))
    expected["pilot_event_sha256"] = {symbol: sha.hexdigest() for symbol, sha in original.items()}
    return expected


def signature(rows):
    count, previous = 0, -1
    sha = hashlib.sha256()
    for ordinal, t, value in rows:
        if ordinal <= previous:
            raise ValueError("Orden físico alterado")
        previous = ordinal
        count += 1
        row = [ordinal, t, value.hex() if isinstance(value, bytes) else value]
        sha.update(json.dumps(row, separators=(",", ":")).encode() + b"\n")
    return dict(matches=count, sha256=sha.hexdigest())


def query(engine, path, cutoff):
    if engine in ("pandas", "arrow"):
        import pyarrow as pa

        pa.set_cpu_count(1)
        pa.set_io_thread_count(1)
    filters = [("selected", "=", True), ("received_us", ">=", cutoff)]
    if engine == "pandas":
        import pandas as pd

        def read():
            frame = pd.read_parquet(path, engine="pyarrow", columns=COLUMNS, filters=filters)
            return frame.sort_values("ordinal").itertuples(index=False, name=None)
    elif engine == "arrow":
        import pyarrow.parquet as pq

        def read():
            table = pq.read_table(path, columns=COLUMNS, filters=filters, use_threads=False)
            return (tuple(row[key] for key in COLUMNS) for row in table.sort_by("ordinal").to_pylist())
    elif engine == "polars":
        import polars as pl

        def read():
            return (pl.scan_parquet(path).filter(pl.col("selected") & (pl.col("received_us") >= cutoff))
                    .select(COLUMNS).sort("ordinal").collect(engine="streaming").iter_rows())
    else:
        import duckdb

        def read():
            with duckdb.connect(config={"threads": 1}) as con:
                return con.execute('SELECT ordinal, received_us, "value" FROM read_parquet(?) '
                                   'WHERE selected AND received_us >= ? ORDER BY ordinal',
                                   [str(path), cutoff]).fetchall()

    first = measured(lambda: signature(read()))
    repeat = measured(lambda: signature(read()))
    if first["result"] != repeat["result"]:
        raise ValueError("Resultado distinto en la segunda lectura")
    return dict(**first, repeat_wall_s=repeat["wall_s"], repeat_cpu_s=repeat["cpu_s"],
                repeat_peak_rss_bytes=repeat["peak_rss_bytes"])


def measured(operation):
    wall, cpu = perf_counter(), process_time()
    result = operation()
    memory = psutil.Process().memory_info()
    return dict(result=result, wall_s=perf_counter() - wall, cpu_s=process_time() - cpu,
                peak_rss_bytes=getattr(memory, "peak_wset", None))


def audit():
    from research.live_store import encode, location

    root = location(BASE / "Tooling-audit" / uuid4().hex)
    root.mkdir(parents=True)
    expected = stage(root)
    env = dict(os.environ, POLARS_MAX_THREADS="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    results = defaultdict(list)
    for round_id in range(5):
        order = ENGINES[round_id % len(ENGINES):] + ENGINES[:round_id % len(ENGINES)]
        for name in ("l2", "trades"):
            path = root / f"{name}.parquet"
            for engine in order:
                args = [engine, str(path), str(expected[name]["cutoff"])]
                row = run_child(args, env)
                if row["result"] != {k: expected[name][k] for k in ("matches", "sha256")}:
                    raise ValueError(f"Resultado distinto: {name}/{engine}")
                results[f"{name}/{engine}"].append(row)
        results["replay"].append(run_child(["replay"], env))
    summary = {}
    for key, runs in results.items():
        if any(row["result"] != runs[0]["result"] for row in runs):
            raise ValueError(f"Resultado irrepetible: {key}")
        summary[key] = {metric: statistics.median(row[metric] for row in runs)
                        for metric in ("wall_s", "cpu_s", "repeat_wall_s", "repeat_cpu_s")
                        if metric in runs[0]}
        summary[key]["peak_rss_bytes"] = max(
            row.get("repeat_peak_rss_bytes", row["peak_rss_bytes"]) or 0 for row in runs
        ) or None
    report = dict(staged=expected, replay=results["replay"][0]["result"], summary=summary, runs=results)
    (root / "metrics.json").write_bytes(encode(report))
    print(json.dumps(dict(output=str(root), **{k: v for k, v in report.items() if k != "runs"}), indent=2))


def run_child(args, env):
    return json.loads(subprocess.check_output([sys.executable, "-m", __spec__.name, *args], env=env))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("audit", "replay", *ENGINES), nargs="?", default="audit")
    parser.add_argument("path", type=Path, nargs="?")
    parser.add_argument("cutoff", type=int, nargs="?")
    args = parser.parse_args()
    if args.mode == "audit":
        audit()
    elif args.mode == "replay":
        print(json.dumps(measured(replay)))
    elif args.path is not None and args.cutoff is not None:
        print(json.dumps(query(args.mode, args.path, args.cutoff)))
    else:
        parser.error("La consulta requiere ruta y corte UTC en microsegundos")


if __name__ == "__main__":
    main()
