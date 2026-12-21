"""Pruebas de la evidencia publicada. No se permiten regeneraciones de mercado."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.diagnosis import contract as c, panels, share, statistics


def test_published_read_reconciles_all_pairs_and_examples_without_market(tmp_path,monkeypatch):
    monkeypatch.setattr(panels,"generate",lambda *_:pytest.fail("No corresponde simular"))
    data,examples = share.published()
    rows = data["records"]
    assert len(rows)==354 and len(examples)==17
    assert data["decision"]==statistics.assess("pilot",rows)
    assert data["result_hash"]==digest({f"p{i}":x["sha"] for i,x in enumerate(rows)})
    assert data["recipe"]==c.RECIPE_SHA and data["protocol"]==c.PROTOCOL
    assert data["metrics"]["charges"]>=42480
    assert all(statistics.receipt(c.jobs("pilot")[int(i)],e)==rows[int(i)] for i,e in examples.items())
    profile = tmp_path/"discovery"
    report = share.pilot_summary(profile)
    assert report["status"]=="desfavorable" and not report["relative"]
    assert [report["groups"]["strong"][v]["k"] for v in ("old","new")]==[59,105]
    assert [report["groups"]["null"][v]["k"] for v in ("old","new")]==[0,0]
    assert [report["by_case"][case]["new"]["k"] for case in c.RECIPE["strong"]]==[17,27,34,27,0]
    assert not report["ready"] and not report["full"]
    assert {str(e["index"]) for e in report["examples"]}==set(examples)
    for index in (0,16):
        assert share.sample(profile,index)==examples[str(index)]
    result = share.export_pilot(profile,profile/"diagnosis",False,lambda *_:None)
    path = Path(result["path"])
    assert path.stat().st_size<3*1024**2 and sha256(path.read_bytes()).hexdigest()==result["sha256"]
    with ZipFile(path) as z:
        assert json.loads(z.read("decision.json"))==data["decision"]
        assert json.loads(z.read("ejemplos.json"))==examples
        assert len(z.read("pares.csv").splitlines())==709
        assert "lotes.jsonl" not in z.namelist()
    with pytest.raises(ValueError):
        share.export_pilot(profile,profile/"diagnosis",True,lambda *_:None)
    for index in (354,True,-1):
        with pytest.raises(ValueError):
            share.sample(profile,index)


@pytest.mark.parametrize("name",["examples","pilot"])
def test_corrupt_publication_blocks_comparison_and_export(tmp_path,monkeypatch,name):
    for evidence in ("pilot","examples"):
        raw = (share.RESULTS/(evidence+".json")).read_bytes()
        (tmp_path/(evidence+".json")).write_bytes(raw+b" " if name==evidence else raw)
    monkeypatch.setattr(share,"RESULTS",tmp_path)
    profile = tmp_path/"discovery"
    for action,args in ((share.pilot_summary,()),(share.export_pilot,(profile/"diagnosis",False,lambda *_:None)),
                        (share.sample,(0,))):
        with pytest.raises(ValueError,match="alterada"):
            action(profile,*args)
    assert not list(profile.rglob("*.zip"))
