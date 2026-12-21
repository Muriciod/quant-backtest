"""Un diario de desarrollo real generado sin abrir una serie histórica."""
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

import pytest

from quant_terminal.discovery.alpha.runtime import create
from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.journal import Journal
from quant_terminal.discovery.multi import campaign, composer, contract, report
from quant_terminal.discovery.multi.export import export
from quant_terminal.discovery.workers import initialize


@pytest.fixture(scope="module")
def sealed(tmp_path_factory):
    return _practice(tmp_path_factory.mktemp("multi"), "positive")


def _practice(root, scenario):
    spec = contract.experiment(dict(source="synthetic", scenario=scenario, seed=3050100), "test")
    log = create(root, spec, dict(physical=4, logical=8, ram=16384, available=12000, free=20000), c=contract)
    data = campaign.assemble(spec)
    log.append("prepared", key="panel", identity=dict(config=spec, recipe=contract.RECIPE_SHA,
                                                      hashes=data.hashes, versions=initialize(1)))
    for jobs in campaign.plan(log, spec, campaign.Charges()):
        panel = composer.Panel(data.prefix(jobs[0]["end"]).frames)
        for job in jobs:
            log.append("training", trial=job["key"], task_sha=digest(job), stage=job["stage"], fold=job["fold"])
            row, perf = campaign.evaluate(panel, spec, job)
            campaign.commit(log, None, job, row, perf)
    log.append("report", key="report", detail=report.summary(log, {}))
    log.append("completed", match=None, fingerprint=campaign.fingerprint(log), usage=dict(seconds=60))
    return log, Path(export(log, False)["path"])


def test_all_cash_practice_reconciles_zero_amounts_and_exports_them(tmp_path):
    from quant_terminal.discovery.diagnosis.audit import audit
    from quant_terminal.discovery.diagnosis.share import export_audit
    log, _ = _practice(tmp_path/"multi", "iid")
    data = audit(log.path.parent, log.id)
    assert data["decision"]["cash"] == 3 and data["totals"]["count"] == 0
    result = export_audit(tmp_path/"diagnosis", data)
    amounts = ("gross", "fees", "spread", "slippage", "funding", "liquidation_fee", "net")
    for name in amounts:
        assert D(data["totals"][name]) == 0
        assert all(D(f["costs"][name]) == 0 for f in data["folds"])
    with ZipFile(result["path"]) as z:
        assert b"Bruto 0.000000 y neto 0.000000 USDT" in z.read("resumen.md")
        assert json.loads(z.read("auditoria.json")) == data


def test_audit_reconciles_without_reading_prices_or_touching_sources(sealed, monkeypatch):
    from quant_terminal.discovery.diagnosis.audit import audit
    log, archive = sealed
    before = {p.name: (p.stat().st_mtime_ns, sha256(p.read_bytes()).hexdigest()) for p in log.path.parent.iterdir()}
    monkeypatch.setattr(campaign, "assemble", lambda *_: pytest.fail("Reevaluación de mercado"))
    a = audit(log.path.parent, log.id)
    assert a["result_hash"] == campaign.fingerprint(log)
    assert a["database_sha256"] == before[log.path.name][1] != a["result_hash"]
    assert a["archive_sha256"] == before[archive.name][1]
    assert a["stats"]["done"] == 60 and a["stats"]["proposed"] == 62
    assert a["groups"]["both"]["rule"]["trials"] >= 18
    assert sum(a["first_veto"].values()) == 60-a["stats"]["eligible"]
    assert a["source"] == "synthetic" and len(a["folds"]) == 3
    assert a["totals"]["count"] == sum(f["trades"] for f in a["folds"]) > 0
    assert D(a["max_error"]) < D("1e-16")
    assert str(log.path.parent) not in canonical(a) and log.id not in canonical(a)
    assert before == {p.name: (p.stat().st_mtime_ns, sha256(p.read_bytes()).hexdigest())
                      for p in log.path.parent.iterdir()}


@pytest.mark.parametrize("bad", ["schema", "unfinished", "invalid", "missing", "fingerprint", "payload"])
def test_unreadable_or_unsealed_is_never_a_verdict(tmp_path, sealed, bad):
    from quant_terminal.discovery.diagnosis.audit import audit
    log, archive = sealed
    if bad in ("schema", "unfinished"):
        log = Journal.create(tmp_path, log.meta | dict(schema=17 if bad == "schema" else 1))
        if bad == "schema":
            log.append("completed", fingerprint=digest({}))
    else:
        db = tmp_path / log.path.name
        raw = log.path.read_bytes()
        if bad == "invalid":
            raw = b"not a database"
        if bad == "fingerprint":
            raw = raw.replace(campaign.fingerprint(log).encode(), b"1"*64)
        if bad == "payload":
            raw = raw.replace(log.slots["report"]["sha"].encode(), b"2"*64)
        db.write_bytes(raw)
        if bad != "missing":
            shutil.copyfile(archive, tmp_path / archive.name)
    with pytest.raises(ValueError):
        audit(tmp_path, log.id)


@pytest.mark.parametrize("bad", ["truncated", "missing", "foreign", "escaped", "checksums", "fills"])
def test_compact_zip_must_belong_to_the_same_chain(tmp_path, sealed, bad):
    from quant_terminal.discovery.diagnosis.audit import audit
    log, archive = sealed
    shutil.copyfile(log.path, tmp_path / log.path.name)
    copy = tmp_path / "temp.zip"
    with ZipFile(archive) as src, ZipFile(copy, "w") as z:
        entries = {k: src.read(k) for k in src.namelist() if k != "SHA256SUMS"}
        if bad == "foreign":
            entries["manifest.json"] = canonical(json.loads(entries["manifest.json"]) | dict(chain="1"*64)).encode()
        if bad == "missing":
            del entries["report.json"]
        if bad == "escaped":
            entries["../salida"] = b"unexpected"
        if bad == "fills":
            entries["trades/e0.json"] = b"[]"
        for key, raw in entries.items():
            z.writestr(key, raw)
        z.writestr("SHA256SUMS", "" if bad == "checksums" else
                   "".join(sha256(v).hexdigest()+"  "+k+"\n" for k, v in entries.items()))
    if bad == "truncated":
        copy.write_bytes(copy.read_bytes()[:-10])
    copy.rename(tmp_path / (log.id+".report."+sha256(copy.read_bytes()).hexdigest()[:24]+".zip"))
    with pytest.raises(ValueError):
        audit(tmp_path, log.id)
    assert not (tmp_path.parent / "salida").exists()


def test_independent_short_flow_counts_friction_once_and_checks_funding():
    from quant_terminal.discovery.diagnosis.audit import flows
    trade = dict(qty="-2", entry_ref="100", exit_ref="90", entry_fill="99.98", exit_fill="90.018",
                 entry_fee="0.09998", exit_fee="0.090018", fees="0.189998", gross="20",
                 funding="0.2", spread="0.038", slippage="0.038", liquidation_fee="0", net="19.934002",
                 initial_margin="99.98", reason="vencimiento", signal=0, entry=3600, exit=7200,
                 payments=[dict(at_ms=7200000, rate="0.001", mark="100", cash="0.2")])
    values, error = flows(trade, dict(step=60, profile="flat2"))
    assert values["net"] == D("19.934002") and error == 0
    trade["payments"][0]["at_ms"] = 3600000
    with pytest.raises(ValueError):
        flows(trade, dict(step=60, profile="flat2"))


def test_supplement_distinguishes_duplicates_and_limited_tail():
    from quant_terminal.discovery.diagnosis.audit import _archive_calibration
    from collections import Counter, defaultdict
    table = defaultdict(Counter)
    d = dict(trials=20, proposals=21, proposed=20, pruned=3, eligible=0)
    row = dict(scenario="iid", seed=3055000, candidate=False, cash=3, oracle=False,
               oracle_net=[dict(base=0, adverse=0)]*3, diagnostics=[d]*3)
    _archive_calibration(row, 0, table)
    assert table["iid"]["trials"] == 60 and table["iid"]["proposals"] == 63
    assert table["iid"]["mutations"] == 12 and table["iid"]["complete"] == 51
    assert table["iid"]["unresolved_folds"] == 0


def test_published_cohorts_and_three_independent_accounts_reconcile():
    from quant_terminal.discovery.diagnosis.audit import KNOWN
    data = json.loads(Path("results/discovery-0.32.0/audit.json").read_bytes())
    stats = data["stats"]
    assert data["result_hash"] == KNOWN
    assert stats["done"] == 101100 and stats["proposed"] == 190495
    assert sum(data["first_veto"].values())+stats["eligible"] == stats["done"]
    for field in ("step", "scope", "confirm", "meta", "branches", "model"):
        assert sum(v["eligible"] for v in data["groups"][field].values()) == 775
        assert sum(v["trials"] for v in data["groups"][field].values()) == stats["done"]
    assert sum(f["trades"] for f in data["folds"]) == 203
    assert [f["inner"]["long"] for f in data["folds"]] == [52, 44, 46]
    assert [f["sides"].get("short", 0) for f in data["folds"]] == [0, 0, 42]
    assert sum(D(f["costs"]["net"]) for f in data["folds"]).quantize(D(".01")) == D("-1318.10")
    assert data["decision"]["mean"] == pytest.approx(-.04393654689796981)
    assert sum(v["n"] for v in data["calibration"].values()) == 3400
    assert sum(v["trials"] for v in data["calibration"].values()) == 204000
    assert sum(v["proposals"] for v in data["calibration"].values()) == 208124
    assert all(v["unresolved_folds"] == 0 for v in data["calibration"].values())
