from hashlib import sha256
from pathlib import Path
import json
from zipfile import ZipFile

import pytest

from quant_terminal.discovery.journal import Limit


def verify_zip(info, private=""):
    p = Path(info["path"])
    assert p.stat().st_size==info["bytes"] and p.suffix==".zip"
    assert sha256(p.read_bytes()).hexdigest()==info["sha256"]
    with ZipFile(p) as z:
        assert z.testzip() is None
        names = z.namelist()
        assert len(names)==len(set(names))
        hashes = {line.split("  ")[1]:line.split("  ")[0] for line in z.read("SHA256SUMS").decode("ascii").splitlines()}
        assert set(hashes)==set(names)-{"SHA256SUMS"}
        for k,h in hashes.items():
            raw = z.read(k)
            assert sha256(raw).hexdigest()==h
            assert not k.startswith("/") and ".." not in k and b"\\Users\\" not in raw and b"OneDrive/" not in raw
            if private:
                assert private not in p.name and private.encode() not in raw
        assert "resumen.md" in names and "decision.json" in names and "configuracion.json" in names
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["result_hash"]==info["result_hash"]
        return names,json.loads(z.read("decision.json"))


def test_archived_report_has_its_own_export_and_requires_verified_inputs(tmp_path,monkeypatch):
    from quant_terminal.discovery.diagnosis import share
    data = share.archive()
    assert data["totals"]["count"]==203
    result = share.export_audit(tmp_path,data)
    names, decision = verify_zip(result)
    assert "cierres-por-corte.csv" in names and "pares.csv" not in names
    assert not decision["candidate"]
    assert share.export_audit(tmp_path,data)==result
    path = Path(result["path"])
    with path.open("ab") as f:
        f.write(b"alterado")
    with pytest.raises(ValueError):
        share.export_audit(tmp_path,data)
    monkeypatch.setattr(share,"RESULTS",tmp_path)
    (tmp_path/"audit.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        share.archive()


def test_export_refuses_insufficient_reserve(tmp_path,monkeypatch):
    from quant_terminal.discovery.diagnosis import share
    from types import SimpleNamespace
    monkeypatch.setattr(share.shutil,"disk_usage",lambda _:SimpleNamespace(free=8192*2**20))
    with pytest.raises(Limit):
        share.export_audit(tmp_path,share.archive())
    assert not list(tmp_path.glob("*.zip"))


def test_foreign_zip_renamed_to_expected_prefix_is_not_a_valid_report(tmp_path):
    from quant_terminal.discovery.diagnosis import share
    original = Path(share.export_audit(tmp_path,share.archive())["path"])
    folder = tmp_path/"another"
    folder.mkdir()
    bad = folder/"other.zip"
    with ZipFile(bad,"w") as z:
        z.writestr("manifest.json","{}")
    bad.rename(folder/(original.stem[:-24]+sha256(bad.read_bytes()).hexdigest()[:24]+".zip"))
    with pytest.raises(ValueError):
        share.export_audit(folder,share.archive())


def check_session(client,sid):
    from quant_terminal.discovery.diagnosis import share
    log = client._load(sid,True)
    p = dict(id=sid)
    result = client.request("report",p)
    assert len(result["examples"])==3
    progress = []
    for full in (False,True):
        info = client.request("export",p|dict(full=full))
        assert info==client.request("export",p|dict(full=full))
        assert info["result_hash"]==log.events[-1]["fingerprint"]
        names,decision = verify_zip(info,sid)
        assert decision["groups"]==result["groups"]
        assert decision["ready"] is False
        assert {"pares.csv","escenarios.csv","ejemplos.json","protocolo.md","receta.json","referencia.json"}<=set(names)
        assert ("lotes.jsonl" in names)==full and ("controles.jsonl" in names)==full
        if not full:
            assert info["bytes"] < 800000
        else:
            with ZipFile(info["path"]) as z:
                lines = [json.loads(x) for x in z.read("lotes.jsonl").splitlines()]
                assert sum(len(r["trials"]) for r in lines)==360
            assert info==share.export_session(log,True,lambda k,n:progress.append((k,n)))
    assert progress[-1][0]==progress[-1][1]
    assert client.request("transfer",{})["state"]=="completed"
    return info
