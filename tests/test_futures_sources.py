"""Los archivos de frontera son inventados. La suite no busca precios ni usa red."""
from datetime import datetime, UTC
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from quant_terminal.discovery.futures import sources as src
from research import sources_0280 as importer


def bars(item):
    return [[item.ms+i*3600000, "10", "11", "9", "10", "305000", item.ms+(i+1)*3600000-1,
             "3050000", 100, "2000", "20000", "0"] for i in range(item.hours)]


def funding(item, shift=0):
    return [dict(fundingTime=item.ms+shift+i*3600000, symbol=item.symbol, fundingRate="0.00010000",
                 markPrice="10") for i in range(0,item.hours,8)]


def zipped(item, rows, header="", extra=False):
    buf = BytesIO()
    with ZipFile(buf,"w") as z:
        lines = [",".join(map(str,r)) for r in rows]
        z.writestr(item.filename[:-3]+"csv", header+"\n".join(lines)+"\n")
        if extra:
            z.writestr("../2025.csv","ficticio")
    data = buf.getvalue()
    return data, f"{sha256(data).hexdigest()}  {item.filename}\n".encode()


def test_strict_complete_month_and_bounded_official_urls():
    records = list(src.catalog())
    assert len(set(records)) == 360
    first = src.Month("BTC","klines","2021-01")
    last = src.Month("LINK","fundingRate","2022-12")
    assert first.hours == 744 and first.ms == 1609459200000
    assert first.url == "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2021-01.zip"
    assert first.api.endswith("symbol=BTCUSDT&interval=1h&startTime=1609459200000&endTime=1612137599999&limit=1000")
    assert last.api.endswith("symbol=LINKUSDT&startTime=1669852800000&endTime=1672531199999&limit=1000")
    assert all(r.api.startswith("https://fapi.binance.com/fapi/v1/") and r.ms >= first.ms and
               r.ms+r.hours*3600000 <= 1672531200000 and "limit=1000" in r.api for r in records)
    assert last.url.endswith("/fundingRate/LINKUSDT/LINKUSDT-fundingRate-2022-12.zip")


@pytest.mark.parametrize("period", ["2020-12","2023-01","2024-01","2025-03","2026-03","2021-00","2021-2",
                                   "2022-12/../2025","2022-01.csv","2022-13",None])
def test_exclude_unregistered_period_and_symbol(period):
    with pytest.raises(ValueError):
        src.Month("BTC","klines",period)
    for a,k in (("SOL","klines"),("ETH","metrics"),("LINK","klines/1m"),("../ETH","klines")):
        with pytest.raises(ValueError):
            src.Month(a,k,"2022-01")


def test_headerless_zip_with_checksum_is_equivalent_to_a_single_rest_page():
    item = src.Month("ETH","klines","2022-02")
    rows = bars(item)
    raw, check = zipped(item, rows)
    out = src.archive(item, raw, check)
    assert len(out) == 672 and out == src.rest(item, json.dumps(rows).encode())
    assert out[0].timestamp == datetime(2022,2,1,tzinfo=UTC)
    header = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore\n"
    assert out == src.archive(item, *zipped(item, rows, header))
    for data, official in ((raw+b"x",check), (raw,b"fake"), zipped(item, rows, extra=True),
                           zipped(item, rows, "wrong,header\n")):
        with pytest.raises(ValueError):
            src.archive(item,data,official)


@pytest.mark.parametrize("index,value", [(0,1735689600000), (0,1643673600000000), (6,0), (5,"0"), (7,"3355000.011"),
                                          (7,"NaN"), (2,"8"), (8,0), (1,"Infinity")])
def test_reject_mixed_units_activity_gaps_quote_and_range(index,value):
    item = src.Month("ETH","klines","2022-02")
    rows = bars(item)
    rows[5][index] = value
    for malformed in (rows, rows[:-1], [rows[0], *rows]):
        with pytest.raises(ValueError):
            src.rest(item,json.dumps(malformed).encode())


def test_mark_is_not_traded_volume():
    item = src.Month("AVAX","markPriceKlines","2022-01")
    rows = bars(item)
    for r in rows:
        r[5] = r[7] = "0"
    values = src.rest(item,json.dumps(rows).encode())
    assert values[0].volume == 0 and values[0].quote_asset_volume is None
    rows[3][0] = rows[2][0]
    with pytest.raises(ValueError):
        src.rest(item,json.dumps(rows).encode())


def test_funding_verifies_rate_clock_interval_and_provenance():
    item = src.Month("BTC","fundingRate","2022-01")
    rows = funding(item,59999)
    content = [[r["fundingTime"],8,r["fundingRate"]] for r in rows]
    ziprows = src.archive(item,*zipped(item,content, "calc_time,funding_interval_hours,last_funding_rate\n"))
    parsed = src.rest(item,json.dumps(rows).encode())
    assert src.combine(item,ziprows,parsed)[0].mark == 10
    assert src.combine(item,ziprows,None)[0].mark is None
    assert src.combine(item,None,parsed) == parsed
    for patch in ({"fundingRate":"-1"}, {"symbol":"BTC"}, {"markPrice":"NaN"}, {"fundingTime":item.ms+60000}):
        with pytest.raises(ValueError):
            src.rest(item,json.dumps([rows[0]|patch,*rows[1:]]).encode())
    rows[0]["fundingRate"] = "0.0002"
    with pytest.raises(ValueError):
        src.combine(item,ziprows,src.rest(item,json.dumps(rows).encode()))
    content[0][1] = 4
    with pytest.raises(ValueError):
        src.archive(item,*zipped(item,content))


def test_coverage_prefers_common_universe_and_then_longer_history():
    valid = set(src.catalog())
    assert src.choose(valid) == ("full",["BTC","ETH","NEAR","AVAX","LINK"])
    valid.remove(src.Month("NEAR","markPriceKlines","2021-10"))
    assert src.choose(valid) == ("short",["BTC","ETH","NEAR","AVAX","LINK"])
    valid.remove(src.Month("NEAR","fundingRate","2022-01"))
    assert src.choose(valid) == ("full",["BTC","ETH","AVAX","LINK"])
    valid.remove(src.Month("ETH","klines","2022-02"))
    assert src.choose(valid) == (None,[])


def test_manifest_and_bytes_rechecked_without_untrusted_paths(tmp_path):
    item = src.Month("ETH","klines","2022-02")
    payload,checksum = zipped(item,bars(item))
    files = [src.cache_file(tmp_path,item,s) for s in ("zip","check")]
    for f,raw in zip(files,(payload,checksum)):
        f.write_bytes(raw)
    record = src.record(item,payload,checksum,None,True)
    assert len(src.load_month(tmp_path,item,record)) == 672
    with pytest.raises(ValueError):
        src.load_month(tmp_path,item,record | {"path":"../2025.csv"})
    files[0].write_bytes(payload+b"changed")
    with pytest.raises(ValueError):
        src.load_month(tmp_path,item,record)
    raw = b'{"period":"2025-01"}'
    (tmp_path/"manifest.json").write_bytes(raw)
    with pytest.raises(ValueError,match="manifiesto"):
        src.manifest(tmp_path,dict(sha256="0"*64,design="full",assets=["BTC","ETH"]))
    with pytest.raises(ValueError):
        src.manifest(tmp_path,dict(sha256=sha256(raw).hexdigest(),design="full",assets=["BTC","ETH"]))


def test_reject_redirected_original_and_reserved_locations(tmp_path):
    item = src.Month("LINK","fundingRate","2022-12")
    for sub in ("OneDrive","2023","2024","2025","2026","market-data",".git","OI-01"):
        with pytest.raises(ValueError):
            src.cache_file(tmp_path/sub,item,"zip")
    original = tmp_path/"ficticio"
    original.write_bytes(b"ficticio")
    src.cache_file(tmp_path,item,"zip").hardlink_to(original)
    with pytest.raises(ValueError):
        src.cache_file(tmp_path,item,"zip")


def test_attempt_reserved_before_fetch_and_accounted_even_on_error(tmp_path):
    item = src.Month("ETH","klines","2021-01")
    ledger = importer.Transfers(tmp_path)
    def rejected(url, limit):
        assert url == item.url and (tmp_path/"requests.jsonl").is_file()
        raise OSError("simulado")
    with pytest.raises(OSError):
        ledger.get(item,"zip",rejected)
    assert ledger.downloaded == importer.MAX_PAYLOAD and ledger.copied == 0
    ledger.downloaded = 2*1024**3-5
    with pytest.raises(importer.Exhausted):
        ledger.get(item,"zip",lambda *args: pytest.fail("no se debe descargar"))
    ledger.copied = 512*1024**2
    with pytest.raises(importer.Exhausted):
        ledger.save(item,"check",b"check",local=True)
    ledger.cached = 4*1024**3
    with pytest.raises(importer.Exhausted):
        ledger.save(item,"check",b"check")


def test_interrupted_preflight_does_not_reset_counts_or_trust_altered_files(tmp_path):
    item = src.Month("BTC","fundingRate","2022-02")
    ledger = importer.Transfers(tmp_path)
    ledger.get(item,"check",lambda *args:b"abc")
    ledger.save(item,"check",b"abc",local=True)
    reopened = importer.Transfers(tmp_path)
    assert reopened.downloaded == reopened.copied == reopened.cached == 3
    assert reopened.requests == 1 and reopened.fetch(item,"check") == b"abc"
    src.cache_file(tmp_path,item,"check").write_bytes(b"def")
    with pytest.raises(ValueError):
        reopened.fetch(item,"check")


def test_unbounded_requests_and_redirects_never_reach_network():
    for url in ("https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT",
                "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2025-01.zip"):
        with pytest.raises(ValueError):
            importer.download(url,1)
    with pytest.raises(ValueError):
        importer.ClosedRedirect().redirect_request(None,None,None,None,None,"other")


def test_full_replacement_excludes_invalid_archive_instead_of_splicing(monkeypatch,tmp_path):
    item = src.Month("ETH","klines","2021-01")
    raw, check = zipped(item,bars(item)[:-2])
    ledger = importer.Transfers(tmp_path)
    ledger.local = set()
    values = {"zip":raw, "check":check, "rest":json.dumps(bars(item)).encode()}
    monkeypatch.setattr(ledger,"fetch",lambda _item,part: values[part])
    record,row = importer._inspect(item,ledger)
    assert "archive" not in record and row["source"] == "REST" and row["rows"] == 744
    assert "ZIP" in row["notes"] and record["rest"]["sha256"] == sha256(values["rest"]).hexdigest()


def test_fixed_offline_campaign_refuses_missing_inputs_before_training(tmp_path,monkeypatch):
    from quant_terminal.discovery.futures import contract, panel
    from quant_terminal.discovery.runtime import DiscoveryRuntime
    pinned = dict(assets=["BTC","ETH"],design="short",sha256="1"*64)
    monkeypatch.setattr(contract,"HISTORY",pinned)
    monkeypatch.setattr(src,"data_root",lambda:tmp_path/"absent")
    for patch in (dict(seed=0),dict(assets=["ETH","BTC"]),dict(design="full"),dict(trials=15),
                  dict(horizon=5),dict(scenario="positive"),dict(start=0),dict(interval="5m")):
        with pytest.raises(ValueError):
            contract.experiment({"source":"asd02"}|patch)
    options = contract.options()
    assert options["history"] == pinned and not options["available"]
    with pytest.raises(ValueError,match="originales"):
        panel.prepare({"source":"asd02"},tmp_path)
    service = DiscoveryRuntime(tmp_path/"sessions")
    with pytest.raises(ValueError,match="originales"):
        service.request("start",{"config":{"source":"asd02"}},tmp_path)
    assert not service.root.exists()


def test_reproduction_lock_is_shared_across_profiles(tmp_path,monkeypatch):
    from quant_terminal.discovery.futures import contract
    from quant_terminal.discovery.runtime import DiscoveryRuntime
    from quant_terminal.discovery.journal import acquire
    pinned = dict(assets=["BTC","ETH"],design="short",sha256="1"*64)
    monkeypatch.setattr(contract,"HISTORY",pinned)
    monkeypatch.setattr(src,"data_root",lambda:tmp_path/"data")
    monkeypatch.setattr(src,"available",lambda *_:True)
    lock = acquire(tmp_path/"replays")
    service = DiscoveryRuntime(tmp_path/"other")
    try:
        with pytest.raises(ValueError,match="Otra ventana"):
            service.request("start",{"config":{"source":"asd02"}},tmp_path)
    finally:
        lock.close()
        service.close()


def test_published_inventory_has_one_whole_source_for_each_bound_month():
    import csv
    from quant_terminal.discovery.futures.contract import HISTORY
    root = Path(__file__).resolve().parents[1]/"results"/"discovery-0.28.0"
    verdict = json.loads((root/"preflight.json").read_bytes())
    raw = (root/"manifest.json").read_bytes()
    assert sha256(raw).hexdigest() == HISTORY["sha256"] == verdict["sha256"]
    assert verdict["valid"] == verdict["attempted"] == 360 and verdict["design"] == "full"
    with (root/"coverage.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 360 and all(r["expected"] == r["rows"] for r in rows)
    assert sum(int(r["proxy"]) for r in rows) == 10950
    assert sum(r["source"] == "REST" for r in rows) == 14
    for m, row, entry in zip(src.catalog(),rows,json.loads(raw)["records"],strict=True):
        assert (row["symbol"],row["period"],row["kind"]) == (m.symbol,m.period,m.kind)
        assert (entry["asset"],entry["period"],entry["kind"]) == (m.asset,m.period,m.kind)
        if "rest" in entry:
            assert entry["rest"]["url"] == m.api
        if "archive" in entry:
            assert entry["archive"]["url"] == m.url
        assert set(entry).issubset({"asset","period","kind","archive","rest"})
        assert int("rest" in entry)+int("archive" in entry) == 1+int(m.funding)
