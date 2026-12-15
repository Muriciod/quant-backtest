"""Paneles sintéticos. Ninguna prueba necesita los prefijos locales de Tardis."""
from base64 import b64encode
import gzip
from hashlib import sha256
import json
import sys

import pytest

from quant_terminal import flow


DAY = "2024-02-03"
FEBRUARY = 1706918400000
JUNE = 1717200000000


def panel(root, monkeypatch, name, payload):
    if name == "footprint":
        path = root / "docs/flujo-0.14.0.html"
        data = b64encode(gzip.compress(json.dumps(payload).encode())).decode()
        literal = f'const blobs={json.dumps({"BTCUSDT/" + DAY: data})};'
    else:
        path = root / "L2-0170/0.17.0/liquidez.html"
        literal = f'const data={json.dumps({"BTCUSDT": payload})}, widths={{"BTCUSDT": 2}};'
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = f"<script>{literal}alert('NO EJECUTAR')</script>".encode()
    path.write_bytes(raw)
    monkeypatch.setitem(flow._SHA256, name, sha256(raw).hexdigest())
    return path


def session():
    early = [(100, .7, .2), (101, .05, .05)]
    later = [(100, .1, .2), (101, .4, .3)]
    levels = [[m, p, b, s] for m in range(1440) for p, b, s in (early if m < 5 else later)]
    columns = ("symbol day width minute time open high low close volume buy sell "
               "delta cvd poc oi oi_time available post_spread_bp delay_ms structure").split()
    rows = []
    for width in (1, 5, 15):
        for minute in range(0, 1440, width):
            end = FEBRUARY + (minute + width) * 60000
            published = end // 300000 * 300000
            oi = [42, published - 300000, published] if published > FEBRUARY else [None] * 3
            extra = .25 * min(width, max(0, 5 - minute))
            rows.append(["BTCUSDT", DAY, width, minute, end, 100, 101, 100, 101, width,
                         .5 * width + extra, .5 * width - extra, 2 * extra,
                         .5 * min(5, minute + width), 100 if minute < 5 else 101,
                         *oi, .25, 20, "<script>"])
    return {"bars": {"columns": columns, "data": rows}, "levels": levels}


def cuts():
    rows = [{"book": None, "cvd": -1, "prints": [[100, 0, 1]]}]
    for second in range(2, 601):
        local = (JUNE + second * 1000 - 100) * 1000
        book = dict(local=local, exchange=local - 1500, bid=99.99, ask=100.01, mid=100,
                    spread=2, depth=[[3, 1], [3, 1], [None, 1]], obi=.5,
                    heat=[[98, 3, 0], [100, 0, 1]], edges=[99.8, 101])
        rows.append({"book": book, "cvd": 2, "prints": [[100, 3, 0]] if second == 2 else []})
    return rows


def test_inventory_and_sha_are_checked_again_even_after_a_cached_read(tmp_path, monkeypatch):
    path = panel(tmp_path, monkeypatch, "footprint", session())
    fp, l2 = flow.inventory(tmp_path, tmp_path)
    assert fp["available"] and fp["dates"] == [DAY, "2024-02-06"]
    assert fp["intervals"] == ["1m", "5m", "15m"] and fp["bytes"] == path.stat().st_size
    assert not l2["available"] and l2["missing"] and l2["verified"] is None
    assert flow.verify(tmp_path, tmp_path, "footprint")["verified"]
    first = flow.footprint(tmp_path, "BTC", DAY, 9, 5)
    first["series"][1]["close"] = -1
    assert flow.footprint(tmp_path, "BTC", DAY, 9, 5)["series"][1]["close"] == 101
    path.write_bytes(path.read_bytes().replace(b"alert", b"other"))
    with pytest.raises(ValueError, match="SHA-256"):
        flow.footprint(tmp_path, "BTC", DAY, 9, 5)
    assert not flow.inventory(tmp_path, tmp_path)[0]["available"]
    with pytest.raises(ValueError):
        flow.verify(tmp_path, tmp_path, "../docs")


def test_only_the_selected_bar_contributes_to_levels_and_oi_is_delayed(tmp_path, monkeypatch):
    panel(tmp_path, monkeypatch, "footprint", session())
    data = flow.footprint(tmp_path, "BTC", DAY, 9, 5)
    assert (data["minute"], data["index"], len(data["series"])) == (5, 1, 288)
    assert data["levels"] == [dict(price=101, buy=2, sell=1.5), dict(price=100, buy=.5, sell=1)]
    bar = data["series"][1]
    assert (bar["t"], bar["poc"], bar["price"]) == (FEBRUARY + 300000, 101, 101)
    assert (bar["post_spread_bp"], bar["delay_ms"]) == (.25, 20)
    assert (bar["delta"], bar["cvd"]) == (0, 2.5)
    assert (bar["oi"], bar["oi_time"], bar["available"]) == (42, bar["t"], bar["t"] + 300000)
    assert "<script>" not in json.dumps(data, allow_nan=False)
    assert flow.footprint(tmp_path, "BTC", DAY, 0, 1)["series"][0]["oi"] is None
    tie = flow.footprint(tmp_path, "BTC", DAY, 0, 15)
    assert tie["series"][0]["poc"] == 100
    assert flow.footprint(tmp_path, "BTC", DAY, 1439, 15)["minute"] == 1425


@pytest.mark.parametrize("field,value", [
    ("time", 1735689600000), ("available", FEBRUARY + 300000),
    ("buy", .76), ("poc", 101), ("close", "<script>"),
])
def test_reject_misdated_or_inconsistent_footprint(tmp_path, monkeypatch, field, value):
    data = session()
    data["bars"]["data"][0][data["bars"]["columns"].index(field)] = value
    panel(tmp_path, monkeypatch, "footprint", data)
    with pytest.raises(ValueError):
        flow.footprint(tmp_path, "BTC", DAY, 0, 1)


@pytest.mark.parametrize("args", [
    ("../BTC", DAY, 0, 1), ("BTC", "2024-02-04", 0, 1), ("BTC", "2025-01-01", 0, 1),
    ("BTC", DAY, -1, 1), ("BTC", DAY, 1440, 1), ("BTC", DAY, 1.2, 1),
    ("BTC", DAY, 0, 2), ("BTC", DAY, 0, True),
])
def test_invalid_requests_rejected_before_reading_a_file(tmp_path, args):
    with pytest.raises(ValueError, match="piloto"):
        flow.footprint(tmp_path, *args)


def test_gap_in_book_is_independent_of_trades_and_partial_depth(tmp_path, monkeypatch):
    source = cuts()
    source[2]["book"].update(edges=None, heat=[], obi=None, depth=[[None, None]] * 3)
    panel(tmp_path, monkeypatch, "book", source)
    data = flow.book(tmp_path, "BTC")
    rows = data["series"]
    assert len(rows) == 600 and data["step"] == 2
    assert rows[0]["t"] == JUNE + 1000 and rows[-1]["t"] == JUNE + 600000
    assert rows[0]["heat"] is None and rows[0]["mid"] is None and rows[0]["sync_ms"] is None
    assert rows[0]["delta"] == -1 and rows[1]["delta"] == 3 and rows[1]["cvd"] == 2
    assert rows[1]["heat"] == [[98, 3, 0], [100, 0, 1]] and rows[1]["depth"][2] == [None, 1]
    assert rows[1]["obi"] == .5 and rows[1]["spread_bp"] == 2 and rows[1]["sync_ms"] == 1.5
    assert rows[1]["oi"] is None and "NO EJECUTAR" not in json.dumps(data, allow_nan=False)
    assert rows[2]["heat"] is None and rows[2]["obi"] is None and rows[2]["mid"] == 100
    with pytest.raises(ValueError):
        flow.book(tmp_path, "LINK")


@pytest.mark.parametrize("field,value", [
    ("local", (JUNE + 2001) * 1000), ("exchange", 1735689600000000),
    ("heat", [[100, "<script>", 0]]), ("obi", float("nan")),
])
def test_reject_invalid_clocks_and_non_numeric_cells(tmp_path, monkeypatch, field, value):
    rows = cuts()
    rows[1]["book"][field] = value
    panel(tmp_path, monkeypatch, "book", rows)
    with pytest.raises(ValueError):
        flow.book(tmp_path, "BTC")


@pytest.mark.parametrize("at_root", [True, False])
def test_reject_symlink_escaping_the_approved_root(tmp_path, monkeypatch, at_root):
    path = panel(tmp_path / "outside", monkeypatch, "book", cuts())
    linked = tmp_path / "external" if at_root else tmp_path / "external/L2-0170/0.17.0"
    target = tmp_path / "outside" if at_root else path.parent
    linked.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(target), str(linked))
    else:
        linked.symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError, match="ruta"):
        flow.book(tmp_path / "external", "BTC")
