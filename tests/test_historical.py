from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from io import BytesIO
import json
from urllib.error import HTTPError, URLError
from zipfile import ZipFile

import pytest

from quant_backtest import binance_vision
from quant_backtest.binance_vision import Archive, download_bytes
from quant_backtest.cli import main
from quant_backtest.datasets import Catalog, DatasetKey


def day(value):
    return date.fromisoformat(value)


def series(start, end, *, units, step=timedelta(days=1)):
    cursor = datetime.combine(day(start), datetime.min.time(), UTC)
    stop = datetime.combine(day(end), datetime.min.time(), UTC)
    rows = []
    while cursor < stop:
        opened = int(cursor.timestamp()) * units
        closed = opened + int(step.total_seconds()) * units - 1
        rows.append(f"{opened},100.00,110,95,105.50,3,{closed},300,1,1,100,0")
        cursor += step
    return rows


class FakeVision:
    def __init__(self):
        self.objects = {}
        self.calls = []

    def add(self, archive, rows):
        buffer = BytesIO()
        with ZipFile(buffer, "w") as zipped:
            zipped.writestr(archive.filename.removesuffix(".zip") + ".csv", "\n".join(rows) + "\n")
        original = buffer.getvalue()
        self.objects[archive.url] = original
        self.objects[archive.url + ".CHECKSUM"] = f"{sha256(original).hexdigest()}  {archive.filename}\n".encode()

    def __call__(self, url):
        self.calls.append(url)
        if url not in self.objects:
            raise HTTPError(url, 404, "missing archive", {}, None)
        return self.objects[url]


def test_incremental_cache_preserves_originals_and_switches_timestamp_units(tmp_path):
    api = FakeVision()
    december = Archive("BTCUSDT", "1d", day("2024-12-01"), "monthly")
    january = Archive("BTCUSDT", "1d", day("2025-01-01"), "monthly")
    api.add(december, series("2024-12-01", "2025-01-01", units=1000))
    api.add(january, series("2025-01-01", "2025-02-01", units=1000000))
    catalog = Catalog(tmp_path, fetch=api)
    initial = catalog.download(DatasetKey("BTC/USDT", "1d", day("2024-12-30"), day("2025-01-01")))
    before = initial.csv_path.read_bytes()
    assert len(api.calls) == 2
    extended = catalog.update(initial.path, day("2025-01-03"))
    assert len(api.calls) == 4
    assert initial.csv_path.read_bytes() == before
    assert extended.csv_path.read_bytes().startswith(before)
    assert len(catalog.verify(extended.path).sources) == 2
    assert len(api.calls) == 4
    assert [row["timestamp_unit"] for row in extended.sources] == ["ms", "us"]
    assert sorted(path.read_bytes() for path in (tmp_path / "raw").rglob("*.zip")) == sorted(
        payload for url, payload in api.objects.items() if url.endswith(".zip")
    )
    assert {snapshot.bars for snapshot in catalog.available()} == {2, 4}


def test_daily_fallback_and_offline_reuse(tmp_path):
    api = FakeVision()
    archive = Archive("ETHUSDT", "4h", day("2025-01-02"), "daily")
    api.add(archive, series("2025-01-02", "2025-01-03", units=1000000, step=timedelta(hours=4)))
    key = DatasetKey("ETH/USDT", "4h", day("2025-01-02"), day("2025-01-03"))
    snapshot = Catalog(tmp_path, fetch=api).download(key)
    assert snapshot.bars == 6
    assert snapshot.sources[0]["frequency"] == "daily"
    assert len(api.calls) == 3
    assert Catalog(tmp_path, fetch=api).download(key).sha256 == snapshot.sha256
    assert len(api.calls) == 3


def test_snapshot_bytes_reproduce(tmp_path):
    api = FakeVision()
    archive = Archive("ETHUSDT", "1d", day("2024-01-01"), "monthly")
    api.add(archive, series("2024-01-01", "2024-01-03", units=1000))
    key = DatasetKey("ETH/USDT", "1d", day("2024-01-01"), day("2024-01-03"))
    snapshots = [Catalog(tmp_path / name, fetch=api).download(key) for name in ("one", "two")]
    for name in ("ohlcv.csv", "manifest.json"):
        assert (snapshots[0].path / name).read_bytes() == (snapshots[1].path / name).read_bytes()


def test_local_zip_corruption_is_reported_without_downloading_again(tmp_path):
    api = FakeVision()
    archive = Archive("BTCUSDT", "1d", day("2024-01-01"), "monthly")
    api.add(archive, series("2024-01-01", "2024-01-03", units=1000))
    catalog = Catalog(tmp_path, fetch=api)
    snapshot = catalog.download(DatasetKey("BTC/USDT", "1d", day("2024-01-01"), day("2024-01-03")))
    (archive.cache_path(tmp_path) / archive.filename).write_bytes(b"bad")
    with pytest.raises(ValueError, match="SHA-256 del ZIP"):
        catalog.verify(snapshot.path)
    assert len(api.calls) == 2


@pytest.mark.parametrize("failure", ["gap", "duplicate", "units", "incomplete", "checksum"])
def test_corrupt_data_cannot_be_published(tmp_path, failure):
    api = FakeVision()
    archive = Archive("BTCUSDT", "1d", day("2025-01-01"), "monthly")
    rows = series("2025-01-01", "2025-01-04", units=1000 if failure == "units" else 1000000)
    expected = {"gap": "hueco", "duplicate": "duplicado", "units": "unidad", "incomplete": "cierre", "checksum": "SHA-256"}
    if failure == "gap":
        rows.pop(1)
    if failure == "duplicate":
        rows.insert(1, rows[0])
    if failure == "incomplete":
        fields = rows[0].split(",")
        fields[6] = str(int(fields[6]) - 1)
        rows[0] = ",".join(fields)
    api.add(archive, rows)
    if failure == "checksum":
        api.objects[archive.url] += b"modified"
    with pytest.raises(ValueError, match=expected[failure]):
        Catalog(tmp_path, fetch=api).download(DatasetKey("BTC/USDT", "1d", day("2025-01-01"), day("2025-01-04")))
    assert not list(tmp_path.rglob("manifest.json"))


def test_verification_detects_modified_csv_even_if_manifest_hash_was_updated(tmp_path):
    api = FakeVision()
    archive = Archive("BTCUSDT", "1d", day("2024-01-01"), "monthly")
    api.add(archive, series("2024-01-01", "2024-01-03", units=1000))
    catalog = Catalog(tmp_path, fetch=api)
    snapshot = catalog.download(DatasetKey("BTC/USDT", "1d", day("2024-01-01"), day("2024-01-03")))
    snapshot.csv_path.write_bytes(snapshot.csv_path.read_bytes().replace(b"105.50", b"106.50"))
    manifest = snapshot.path / "manifest.json"
    record = json.loads(manifest.read_bytes())
    record["sha256"] = sha256(snapshot.csv_path.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="originales"):
        catalog.verify(snapshot.path)


def test_bad_close_outside_requested_range_does_not_prevent_a_clean_slice(tmp_path):
    api = FakeVision()
    archive = Archive("ETHUSDT", "1d", day("2024-01-01"), "monthly")
    rows = series("2024-01-01", "2024-01-04", units=1000)
    fields = rows[0].split(",")
    fields[6] = str(int(fields[6]) - 65_000)
    rows[0] = ",".join(fields)
    api.add(archive, rows)
    catalog = Catalog(tmp_path, fetch=api)
    snapshot = catalog.download(DatasetKey("ETH/USDT", "1d", day("2024-01-02"), day("2024-01-04")))
    assert snapshot.bars == 2
    assert catalog.verify(snapshot.path).sha256 == snapshot.sha256


def test_retries_transient_connection_error_without_retrying_404(monkeypatch):
    attempts = []

    def open_url(request, *, timeout):
        attempts.append(request.full_url)
        if len(attempts) == 1:
            raise URLError("timeout")
        if len(attempts) == 3:
            raise HTTPError(request.full_url, 404, "not found", {}, None)
        return BytesIO(b"data")

    monkeypatch.setattr(binance_vision, "urlopen", open_url)
    monkeypatch.setattr(binance_vision, "sleep", lambda delay: None)
    url = "https://data.binance.vision/example"
    assert download_bytes(url) == b"data"
    with pytest.raises(HTTPError, match="404"):
        download_bytes(url)
    assert len(attempts) == 3


def test_ranges_cannot_include_current_utc_day(tmp_path):
    today = datetime.now(UTC).date()
    api = FakeVision()
    with pytest.raises(ValueError, match="UTC cerrado"):
        Catalog(tmp_path, fetch=api).download(DatasetKey("BTC/USDT", "15m", today, today + timedelta(days=1)))
    assert api.calls == []


def test_cli_manages_datasets_and_runs_backtest_with_provenance(tmp_path, example_config, monkeypatch, capsys):
    from quant_backtest import dataset_cli

    api = FakeVision()
    archive = Archive("BTCUSDT", "1d", day("2024-01-01"), "monthly")
    api.add(archive, series("2024-01-01", "2024-01-04", units=1000))
    catalog = Catalog(tmp_path, fetch=api)
    monkeypatch.setattr(dataset_cli, "Catalog", lambda root: catalog)
    assert main(["data", "fetch", "BTC/USDT", "1d", "--start", "2024-01-01", "--end", "2024-01-03"]) == 0
    snapshot, = catalog.available()
    assert main(["data", "list"]) == 0
    assert main(["data", "verify", str(snapshot.path)]) == 0
    assert "BTC/USDT" in capsys.readouterr().out
    assert main(["data", "update", str(snapshot.path), "--end", "2024-01-04"]) == 0
    assert [item.bars for item in catalog.available()] == [2, 3]
    assert len(api.calls) == 2

    config = tmp_path / "real.toml"
    dataset = snapshot.path.relative_to(tmp_path).as_posix()
    config.write_text(example_config.read_text(encoding="utf-8").replace('csv = "btc_usdt_sintetico.csv"', f'dataset = "{dataset}"'), encoding="utf-8")
    output = tmp_path / "backtest"
    assert main(["backtest", str(config), "--output", str(output)]) == 0
    manifest = json.loads((output / "experiment.json").read_bytes())
    metrics = json.loads((output / "metrics.json").read_bytes())
    assert manifest["dataset"]["manifest_sha256"] == snapshot.manifest_sha256
    assert metrics["underlying_return"] == pytest.approx(0.055)
    assert metrics["net_return"] != metrics["underlying_return"]
    snapshot.csv_path.write_bytes(snapshot.csv_path.read_bytes().replace(b"105.50", b"106.50"))
    assert main([str(config), "--output", str(tmp_path / "bad")]) == 2
    assert not (tmp_path / "bad").exists()

    manifest = snapshot.path / "manifest.json"
    record = json.loads(manifest.read_bytes())
    shifted = snapshot.csv_path.read_bytes().replace(b"2024-01-02", b"2024-01-03").replace(b"2024-01-01", b"2024-01-02")
    snapshot.csv_path.write_bytes(shifted)
    record["sha256"] = sha256(shifted).hexdigest()
    manifest.write_text(json.dumps(record), encoding="utf-8")
    assert main([str(config), "--output", str(tmp_path / "shifted")]) == 2
    assert "cobertura" in capsys.readouterr().err
