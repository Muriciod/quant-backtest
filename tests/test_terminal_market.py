"""Mercados de la terminal con archivos sintéticos, sin consultar las cachés reales."""

import csv
import gzip
from hashlib import sha256
from io import StringIO
import json
import sys
from zipfile import ZipFile

import pytest

from quant_terminal import market

START = 1_704_067_200_000  # 2024-01-01 00:00 UTC
MINUTE = 60_000
HOUR = 60 * MINUTE
DAY = 24 * HOUR
BTC_GAP = 1_699_574_400_000  # 2023-11-10
PANEL = "results/carry-0.13.0/market.csv.gz"
MIN_INDEX = "results/ofa-preflight-0.15.0/inventory.csv"
OI_INDEX = "results/oi-0.22.0/inventory.csv"
KLINE = ("open_time,open,high,low,close,volume,close_time,quote_volume,count,"
         "taker_buy_volume,taker_buy_quote_volume,ignore")
METRICS = ("create_time,symbol,sum_open_interest,sum_open_interest_value,"
           "count_toptrader_long_short_ratio,sum_toptrader_long_short_ratio,"
           "count_long_short_ratio,sum_taker_long_short_vol_ratio")


def csv_bytes(header, rows):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(header.split(","))
    writer.writerows(rows)
    return stream.getvalue().encode()


def pin(monkeypatch, root, dataset, filename, data):
    target = root / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    monkeypatch.setitem(market._SHA, dataset, sha256(data).hexdigest())
    return target


def panel(monkeypatch, root, *, last=82, extra=()):
    rows = []
    for asset in ("BTC", "ETH", "NEAR", "AVAX", "LINK"):
        for i in range(72):
            stamp = f"2024-01-0{1+i//24} {i%24:02}:00:00"
            paid = stamp + ".019+00:00" if i % 8 == 0 else ""
            close = last if i == 71 else 11+i
            rows.append([asset+"USDT", stamp+"+00:00", 10+i, max(12+i, close), 9+i,
                         close, 2, 2*close, paid, "-0.0001" if paid else ""])
    data = csv_bytes("symbol,time,perp_open,perp_high,perp_low,perp_close,perp_volume,"
                     "perp_quote,paid_at,rate", rows+list(extra))
    return pin(monkeypatch, root, "um-hourly", PANEL, gzip.compress(data))


def archive(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as z:
        z.writestr(path.stem+".csv", csv_bytes(header, rows))
    return sha256(path.read_bytes()).hexdigest(), path.stat().st_size


def minutes(start, count, buy=3):
    return [[t, 10, 12, 9, 11, 4, t+59_999, 42, 3, buy, buy*10, 0]
            for t in range(start, start+count*MINUTE, MINUTE)]


def minute_files(monkeypatch, root, symbol="BTCUSDT"):
    folder = root / "cache/um-0150"
    path = folder / f"{symbol}-1m-2023-11.zip"
    raw = minutes(BTC_GAP-DAY, 3*1440) if symbol == "BTCUSDT" else minutes(BTC_GAP+4*DAY, 1440)
    digest, size = archive(path, KLINE, raw)
    index = [[symbol, "2023-11", "1m", digest, size, ""]]
    if symbol != "BTCUSDT":
        for offset in (0, 720):
            data = json.dumps(minutes(BTC_GAP+4*DAY+offset*MINUTE, 720, buy=1)).encode()
            (folder / f"{symbol}-2023-11-14-{offset}.json").write_bytes(data)
            index.append([symbol, "2023-11-14", "rest", sha256(data).hexdigest(), 0, len(data)])
    data = csv_bytes("symbol,date,kind,sha256,zip_bytes,json_bytes", index)
    pin(monkeypatch, root, "um-minute", MIN_INDEX, data)
    return path


def test_inventory_missing_and_verified_files(monkeypatch, tmp_path):
    local = tmp_path / "cache"
    items = market.inventory(tmp_path, local=local)
    assert len(items) == 3 and not any(i["available"] for i in items)
    assert all(i["missing"] and i["verified"] is None for i in items)
    path = panel(monkeypatch, tmp_path)
    hourly = next(i for i in market.inventory(tmp_path, local=local) if i["id"] == "um-hourly")
    assert hourly["available"] and hourly["bytes"] == path.stat().st_size
    assert hourly["assets"] == ["BTC", "ETH", "NEAR", "AVAX", "LINK"]
    result = market.verify(tmp_path, "um-hourly", local=local)
    assert result["quality"] and result["verified"]
    json.dumps([items, hourly, result], allow_nan=False)
    with pytest.raises(ValueError):
        market.verify(tmp_path, "../market.csv.gz", local=local)


def test_overview_does_not_retain_full_history_or_read_monthly_archives(monkeypatch, tmp_path):
    panel(monkeypatch, tmp_path)
    minute_files(monkeypatch, tmp_path)
    market._panel.cache_clear()
    assert len(market.latest(tmp_path)["ETH"]["closes"]) == 48
    assert market._panel.cache_info().currsize == 0
    original = market._File.payload

    def no_archives(self, path):
        assert path.suffix != ".zip"
        return original(self, path)

    monkeypatch.setattr(market._File, "payload", no_archives)
    minute = next(i for i in market.inventory(tmp_path, local=tmp_path/"cache") if i["id"] == "um-minute")
    assert minute["available"] and minute["verified"] is None


def test_last_prices_and_centered_utc_window(monkeypatch, tmp_path):
    panel(monkeypatch, tmp_path)
    latest = market.latest(tmp_path)
    assert len(latest) == 5
    assert latest["LINK"]["closes"] == list(range(35, 83))
    assert (latest["BTC"]["price"], latest["BTC"]["t"]) == (82, START+71*HOUR)
    view = market.read(tmp_path, "ETH", "1h", "2024-01-02", limit=5)
    assert view["index"] == 2
    assert [b["t"] for b in view["bars"]] == [START+i*HOUR for i in (22, 23, 24, 25, 26)]
    assert [b["vwap"] for b in view["bars"]][1:4] == [22.5, 35, 35.5]
    assert [b["funding"] for b in view["bars"]] == [None, None, -0.0001, None, None]
    assert view["bars"][2]["paid_at"] == START+DAY+19
    assert all(b["delta"] is None and b["cvd"] is None for b in view["bars"])
    assert view["notes"]["delta"] and view["source"]
    json.dumps(view, allow_nan=False)


def test_replay_never_serializes_future_and_ema_uses_full_prefix(monkeypatch, tmp_path):
    panel(monkeypatch, tmp_path)
    params = dict(asset="BTC", interval="1h", date="2024-01-01", causal=True,
                  timestamp_ms=START+19*HOUR, limit=3)
    before = market.read(tmp_path, **params)
    assert before["index"] == 2 and before["bars"][-1]["t"] == START+19*HOUR
    assert [b["ema"] for b in before["bars"]] == [None, None, pytest.approx(21.9186505261)]
    assert (before["previous_ms"], before["next_ms"]) == (START+18*HOUR, START+20*HOUR)
    panel(monkeypatch, tmp_path, last=5000)
    assert market.read(tmp_path, **params)["bars"] == before["bars"]
    assert market.read(tmp_path, **dict(params, limit=1))["bars"] == before["bars"][-1:]


@pytest.mark.parametrize("interval,high,close,volume,vwap,paid", [
    ("4h", 15, 14, 8, 12.5, START+19), ("1d", 35, 34, 48, 22.5, START+16*HOUR+19),
])
def test_only_completed_utc_buckets(monkeypatch, tmp_path, interval, high, close, volume, vwap, paid):
    panel(monkeypatch, tmp_path)
    view = market.read(tmp_path, "AVAX", interval, "2024-01-01", causal=True)
    bar, = view["bars"]
    assert [bar[k] for k in ("t", "o", "h", "l", "c", "v", "vwap", "paid_at")] == [
        START, 10, high, 9, close, volume, vwap, paid]


@pytest.mark.parametrize("params", [
    dict(asset="../BTC"), dict(interval="2h"), dict(date="2025-01-01"), dict(date="2026-01-01"),
    dict(date="2024-02-30"), dict(date="20240101"), dict(interval="1m", date="2024-03-01"),
    dict(timestamp_ms=1_735_689_600_000), dict(timestamp_ms=START+1), dict(timestamp_ms=True),
    dict(causal="false"), dict(limit=True), dict(limit=0), dict(limit=2001),
])
def test_reject_invalid_arguments_before_opening_files(tmp_path, params):
    request = dict(asset="BTC", interval="1h", date="2024-01-01")
    with pytest.raises(ValueError, match="Activo|Intervalo|Ventana|UTC|cobertura"):
        market.read(tmp_path, **(request | params))


def test_reserved_rows_rejected_even_if_rehashed(monkeypatch, tmp_path):
    bad = ["LINKUSDT", "2025-01-01 00:00:00+00:00", 1, 1, 1, 1, 1, 1, "", ""]
    panel(monkeypatch, tmp_path, extra=[bad])
    with pytest.raises(ValueError, match="2025|reserv"):
        market.latest(tmp_path)


def test_changed_same_size_source_rejected_after_cache_hit(monkeypatch, tmp_path):
    path = panel(monkeypatch, tmp_path)
    market.latest(tmp_path)
    data = path.read_bytes()
    path.write_bytes(bytes([data[0] ^ 1])+data[1:])
    with pytest.raises(ValueError, match="SHA"):
        market.latest(tmp_path)
    with pytest.raises(ValueError, match="SHA"):
        market.verify(tmp_path, "um-hourly")
    hourly = next(row for row in market.inventory(tmp_path) if row["id"] == "um-hourly")
    assert not hourly["available"] and "SHA" in hourly["missing"]


def test_reject_directory_symlink_even_with_correct_hash(monkeypatch, tmp_path):
    outside = tmp_path / "outside"
    panel(monkeypatch, outside)
    project = tmp_path / "project"
    project.mkdir()
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(outside / "results"), str(project / "results"))
    else:
        (project / "results").symlink_to(outside / "results", target_is_directory=True)
    with pytest.raises(ValueError):
        market.latest(project)
    assert not any(i["available"] for i in market.inventory(project))


def test_minute_delta_cvd_and_gap_preserved(monkeypatch, tmp_path):
    path = minute_files(monkeypatch, tmp_path)
    local = tmp_path / "cache"
    assert market.verify(tmp_path, "um-minute", local=local)["verified"]
    view = market.read(tmp_path, "BTC", "5m", "2023-11-11", limit=5, local=local)
    last, first, second = view["bars"][1:4]
    assert last["cvd"] == 2880 and first["gap"] and first["ema"] is None
    assert first["delta"] == first["cvd"] == 10 and second["cvd"] == 20
    assert first["vwap"] == 10.5 and first["v"] == 20
    assert view["previous_ms"] == BTC_GAP-5*MINUTE
    recorded = market.read(tmp_path, "BTC", "1m", "2023-11-09", limit=1, local=local,
                           causal=True, timestamp_ms=BTC_GAP-MINUTE)
    assert recorded["next_ms"] == BTC_GAP+DAY
    assert recorded["bars"][0]["cvd"] == 2880
    with pytest.raises(ValueError):
        market.read(tmp_path, "BTC", "1m", "2023-11-10", local=local)
    path.write_bytes(b"truncado")
    with pytest.raises(ValueError):
        market.read(tmp_path, "BTC", "5m", "2023-11-11", local=local)


def test_approved_rest_replaces_entire_affected_day(monkeypatch, tmp_path):
    minute_files(monkeypatch, tmp_path, "ETHUSDT")
    local = tmp_path / "cache"
    bars = market.read(tmp_path, "ETH", "15m", "2023-11-14", local=local)["bars"]
    assert len(bars) == 96 and bars[0]["delta"] == -30 and bars[-1]["cvd"] == -2880
    (local / "um-0150/ETHUSDT-2023-11-14-720.json").unlink()
    with pytest.raises(ValueError):
        market.read(tmp_path, "ETH", "15m", "2023-11-14", local=local)


def test_oi_raw_quantity_delay_gaps_and_no_unproven_oi_in_replay(monkeypatch, tmp_path):
    panel(monkeypatch, tmp_path)
    local = tmp_path / "cache"
    path = local / "oi-0220/BTCUSDT-metrics-2024-01-01.zip"
    rows = [[f"2024-01-01 0{i}:30:00", "BTCUSDT", q, 900, 1, 1, 1, 1]
            for i, q in ((0, 10), (1, 0), (3, 11))]
    digest, size = archive(path, METRICS, rows)
    data = csv_bytes("symbol,day,listed,sha256,zip_bytes,usable",
                     [["BTCUSDT", "2024-01-01", "True", digest, size, 2]])
    pin(monkeypatch, tmp_path, "um-oi", OI_INDEX, data)
    assert market.verify(tmp_path, "um-oi", local=local)["verified"]
    args = (tmp_path, "BTC", "1h", "2024-01-01")
    bars = market.read(*args, limit=4, local=local)["bars"]
    assert [b["oi"] for b in bars] == [10, None, None, 11]
    assert bars[0]["oi_at"] == START+30*MINUTE
    assert market.read(*args, local=local, causal=True)["bars"][0]["oi"] is None
    path.write_bytes(b"alterado")
    with pytest.raises(ValueError, match="SHA"):
        market.read(*args, local=local)
    assert market.read(*args, local=local, causal=True)["bars"][0]["oi"] is None


@pytest.mark.parametrize("date", ["2025-01-01", "2025-12-31", "2026-01-01", "../../etc"])
def test_catalog_cannot_redirect_to_reserved_or_unlisted_paths(monkeypatch, tmp_path, date):
    row = ["BTCUSDT", date, "True", "0"*64, 100, 0]
    data = csv_bytes("symbol,day,listed,sha256,zip_bytes,usable", [row])
    pin(monkeypatch, tmp_path, "um-oi", OI_INDEX, data)
    with pytest.raises(ValueError, match="cobertura"):
        market.verify(tmp_path, "um-oi", local=tmp_path / "cache")
