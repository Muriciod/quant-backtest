"""El ZIP ejecutable necesita el laboratorio completo, sin diarios locales."""
import hashlib
from pathlib import Path
from zipfile import ZipFile

import pytest

from quant_terminal import build


@pytest.mark.parametrize("name", ["discovery.db", "campaign.sqlite3", "report.zip", "discovery.part"])
def test_no_campaign_data_in_package(tmp_path, name):
    (tmp_path/name).write_bytes(b"QA")
    with pytest.raises(ValueError, match="inesperado"):
        build.check_bundle(tmp_path)


def test_package_requires_discovery_and_native_extensions(tmp_path_factory, monkeypatch):
    tmp_path = tmp_path_factory.mktemp("bundle")
    monkeypatch.setattr(build, "check_bundle", lambda bundle: None)
    root = tmp_path / "QuantTerminal" / "_internal"
    with pytest.raises(ValueError, match="ASD-06"):
        build.package(tmp_path)
    for name in build.lab_resources():
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((build.ROOT/name).read_bytes())
    with pytest.raises(ValueError, match="New_York"):
        build.package(tmp_path)
    files = ["tzdata/zoneinfo/America/New_York", "_sqlite3.pyd", "sqlite3.dll", "quant_terminal/ui/50-agent.js"]
    files.extend(str(path.relative_to(build.ROOT)) for path in (build.HERE/"ui").glob("6*-discovery*"))
    for name in files:
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"QA")
    for binary in ["sklearn/tree/_tree", "scipy/linalg/_fblas", "sklearn/ensemble/_hist_gradient_boosting/_predictor"]:
        with pytest.raises(ValueError, match=Path(binary).name):
            build.package(tmp_path)
        path = root / f"{binary}.cp311-win_amd64.pyd"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"QA")
    with pytest.raises(ValueError, match="night"):
        build.package(tmp_path)
    for source in (build.HERE/"ui").glob("7*-night*"):
        (root/source.relative_to(build.ROOT)).write_bytes(b"QA")
    with pytest.raises(ValueError, match="alpha"):
        build.package(tmp_path)
    for source in (build.HERE/"ui").glob("7*-alpha*"):
        (root/source.relative_to(build.ROOT)).write_bytes(b"QA")
    with pytest.raises(ValueError, match="multi"):
        build.package(tmp_path)
    for source in (build.HERE/"ui").glob("7*-multi*"):
        (root/source.relative_to(build.ROOT)).write_bytes(b"QA")
    with pytest.raises(ValueError, match="diagnosis"):
        build.package(tmp_path)
    for source in (build.HERE/"ui").glob("8*-diagnosis*"):
        (root/source.relative_to(build.ROOT)).write_bytes(b"QA")
    with pytest.raises(ValueError, match=r"ui/8[3-6]-"):
        build.package(tmp_path)
    for source in (build.HERE/"ui").glob("8[3-6]-*"):
        (root/source.relative_to(build.ROOT)).write_bytes(b"QA")
    build.package(tmp_path)
    with ZipFile(next(tmp_path.glob("*.zip"))) as z:
        readme = z.read("QuantTerminal/LEEME.txt").decode("utf8")
        assert "Discovery Lab" in readme and "Investigación nocturna" in readme
        assert "Alpha Discovery V2" in readme and "Iniciar Deep Research" in readme
        assert "Multi-Strategy Alpha Discovery" in readme and "ASD-05" in readme
        assert "Diagnóstico del investigador" in readme and "CAL-032" in readme
        assert "Research Lab" in readme and "ASD-06" in readme and "CAL-033" in readme
        assert "INICIAR INVESTIGACIÓN ADAPTATIVA" in readme and "ASD-07" in readme and "CAL-034" in readme


@pytest.mark.parametrize("name", ["QuantTerminal/../otro.exe", "otra.exe", "QuantTerminal/./otro.exe",
                                  "QuantTerminal\\..\\otro.exe", "QuantTerminal/a:b.exe"])
def test_qa_extraction_rejects_external_or_ambiguous_members(tmp_path, name):
    from qa.portable import extract
    path = tmp_path/"test.zip"
    with ZipFile(path, "x") as z:
        z.writestr("QuantTerminal/QuantTerminal.exe", b"QA")
        z.writestr(name, b"QA")
    path.with_suffix(".zip.sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="ruta"):
        extract(path, tmp_path)
    assert not (tmp_path/"QuantTerminal").exists()


def test_qa_checks_digest_before_unpacking(tmp_path):
    from qa.portable import extract
    path = tmp_path/"archivo.zip"
    with ZipFile(path, "x") as z:
        z.writestr("QuantTerminal/QuantTerminal.exe", b"QA")
    checksum = path.with_suffix(".zip.sha256")
    checksum.write_text("0"*64)
    with pytest.raises(ValueError, match="SHA-256"):
        extract(path, tmp_path)
    assert not (tmp_path/"QuantTerminal").exists()
    checksum.write_text(hashlib.sha256(path.read_bytes()).hexdigest())
    assert extract(path, tmp_path).read_bytes() == b"QA"
