"""El ZIP ejecutable necesita el laboratorio completo, sin diarios locales."""
from pathlib import Path
from zipfile import ZipFile

import pytest

from quant_terminal import build


@pytest.mark.parametrize("name", ["discovery.db", "campaign.sqlite3", "report.zip", "discovery.part"])
def test_no_campaign_data_in_package(tmp_path, name):
    (tmp_path/name).write_bytes(b"QA")
    with pytest.raises(ValueError, match="inesperado"):
        build.check_bundle(tmp_path)


def test_package_requires_discovery_and_native_extensions(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "check_bundle", lambda bundle: None)
    root = tmp_path / "QuantTerminal" / "_internal"
    files = ["_sqlite3.pyd", "sqlite3.dll", "quant_terminal/ui/50-agent.js"]
    files.extend(str(path.relative_to(build.ROOT)) for path in (build.HERE/"ui").glob("6*-discovery*"))
    for name in files:
        path = root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"QA")
    for binary in ["sklearn/tree/_tree", "scipy/linalg/_fblas"]:
        with pytest.raises(ValueError, match=Path(binary).name):
            build.package(tmp_path)
        path = root / f"{binary}.cp311-win_amd64.pyd"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"QA")
    build.package(tmp_path)
    with ZipFile(next(tmp_path.glob("*.zip"))) as z:
        assert "Discovery Lab" in z.read("QuantTerminal/LEEME.txt").decode("utf8")
