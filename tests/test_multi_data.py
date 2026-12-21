"""Contratos de datos ASD-05 con calendarios artificiales, sin red."""
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
import pytest

from quant_terminal.discovery.multi import data
from research import sources_0310 as acquisition


def fixture(item, replace=None, skip=0):
    step = item.minutes*60000
    start = item.ms
    lines = [data.sources.HEADER]
    for i in range(skip, (24 if item.day else item.hours)*60//item.minutes):
        t = start+i*step
        row = f"{t},10,11,9,10,1,{t+step-1},10,1,0.5,5,0"
        if i == 2 and replace:
            row = row.replace(*replace)
        lines.append(row)
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        archive.writestr(item.filename[:-3]+"csv", "\n".join(lines))
    raw = stream.getvalue()
    return raw, f"{sha256(raw).hexdigest()}  {item.filename}".encode()


def test_allowlist():
    assert len(acquisition.ALLOWED) == 960
    assert acquisition.PASS*6+acquisition.RECOVERY*2 < acquisition.LIMIT
    assert "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/5m/BTCUSDT-5m-2021-01.zip" in acquisition.ALLOWED
    for value in ("2020-01", "2023-01", "2025-01", "2026-01", "2022-13", "../2021-01"):
        with pytest.raises(ValueError):
            data.Subhour("BTC", "klines", value, 5)
    for args in [("XYZ", "klines", "2021-01", 5), ("BTC", "fundingRate", "2022-01", 5),
                 ("BTC", "klines", "2021-01", 1), ("BTC", "markPriceKlines", "2021-01", True)]:
        with pytest.raises(ValueError):
            data.Subhour(*args)


@pytest.mark.parametrize("minutes", [5, 15])
def test_decode(minutes):
    item = next(data.catalog(minutes))
    raw, proof = fixture(item)
    candles = data.decode(item, raw, proof)
    assert len(candles["close"]) == 31*24*60//minutes
    assert candles["buy"][0] == .5 and candles["volume"][0] == 1
    with pytest.raises(ValueError, match="CHECKSUM"):
        data.decode(item, raw+b"0", proof)
    with pytest.raises(ValueError, match="CHECKSUM"):
        data.decode(item, raw, proof+b"1")


@pytest.mark.parametrize("replacement", [
    ("1609459800000", "1735689600000"), ("1609459800000", "1609459500000"),
    ("1609460099999", "1609460100000"), (",11,", ",8,"), (",11,", ",NaN,"),
    (",0.5,5,", ",2,5,"), (",0.5,5,", ",0.5,11,"), (",10,1,0.5", ",20,1,0.5"),
])
def test_invalid_rows(replacement):
    item = next(data.catalog(5))
    with pytest.raises(ValueError):
        data.decode(item, *fixture(item, replacement))


def test_missing_day():
    month = next(data.catalog(5))
    day = data.replace(month, day=1)
    assert "/daily/klines/BTCUSDT/5m/BTCUSDT-5m-2021-01-01.zip" in day.url
    assert day.api.endswith("startTime=1609459200000&endTime=1609545599999&limit=288")
    with pytest.raises(ValueError):
        data.replace(month, day=32)
    raw, proof = fixture(month)
    rows = data._csv(month, raw, proof)
    extra = rows[:288]

    def fetch(item, suffix):
        assert item == day
        return json.dumps(extra).encode() if suffix == ".json" else None

    assert data._fill(month, rows[1:], fetch) == rows
    extra[1] = extra[1][:1]+["8"]+extra[1][2:]
    with pytest.raises(ValueError, match="Discrepancia"):
        data._fill(month, rows[1:], fetch)
    extra.pop()
    with pytest.raises(ValueError, match="incompleto"):
        data._fill(month, rows[1:], fetch)


def test_verified_daily_only_for_missing_clocks():
    month = data.Subhour("BTC", "markPriceKlines", "2021-01", 5)
    day = data.replace(month, day=1)
    zip_day, checksum = fixture(day)
    pair = fixture(month, skip=288)
    asked = []

    def fetch(item, suffix):
        asked.append((item, suffix))
        return checksum if suffix else zip_day

    with pytest.raises(ValueError, match="Cantidad"):
        data.decode(month, *pair)
    frame = data.decode(month, *pair, fetch)
    assert asked == [(day, ".CHECKSUM"), (day, "")]
    assert len(frame["mark_open"]) == 8928
    assert np.all(frame["mark_low"] == 9)


@pytest.mark.parametrize("factor", [3, 4, 12])
def test_complete_blocks_only(factor):
    a = np.arange(2*factor, dtype=float)[:, None]
    f = dict(open=a+1, high=a+3, low=a, close=a+2, volume=a, mark_close=a+4,
             funding=np.zeros_like(a), funding_delay_ms=np.zeros_like(a))
    f["funding"][0] = -.001
    f["funding_delay_ms"][0] = 9
    grouped = data.aggregate(f, factor)
    expected = dict(open=1, high=factor+2, low=0, close=factor+1, volume=sum(range(factor)),
                    mark_close=factor+3, funding=-.001, funding_delay_ms=9)
    for name, value in expected.items():
        assert grouped[name][0, 0] == value
    f["close"][-1] += 80
    assert data.aggregate(f, factor)["close"][0, 0] == factor+1
    with pytest.raises(ValueError):
        data.aggregate({k: v[:-1] for k, v in f.items()}, factor)
    with pytest.raises(ValueError, match="alineación"):
        data.aggregate(f | {"close": a[:factor]}, factor)
    f["funding"][1] = -.001
    with pytest.raises(ValueError, match="Pago"):
        data.aggregate(f, factor)


def test_source_integrity(tmp_path, monkeypatch):
    month = next(data.catalog(5))
    body, proof = fixture(month)
    records = [{"originals": [data.record(month, "", body), data.record(month, ".CHECKSUM", proof)]}]
    monkeypatch.setattr(data, "catalog", lambda step: [month])
    monkeypatch.setattr(data, "data_root", lambda: tmp_path)
    data.path(tmp_path, month, "").write_bytes(body)
    data.path(tmp_path, month, ".CHECKSUM").write_bytes(proof)
    manifest = {"minutes": [5, 15, 60, 240], "records": records}
    assert len(list(data._archives(manifest))) == 1
    data.path(tmp_path, month, "").write_bytes(body+b"0")
    with pytest.raises(ValueError, match="original"):
        list(data._archives(manifest))


def test_budget_survives_restart(tmp_path, monkeypatch):
    item = next(data.catalog(5))
    ledger = acquisition.Acquisition(tmp_path)
    ledger.log("request", url=item.url, network=acquisition.LIMIT)
    monkeypatch.setattr(acquisition, "build_opener", lambda *a: pytest.fail("Solicitud inesperada"))
    with pytest.raises(acquisition.Exhausted):
        acquisition.Acquisition(tmp_path).fetch(item, ".CHECKSUM")


def test_only_verified_source(monkeypatch, tmp_path):
    source = tmp_path/"eligibility.json"
    source.write_text('{"id":"ASD-05"}')
    monkeypatch.setattr(data, "ELIGIBILITY", source)
    monkeypatch.setattr(data.inputs, "preflight", lambda: pytest.fail("Leyó sin autorización"))
    with pytest.raises(ValueError):
        data.preflight()
