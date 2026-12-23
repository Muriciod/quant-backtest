import json
from pathlib import Path

import pytest

from quant_terminal.library import archive, document, index, render

ROOT = Path(__file__).resolve().parents[1]


def test_library_covers_all_versions_and_original_decisions():
    raw = archive(ROOT)
    records = index(raw)
    assert len(records["studies"]) == 37
    items = {r["id"]: r for r in records["studies"]}
    assert items["CML-01"]["net"] == "-14.32" and items["CML-01"]["category"] == "desfavorable"
    assert items["OI-01"]["original_decision"] == "B detenida en preflight"
    assert items["L2I-01"]["category"] == "pendiente"
    for code in ("L2I-01", "OI-01", "MON-01", "VEN-01", "DES-01", "session", "strength", "compression"):
        assert not items[code]["net"] and not items[code]["gross"]
    assert items["VEN-01"]["original_decision"] == "NO-GO"
    assert all(r["family"] and r["kind"] and r["lesson"] for r in items.values())
    assert "content" not in json.dumps(records["documents"])
    ids = {d["id"] for d in records["documents"]}
    assert all(f"informe-0.{v}.0.md" in ids for v in range(2, 25))
    assert {"plan-0.1.0.md", "protocolo-0.4.1.md", "oi-0.22.0.svg", "research-audit.md"} < ids
    assert document(raw, ROOT, "leadlag-0.21.0.svg")["body"].startswith("data:image/svg+xml;base64,")
    assert 'data-doc="feasibility-0.24.0.md"' in document(raw, ROOT, "informe-0.24.0.md")["body"]
    assert "<table" in document(raw, ROOT, "informe-0.24.0.md")["body"]
    assert document(raw, ROOT, "momentum-0.12.0.html")["kind"] == "panel"


def test_offline_package_is_limited_to_reviewed_material_and_explains_pauses():
    raw = archive(ROOT)
    files = raw["documents"]
    assert len(files) == 105
    assert {"guia-asd-07.md", "protocolo-asd-07.md", "protocolo-cal-034.md", "validacion-cal-034.md",
            "diagnostico-asd-06.md", "factibilidad-asd-07.md", "preflight-asd-07.md", "qa-asd-07.md",
            "codex-cli-034.md", "auditoria-asd-06.md"} <= files.keys()
    assert 'data-doc="guia-asd-07.md"' in files["quant-terminal-user-guide.md"]["body"]
    assert 'data-doc="codex-cli-034.md"' in files["guia-asd-07.md"]["body"]
    assert {"guia-asd-06.md", "protocolo-asd-06.md", "protocolo-cal-033.md", "validacion-cal-033.md",
            "auditoria-cal-032.md", "reglas-asd-06.md", "preflight-asd-06.md", "qa-asd-06.md",
            "codex-cli-033.md"} <= files.keys()
    assert 'data-doc="guia-asd-06.md"' in files["quant-terminal-user-guide.md"]["body"]
    assert {"guia-cal-032.md","protocolo-cal-032.md","auditoria-asd-05.md",
            "diagnostico-cal-032.md","validacion-cal-032.md"} <= files.keys()
    assert 'data-doc="guia-cal-032.md"' in files["quant-terminal-user-guide.md"]["body"]
    assert 'data-doc="validacion-cal-032.md"' in files["guia-cal-032.md"]["body"]
    assert "Iniciar Deep Research" in files["multi-strategy-user-guide.md"]["body"]
    assert 'data-doc="multi-strategy-user-guide.md"' in files["quant-terminal-user-guide.md"]["body"]
    assert "Iniciar Deep Research" in files["alpha-discovery-v2-user-guide.md"]["body"]
    assert 'data-doc="alpha-discovery-v2-user-guide.md"' in files["quant-terminal-user-guide.md"]["body"]
    assert "quant-terminal-user-guide.md" in files
    assert "Cerrar ventana y seguir" in files["guia-investigacion-nocturna.md"]["body"]
    assert 'data-doc="guia-investigacion-nocturna.md"' in files["quant-terminal-user-guide.md"]["body"]
    assert "informe-0.25.0.md" not in files
    assert {k for k, d in files.items() if d["body"] is None} == {"ofa-0.15.0.html", "carry-0.13.0.html"}
    for r in raw["studies"][:3]:
        assert r["category"] == "NO-GO"
        assert r["limits"] not in r["lesson"]
        assert r["reopening"] and r["original_decision"] == "NO-GO"


def test_no_url_or_active_html_in_reader():
    body = render('<script>bad()</script>\n\n[web](https://example.com/) ![x](https://example.com/b.png)'
                  ' [local](file:///C:/some-file) [ok](informe-0.21.0.md#intro)', {"informe-0.21.0.md"})
    assert "<script" not in body and "href=" not in body and "src=" not in body
    assert 'data-doc="informe-0.21.0.md"' in body


def test_documents_are_whitelisted_and_external_panels_must_match(tmp_path):
    raw = archive(ROOT)
    for key in ("../README.md", "2025.csv", "C:/Windows/win.ini", "file:///x"):
        with pytest.raises(ValueError):
            document(raw, tmp_path, key)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/ofa-0.15.0.html").write_text("<script>print()</script>")
    with pytest.raises(ValueError):
        document(raw, tmp_path, "ofa-0.15.0.html")
