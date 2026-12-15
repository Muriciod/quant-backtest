"""Piloto L2I-01 local. Usa únicamente los prefijos registrados del 01/06/2024."""
import argparse
from collections import defaultdict
import csv
from decimal import Decimal as D
import gzip
import hashlib
from itertools import groupby
import json
from pathlib import Path

from quant_backtest.l2 import BANDS, SECOND, Book

ROOT = Path(__file__).resolve().parents[1]
START = 1717200000000000
WIDTH = {"BTCUSDT": D("2"), "ETHUSDT": D(".1")}
HEADERS = {k: "exchange,symbol,timestamp,local_timestamp,"+v for k,v in {
    "incremental_book_L2": "is_snapshot,side,price,amount",
    "quotes": "ask_amount,ask_price,bid_price,bid_amount",
    "trades": "id,side,price,amount",
    "derivative_ticker": "funding_timestamp,funding_rate,predicted_funding_rate,"
                         "open_interest,last_price,index_price,mark_price",
}.items()}


def external(path):
    path = path.resolve()
    if path.is_relative_to(ROOT) or any(p.lower().startswith("onedrive") for p in path.parts):
        raise ValueError("Usá un directorio externo a OneDrive y al proyecto")
    return path


def feed(raw, symbol, kind, digest, end):
    path = raw / f"{symbol}-{kind}.part"
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 distinto en {path}")
    # El prefijo gzip no tiene tráiler. Exigir una fila testigo posterior al corte.
    try:
        with gzip.open(path, "rt", encoding="ascii", newline="") as f:
            header = HEADERS[kind]
            if f.readline().rstrip("\r\n") != header:
                raise ValueError("Esquema inesperado")
            prev = START
            for market, asset, ts, local, *fields in csv.reader(f):
                local, ts = int(local), int(ts)
                if (market != "binance-futures" or asset != symbol
                        or not prev <= local < START+86400*SECOND
                        or not START-60*SECOND <= ts < START+86400*SECOND
                        or len(fields) != header.count(",")-3):
                    raise ValueError(f"Origen, reloj o columnas inválidos en {kind}")
                if local > end:
                    return
                prev = local
                yield local, ts, fields
    except EOFError as exc:
        raise ValueError(f"Prefijo insuficiente en {kind}") from exc
    raise ValueError(f"Falta testigo posterior en {kind}")


def session(raw, symbol, hashes, seconds=600):
    end = START + seconds*SECOND

    def read(kind):
        return feed(raw, symbol, kind, hashes[kind], end)

    quotes = {}
    for local, _, (aq, ask, bid, bq) in read("quotes"):
        if local in quotes:
            raise ValueError("BBO duplicado")
        quotes[local] = (D(bid), D(bq), D(ask), D(aq))
    report = dict(quotes=len(quotes), matched=0, trades=0,
                  ticker=sum(1 for _ in read("derivative_ticker")))
    prints = [defaultdict(lambda: [D(0), D(0)]) for _ in range(seconds)]
    last_id = None
    for local, _, (trade_id, side, price, amount) in read("trades"):
        price, amount, trade_id = D(price), D(amount), int(trade_id)
        if (not price.is_finite() or not amount.is_finite() or price <= 0 or amount <= 0
                or side not in ("buy", "sell") or (last_id is not None and trade_id != last_id+1)):
            raise ValueError("Operación o secuencia de trades inválida")
        last_id = trade_id
        i = max(0, (local-START-1)//SECOND)
        prints[i][price][side == "sell"] += amount
        report["trades"] += 1

    book = Book(snapshot_limit=1000)
    batches = groupby(read("incremental_book_L2"), key=lambda row: row[0])
    batch = next(batches, None)
    rows = []
    cvd = D(0)
    for second, levels in enumerate(prints, 1):
        cut = START + second*SECOND
        while batch and batch[0] <= cut:
            local, updates = batch
            changes = []
            snapshot = None
            for _, ts, (flag, side, price, size) in updates:
                if flag not in ("true", "false") or (snapshot is not None and snapshot != flag):
                    raise ValueError("Snapshot ambiguo")
                snapshot = flag
                changes.append((side, D(price), D(size)))
            prior = book.top()
            book.apply(local, ts, snapshot == "true", changes)
            if book.top() and prior != book.top() and local not in quotes:
                raise ValueError(f"Cambio de BBO sin quote en {symbol} {local}")
            if local in quotes:
                if book.top() != quotes.pop(local):
                    raise ValueError(f"BBO distinto en {symbol} {local}")
                report["matched"] += 1
            batch = next(batches, None)
        cvd += sum(b-s for b,s in levels.values())
        rows.append(dict(book=book.sample(cut, WIDTH[symbol]), cvd=float(cvd),
                         prints=[[float(p), float(b), float(s)] for p,(b,s) in sorted(
                             levels.items(), reverse=True)]))
    if quotes or not report["matched"]:
        raise ValueError("BBO sin emparejar")
    valid = [r["book"] for r in rows if r["book"]]
    report.update({k: book.stats[k] for k in (
        "batches", "rows", "snapshots", "gaps", "empty", "crossed", "skipped")})
    report.update(valid=len(valid), missing=seconds-len(valid),
                  outside_snapshot=sum(r["edges"] is None for r in valid),
                  signals=sum(r["signal"] is not None for r in valid),
                  persistent=[sum(bool(r["peaks"][i] and r["peaks"][i][3] >= 5)
                                  for r in valid) for i in (0, 1)],
                  coverage={str(b): sum(None not in r["depth"][j] for r in valid)
                            for j,b in enumerate(BANDS)})
    return rows, report


def panel(data, *, widths=WIDTH, live_script=""):
    base = Path(__file__).with_name("panel_0140.html").read_text(encoding="utf8")
    template = Path(__file__).with_name("panel_0170.html").read_text(encoding="utf8")
    style = base[base.index("<style>"):base.index("</style>")+8]
    helpers = base[base.index("const $="):base.index("const list=")]
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False)
    return template.replace("__STYLE__", style).replace("__HELPERS__", helpers).replace(
        "__WIDTH__", json.dumps({s: float(widths[s]) for s in data})).replace(
        "__DATA__", payload).replace("__BOOT__", live_script or "reset();").replace(
        "__TIME__", "rows[i].cut/1000" if live_script else "(i+1)*1000")


def build(raw, out):
    raw, out = external(raw), external(out)
    with (ROOT/"results/l2-0.17.0/inventory.csv").open(encoding="utf8") as f:
        inventory = list(csv.DictReader(f))
    data, quality = {}, {}
    for symbol in WIDTH:
        hashes = {r["feed"]: r["sha256"] for r in inventory if r["symbol"] == symbol}
        data[symbol], quality[symbol] = session(raw, symbol, hashes)
    html = panel(data).encode()
    quality["panel_sha256"] = hashlib.sha256(html).hexdigest()
    out.mkdir(parents=True, exist_ok=False)
    (out/"liquidez.html").write_bytes(html)
    (out/"quality.json").write_bytes((json.dumps(quality, indent=2, sort_keys=True)+"\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    build(args.raw, args.out)
