"""Cortes técnicos reproducibles. Nunca sustituir los mensajes por estos derivados."""
from collections import Counter
from itertools import groupby

import zstandard as zstd

from quant_backtest.l2 import SECOND
from research.live_book import Asset, Sync
from research.live_store import encode, location, segments, verified


def features(symbol, events):
    a = Asset(symbol)
    cut = clock = None
    needs_gap = False
    ended = False
    for event in events:
        t, kind, msg = event["received_us"], event["kind"], event["data"]
        if needs_gap and not (kind == "interruption" and msg["route"] == "public"):
            raise ValueError("Pérdida L2 sin interrupción registrada")
        needs_gap = False
        if ended or (cut is None) != (kind == "start"):
            raise ValueError("Inicio o cierre de sesión incorrecto")
        if kind == "start":
            cut = t//SECOND*SECOND
        pause = kind == "interruption" and (msg.get("local") or msg.get("error") == "Pausa local")
        if pause:
            a.sync = Sync()
            a.reset_flow()
            a.oi = clock = None
        # El primer evento posterior cierra el segundo, incluidas las recepciones en el corte.
        while cut+SECOND < t:
            cut += SECOND
            a.sample(cut)
            row = a.row
            book = row["book"] or {}
            time_ok = bool(clock and clock.get("ok") and 0 <= cut-clock["received_us"] <= 310*SECOND)
            yield dict(symbol=symbol, cut_us=cut, synchronized=bool(book),
                       bilateral=bool(book and None not in book["depth"][1]), clock_ok=time_ok,
                       source_us=book.get("local"), mid=book.get("mid"), spread_bp=book.get("spread"),
                       depth=book.get("depth"), obi=book.get("obi"), signal=book.get("signal"),
                       change=book.get("change"), ratio=book.get("ratio"), peaks=book.get("peaks"),
                       cvd=row["cvd"], buy=row["buy"], sell=row["sell"], oi=row["oi"])
            if pause:
                a.reset_flow()
        if kind == "connected":
            a.online.add(msg["route"])
        elif kind == "interruption":
            route = msg["route"]
            if not pause:
                a.online.discard(route)
            if route == "public":
                a.sync = Sync()
            elif route == "market":
                a.reset_flow()
            elif route == "openInterest":
                a.oi = None
            elif route == "time":
                clock = None
        elif kind == "clock":
            clock = msg
        elif kind == "refresh":
            a.sync = Sync()
        elif kind in ("depthUpdate","snapshot"):
            try:
                if kind == "snapshot":
                    a.sync.snapshot(t,msg)
                else:
                    a.sync.update(t,msg)
            except ValueError:
                a.sync = Sync()
                needs_gap = True
        elif kind == "synced" and a.sync.last != msg["u"]:
            raise ValueError("Enlace no reproducible")
        elif kind == "aggTrade":
            a.trade(msg)
        elif kind == "openInterest":
            a.latest[kind] = t
            a.oi = float(msg["openInterest"])
        elif kind == "end":
            ended = True
    if not ended:
        raise ValueError("Falta el cierre de sesión")


def export(root, session, output):
    output = location(output)
    if output.exists() or output.is_relative_to(root.resolve()) or not output.name.endswith(".jsonl.zst"):
        raise ValueError("Usá un archivo .jsonl.zst nuevo fuera de los originales")
    files = sorted(segments(root,session), key=lambda f: (f.parent.name,f))
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp = output.with_suffix(".zst.part")
    totals = {}
    with tmp.open("xb") as raw, zstd.ZstdCompressor(level=5,write_checksum=True).stream_writer(raw) as f:
        for (symbol,_), group in groupby(verified(files), key=lambda item: item[0]):
            counts = totals[symbol] = Counter()
            for row in features(symbol,(r for _,r in group)):
                f.write(encode(dict(session=session,**row)))
                counts["seconds"] += 1
                for field in ("synchronized","bilateral","clock_ok"):
                    counts[field] += row[field]
                counts["signal"] += row["signal"] is not None
    tmp.rename(output)
    return dict(path=str(output), bytes=output.stat().st_size, coverage=totals)
