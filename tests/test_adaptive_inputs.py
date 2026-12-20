"""Bloqueos y verificación de cobertura. Los únicos precios de estas pruebas son inventados."""
from dataclasses import replace
from datetime import datetime, UTC
from hashlib import sha256
import json

import pytest

from quant_terminal.discovery.adaptive import inputs as data, panel, runtime
from quant_terminal.discovery.adaptive.contract import ASSETS, RECIPE, experiment, first
from quant_terminal.discovery.futures import sources


@pytest.fixture(scope="module")
def sample():
    return list(panel.synthetic(experiment(dict(source="fictitious"))))


def test_verified_objects_are_reused_without_ever_evaluating_a_return(sample,monkeypatch):
    for name in ("_features","labels","assemble","origins"):
        monkeypatch.setattr(panel,name,lambda *a:pytest.fail("Preflight con etiquetas o predictores"))
    monkeypatch.setattr(data,"first",lambda design:first("demo"))
    monkeypatch.setattr(data,"HOURS",1512)
    monkeypatch.setattr(sources,"history",lambda *args:iter(sample))
    coverage = data.coverage(sample)
    assert [r["symbol"] for r in coverage]==[a+"USDT" for a in ASSETS]
    for row in coverage:
        assert row["contract_1h"]==row["mark_1h"]==1512
        assert row["contract_4h"]==row["mark_4h"]==378
        assert row["vwap_1h_12"]==1501 and row["vwap_4h_24"]==355
        assert row["payments"]==189 and row["proxy"]==row["delayed"]==0
    monkeypatch.setattr(data,"approved",lambda:dict(coverage=coverage))
    assert data.preflight()["months"]==360
    assert all(left is right for left,right in zip(data.verified_series(),sample,strict=True))
    coverage[1]["sha256"]="0"*64
    with pytest.raises(ValueError):
        data.verified_series()


@pytest.mark.parametrize("problem",["missing_asset","reorder","clock","gap","missing_mark","payment","buy","vwap"])
def test_inspector_fails_on_calendar_volume_or_missing_source(sample,monkeypatch,problem):
    monkeypatch.setattr(data,"first",lambda design:first("demo"))
    monkeypatch.setattr(data,"HOURS",1512)
    m,marks,payments = sample[0]
    b = m.candles[3]
    if problem in ("clock","gap","buy"):
        if problem=="clock":
            b = replace(b,timestamp=datetime(2025,1,1,tzinfo=UTC))
        if problem=="buy":
            b = replace(b,taker_buy_base_asset_volume=b.volume+1)
        m = replace(m,candles=m.candles[:3]+(() if problem=="gap" else (b,))+m.candles[4:])
    if problem=="missing_mark":
        marks = marks[:-1]
    if problem=="payment":
        payments = {k:v for k,v in payments.items() if k}
    if problem=="vwap":
        monkeypatch.setattr(panel,"vwap",lambda f,w:f["volume"]*float("nan"))
    series = [(m,marks,payments),*sample[1:]]
    if problem=="missing_asset":
        series.pop()
    if problem=="reorder":
        series.reverse()
    with pytest.raises(ValueError):
        data.coverage(series)


def test_only_the_registered_calendar_and_exact_originals_can_reach_coverage(monkeypatch,tmp_path):
    monkeypatch.setattr(data,"approved",lambda:dict(coverage=[]))
    monkeypatch.setattr(sources,"data_root",lambda:tmp_path)
    monkeypatch.setattr(data,"coverage",lambda *a:pytest.fail("Sin autorización para convertir"))
    with pytest.raises(ValueError,match="originales"):
        data.preflight()
    (tmp_path/"manifest.json").write_bytes(b'{"assets":["BTC"],"records":[]}')
    with pytest.raises(ValueError,match="manifiesto"):
        data.verified_series()
    monkeypatch.setattr(sources,"data_root",lambda:tmp_path/"OI-01")
    with pytest.raises(ValueError,match="permitida"):
        data.verified_series()
    monkeypatch.setattr(sources,"data_root",lambda:tmp_path/"2025")
    with pytest.raises(ValueError,match="permitida"):
        data.verified_series()


def test_modified_or_absent_eligibility_blocks_all_reads(tmp_path,monkeypatch):
    path = tmp_path/"eligibility.json"
    monkeypatch.setattr(data,"ELIGIBILITY",path)
    monkeypatch.setattr(sources,"history",lambda *a:pytest.fail("Leyó sin habilitación"))
    with pytest.raises(ValueError):
        data.preflight()
    raw = json.dumps(dict(assets=ASSETS,approved=True)).encode()
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        data.preflight()
    monkeypatch.setattr(data,"ELIGIBILITY_SHA",sha256(raw).hexdigest())
    with pytest.raises(ValueError):
        data.verified_series()


def test_another_profile_cannot_reserve_a_new_primary(tmp_path,monkeypatch):
    monkeypatch.setattr(data,"approved",lambda:{})
    monkeypatch.setattr(data,"preflight",lambda:dict(months=360))
    monkeypatch.setattr(runtime,"hardware",lambda root:dict(physical=8,logical=16,ram=32000,available=14000,free=24000))
    launched = []
    monkeypatch.setattr(runtime,"launch",lambda sid,token:launched.append(sid))
    params = dict(config={"source":"asd03"},budget=dict(preset="night",profile="intensive"))
    first_app = runtime.Night(tmp_path/"first")
    second_app = runtime.Night(tmp_path/"second")
    first_app.shared = second_app.shared = tmp_path/"guard"
    preview = first_app.request("check",params)
    assert preview["trials"]==720 and preview["budget"]["seconds"]==28800
    assert preview["end"]==RECIPE["designs"]["history"]["outer"][-1]
    assert not launched and not first_app.shared.exists()
    one = first_app.request("start",params)
    for app in (first_app,second_app):
        with pytest.raises(ValueError):
            app.request("start",params)
    with pytest.raises(ValueError,match="Primaria reservada"):
        second_app.request("check",params)
    assert launched==[one["id"]] and not second_app.history()


def test_changed_sources_between_preview_and_click_do_not_spend_primary(tmp_path,monkeypatch):
    app = runtime.Night(tmp_path/"profile")
    app.shared = tmp_path/"guard"
    params = dict(config={"source":"asd03"},budget=dict(preset="night",profile="balanced"))
    monkeypatch.setattr(runtime,"hardware",lambda root:dict(physical=8,logical=16,ram=32000,available=14000,free=24000))
    monkeypatch.setattr(data,"approved",lambda:{})
    monkeypatch.setattr(data,"preflight",lambda:dict(months=360))
    calls = []
    monkeypatch.setattr(runtime,"launch",lambda *args:calls.append(args))
    assert app.request("check",params)["proof"]["months"]==360
    def changed():
        raise ValueError("Cambió un original")
    monkeypatch.setattr(data,"preflight",changed)
    with pytest.raises(ValueError,match="original"):
        app.request("start",params)
    assert not calls and not app.history() and not (app.shared/"primary.ref").exists()


def test_power_cut_before_primary_reservation_recovers_only_the_untouched_journal(tmp_path,monkeypatch):
    hw = dict(physical=8,logical=16,ram=32000,available=14000,free=24000)
    monkeypatch.setattr(runtime,"hardware",lambda root:hw)
    monkeypatch.setattr(data,"approved",lambda:{})
    monkeypatch.setattr(data,"preflight",lambda:dict(months=360))
    launches = []
    monkeypatch.setattr(runtime,"launch",lambda sid,token:launches.append(sid))
    app = runtime.Night(tmp_path/"profile")
    app.shared = tmp_path/"guard"
    config,budget = {"source":"asd03"},dict(preset="night",profile="balanced")
    record = runtime.create(app.root,config,hw,budget)
    assert len(record.events)==1 and not app.shared.exists()
    with runtime.sqlite3.connect(record.path) as db:
        db.execute("DROP TABLE commands")  # Corte después de registrar la receta.
    db.close()
    with pytest.raises(ValueError,match="Primaria reservada"):
        app.request("start",dict(config=config,budget=budget))
    assert app.request("resume",dict(id=record.id))["state"]=="queued"
    marker = app.shared/"primary.ref"
    assert marker.read_text()==record.id and launches==[record.id]
    record = runtime.Journal.load(app.root,record.id)
    record.append("interrupted",usage=dict(seconds=4,cpu=3,peak=50,ram=0))
    marker.unlink()
    with pytest.raises(ValueError,match="Primaria reservada"):
        app.request("resume",dict(id=record.id))
    assert launches==[record.id]


def test_inventory_recounts_all_symbols_and_binds_months_to_panel():
    from quant_terminal.discovery.config import digest
    from research.preflight_0290 import inventory
    entries = {m:dict(key=m.filename,archive=dict(bytes=12)) for m in sources.catalog()}
    rows = [dict(symbol=a+"USDT",sha256=digest([v for m,v in entries.items() if m.asset==a])) for a in ASSETS]
    result = inventory(entries,rows)
    assert result["months"]==result["archives"]==result["checksums"]==360
    assert result["bytes_without_checksums"]==4320
    entries[next(iter(entries))]["key"]="otro"
    with pytest.raises(ValueError,match="huellas"):
        inventory(entries,rows)

    entries.pop(next(iter(entries)))
    with pytest.raises(ValueError,match="360"):
        inventory(entries,rows)


def test_preflight_links_public_records_without_opening_a_market_file(monkeypatch):
    import csv
    from research.preflight_0290 import ROOT,DEST,PARENT
    for name in ("history","manifest","data_root"):
        monkeypatch.setattr(sources,name,lambda *a:pytest.fail("Acceso innecesario a originales"))
    proof = json.loads((DEST/"eligibility.json").read_bytes())
    for k,file in [("coverage_sha256","coverage.csv"),("manifest_sha256","manifest.json"),
                   ("preflight_sha256","preflight.json"),("calibration","calibration.json")]:
        assert sha256((DEST/file).read_bytes()).hexdigest()==proof[k]
    raw = (ROOT/PARENT).read_bytes()
    assert sha256(raw).hexdigest()==RECIPE["input"]["manifest_sha256"]==proof["source_sha256"]
    manifest = json.loads((DEST/"manifest.json").read_bytes())
    original = json.loads(raw)["records"]
    assert len(original)==proof["months"]==len(manifest["records"])==360
    for record,row in zip(original,manifest["records"],strict=True):
        expected = json.dumps(record,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
        assert row==[record["asset"]+"USDT",record["kind"],record["period"],sha256(expected).hexdigest()]
    check = json.loads((DEST/"preflight.json").read_bytes())
    assert check["labels"]==check["returns"]==check["fits"]==check["network_market_bytes"]==0
    assert check["enabled"]==["1h","4h"] and check["verdict"]=="apto" and not check["confirmed"]
    rows = list(csv.DictReader((DEST/"coverage.csv").read_text().splitlines()))
    assert [r["symbol"] for r in rows]==[a+"USDT" for a in ASSETS]
    assert all(r["contract_1h"]==r["mark_1h"]=="17520" and r["contract_4h"]==r["mark_4h"]=="4380"
               and r["payments"]==r["proxy"]=="2190" for r in rows)
    monkeypatch.setattr(data,"PREFLIGHT","a"*40)
    monkeypatch.setattr(data,"ELIGIBILITY_SHA",sha256((DEST/"eligibility.json").read_bytes()).hexdigest())
    assert data.approved()==proof
    assert data.evidence()["preflight_commit"]=="a"*40
