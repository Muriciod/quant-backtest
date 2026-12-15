import csv
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from research.register_0230 import SOURCES

BASE = Path("results/research-audit-0.23.0")


def read(name):
    with (BASE/name).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_audit_links_each_projection_and_version():
    parents = read("hypotheses.csv")
    ids = {row["id"] for row in parents}
    reuse = read("reuse.csv")
    assert len(ids) == len(parents) == 34
    assert {i for row in reuse for i in row["ids"].split()} == ids
    for row in reuse:
        for key in row["ids"].split():
            versions = next(p["version"] for p in parents if p["id"] == key)
            assert row["version"] in versions.split()
    assert "pressure" in next(r["ids"] for r in reuse if r["version"] == "0.6.0").split()
    assert {row["version"] for row in reuse} == {"0.4.1"} | {f"0.{n}.0" for n in range(1, 23)}
    sources = read("archive/sources.csv")
    assert [r["path"] for r in sources] == [s[0] for s in SOURCES]
    data = read("archive/experiments.csv")
    assert Counter(r["source"] for r in data) == {r["source"]: int(r["rows"]) for r in sources}
    assert len({(r["source"], r["row"]) for r in data}) == len(data) == 3720
    assert all(r["hypothesis"] in ids and isinstance(json.loads(r["detail"]), dict) for r in data)
    for chart in ("calibracion", "reutilizacion"):
        ElementTree.parse(f"docs/{chart}-0.23.0.svg")


def test_no_returns_for_unmeasured_research_and_no_holdout():
    prohibited = {"OI-01", "compression", "session", "strength", "micro", "L2I-01"}
    for row in read("hypotheses.csv") + read("archive/experiments.csv"):
        key = row.get("hypothesis", row.get("id"))
        if key in prohibited or key.startswith("L2-"):
            assert not row["net"] and not row["gross"]
            assert row.get("category") != "desfavorable"
        if "detail" in row:
            detail = json.loads(row["detail"])
            for field in ("end", "end_utc_exclusive"):
                assert detail.get(field, "") <= "2025-01-01"
            if key == "OI-01":
                assert set(detail) <= set("symbol month eligible drop contraction joint overlap unmatched".split())
    assert [s[0] for s in SOURCES if s[1] == "OI-01"] == ["oi-0.22.0/counts.csv"]
    assert "2025" not in read("reuse.csv")[0]
