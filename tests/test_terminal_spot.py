"""Catálogo de contado sintético, sin depender de los CSV históricos del equipo."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

from quant_terminal import spot


ID = "spot-btc-1d"
FOLDER = Path("market-data/processed/BTCUSDT/1d")
RANGES = ["2024-12-27_2024-12-29", "2024-12-28_2024-12-30", "2024-12-31_2025-01-01"]


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    folder = tmp_path / FOLDER
    digest = sha256()
    for i, name in enumerate(RANGES):
        path = folder / name
        path.mkdir(parents=True)
        data = f"synthetic {i}".encode()
        start, end = name.split("_")
        manifest = json.dumps(dict(provider="binance-spot-vision", schema=1, interval="1d",
                                   symbol="BTC/USDT", start_utc=start, end_utc_exclusive=end,
                                   sha256=sha256(data).hexdigest())).encode()
        (path / "ohlcv.csv").write_bytes(data)
        (path / "manifest.json").write_bytes(manifest)
        digest.update(sha256(manifest).digest())
    monkeypatch.setitem(spot._NAMES, "1d", sha256("\n".join(RANGES).encode()).hexdigest())
    monkeypatch.setitem(spot._MANIFESTS, ID, digest.hexdigest())
    return folder


def test_no_csv_reads_in_inventory_no_reserved_or_foreign_reads_in_verification(
        tmp_path, catalog, monkeypatch):
    for name in ("2021-01-01_2026-01-01", "2025-01-01_2026-01-01", "other"):
        (catalog / name).mkdir()
        (catalog / name / "manifest.json").write_bytes(b"blocked")
    original = Path.open
    reads = []

    def audit(path, *args, **kwargs):
        assert path.parent.name in RANGES
        reads.append(path.name)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", audit)
    rows = spot.inventory(tmp_path)
    assert len(rows) == 8
    row, = [r for r in rows if r["available"]]
    assert row["id"] == ID and row["assets"] == ["BTC"] and row["intervals"] == ["1d"]
    assert row["start"] == "2024-12-27" and row["end"] == "2024-12-31"
    assert "4 días" in row["coverage"] and "3/3" in row["coverage"] and "1 día" in row["missing"]
    assert row["bytes"] == 33 and row["verified"] is None
    assert reads == ["manifest.json"] * 3
    checked = spot.verify(tmp_path, ID)
    assert checked["verified"] and "SHA-256" in checked["quality"]
    assert reads.count("ohlcv.csv") == 3


def test_partial_inventory_does_not_pass_as_a_verified_group(tmp_path, catalog):
    (catalog / RANGES[1] / "ohlcv.csv").unlink()
    row, = [r for r in spot.inventory(tmp_path) if r["id"] == ID]
    assert "2/3" in row["coverage"] and row["bytes"] == 22 and row["missing"]
    with pytest.raises(ValueError, match="2/3"):
        spot.verify(tmp_path, ID)


@pytest.mark.parametrize("replace_manifest", [False, True])
def test_same_size_substitution_even_with_matching_local_manifest_is_rejected(
        tmp_path, catalog, replace_manifest):
    path = catalog / RANGES[0]
    data = b"synthetic X"
    (path / "ohlcv.csv").write_bytes(data)
    if replace_manifest:
        manifest = path / "manifest.json"
        record = json.loads(manifest.read_bytes())
        record["sha256"] = sha256(data).hexdigest()
        manifest.write_bytes(json.dumps(record).encode())
    with pytest.raises(ValueError, match="SHA-256"):
        spot.verify(tmp_path, ID)


def test_changed_group_is_rejected_before_reading_foreign_manifests(tmp_path, catalog, monkeypatch):
    (catalog / "2024-01-01_2024-12-20").mkdir()
    monkeypatch.setattr(Path, "open", lambda *a, **kw: pytest.fail("Lectura fuera de catálogo"))
    with pytest.raises(ValueError, match="tramos"):
        spot.verify(tmp_path, ID)
    with pytest.raises(ValueError):
        spot.verify(tmp_path, "../BTCUSDT/1d")


def test_reject_redirected_segment(tmp_path, catalog):
    linked = catalog / RANGES[0]
    other = tmp_path / "foreign"
    linked.rename(other)
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(other), str(linked))
    else:
        linked.symlink_to(other, target_is_directory=True)
    with pytest.raises(ValueError, match="ruta"):
        spot.verify(tmp_path, ID)
