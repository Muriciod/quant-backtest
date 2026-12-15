"""Comparación acotada sobre los dos gzip del piloto de 90 s. Extra benchmark."""
from collections import Counter, defaultdict
import gzip
import hashlib
import io
import json
from pathlib import Path
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq
import zstandard as zstd

from research.live_features import features
from research.live_store import Archive, PROFILES, encode, location, segments, usage, verified

PILOT = "73e1081f7d8642289762e3fd71b53500"
BASE = Path.home()/"QuantBacktest"
CHANNELS = {"bookTicker","depthUpdate","snapshot","aggTrade","markPriceUpdate","openInterest"}


def channel(kind):
    return kind if kind in CHANNELS else "control"


def parquet(rows):
    # Una fila por evento en orden físico. Solo las puntas tienen esquema plano.
    columns = defaultdict(list)
    fields = ("e","u","s","ps","b","B","a","A","T","E","st")
    for r in rows:
        columns["received_us"].append(r["received_us"])
        columns["kind"].append(r["kind"])
        msg = r["data"]
        flat = r["kind"] == "bookTicker" and msg.keys() == set(fields)
        for k in fields:
            columns[k].append(msg[k] if flat else None)
        columns["other"].append(None if flat else encode(msg))
    table = pa.table(columns)
    out = io.BytesIO()
    pq.write_table(table,out,compression="zstd",compression_level=5)
    if not pq.read_table(io.BytesIO(out.getvalue())).equals(table):
        raise ValueError("Parquet alterado")
    return out.tell()


def digest(rows):
    sha = hashlib.sha256()
    for row in rows:
        sha.update(encode(row))
    return sha.hexdigest()


def main():
    files = segments(BASE/"Live-0180"/"pilot",PILOT)
    target = location(BASE/"Benchmark-0190"/uuid4().hex)
    target.mkdir(parents=True)
    summary = defaultdict(Counter)
    expected = {}
    codec = zstd.ZstdCompressor(level=5,write_checksum=True)
    for path in files:
        s = path.parent.name
        rows = [r for _,r in verified([path])]
        channels = defaultdict(bytearray)
        for r in rows:
            k = channel(r["kind"])
            summary[k]["events"] += 1
            channels[k].extend(encode(r))
        for k, buf in channels.items():
            summary[k]["jsonl"] += len(buf)
            summary[k]["gzip3"] += len(gzip.compress(buf,3,mtime=0))
            summary[k]["zstd5"] += len(codec.compress(buf))
        summary["source"]["gzip"] += path.stat().st_size
        summary["source"]["meta"] += path.with_suffix(".meta").stat().st_size
        summary["source"]["parquet"] += parquet(rows)
        expected[s] = digest(features(s,rows))
        for profile in PROFILES:
            root = target/profile/s
            root.mkdir(parents=True)
            seen = set()
            with Archive(root,128*1024**2,profile) as a:
                second = None
                for r in rows:
                    t = r["received_us"]
                    if second is not None and second != t//1_000_000:
                        a.flush(s)
                    second = t//1_000_000
                    a.add(s,t,r["kind"],r["data"])
            def retained():
                for row in rows:
                    sec = row["received_us"]//1_000_000
                    if profile == "RESEARCH" and row["kind"] == "bookTicker":
                        if sec in seen:
                            continue
                        seen.add(sec)
                    yield row

            def replay():
                for _,rec in verified(segments(root)):
                    summary[profile][channel(rec["kind"])] += 1
                    yield rec

            if digest(retained()) != digest(replay()):
                raise ValueError("Eventos distintos")
            if digest(features(s,(r for _,r in verified(segments(root))))) != expected[s]:
                raise ValueError("Métricas distintas")
            summary[profile]["bytes"] += usage(root)
            summary[profile]["meta"] += sum(f.stat().st_size for f in root.rglob("*.meta"))
    print(json.dumps(dict(bytes_and_counts=summary,features_sha256=expected),indent=2))


if __name__ == "__main__":
    main()
