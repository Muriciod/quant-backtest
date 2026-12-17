"""Solo catálogos ficticios. Ningún dato real en las pruebas de cobertura."""
from pathlib import Path
import json

import pytest

from research import coverage_0270 as coverage
from quant_terminal.discovery.config import ASSETS


def test_catalog_counts_calendar_once_and_excludes_partial_files(monkeypatch, tmp_path):
    def archive(start, end, n):
        return {f"{start}_{end}":json.dumps(dict(bars=n, interval="1h", symbol="BTC/USDT"))}
    fake = archive("2022-01-01","2022-01-03",48) | archive("2022-01-02","2022-01-04",48)
    fake |= archive("2022-01-05","2022-01-06",24) | archive("2022-01-06","2022-01-07",24)
    monkeypatch.setattr(coverage.spot, "_catalog", lambda *args: fake)
    for name in list(fake)[:3]:
        path = tmp_path/f"market-data/processed/BTCUSDT/1h/{name}/ohlcv.csv"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"contenido no analizable")
    result = coverage.catalog(tmp_path, "BTC", "1h")
    assert (result["valid"], result["gaps"], result["input_rows"]) == (96,24,120)
    assert result["first"] == "2022-01-01" and result["last"] == "2022-01-05"
    assert "3/4" in result["quality"]
    fake["2022-01-05_2022-01-06"] = json.dumps(dict(bars=20,interval="1h",symbol="BTC/USDT"))
    with pytest.raises(ValueError):
        coverage.catalog(tmp_path, "BTC", "1h")


def test_protected_catalog_never_opens_files(tmp_path, monkeypatch):
    monkeypatch.setattr(coverage.spot, "_catalog", lambda *args: {"2025-01-01_2025-01-02":b""})
    with pytest.raises(ValueError, match="autorizado"):
        coverage.catalog(tmp_path, "BTC", "1h")


def test_matrix_distinguishes_instruments_and_derived_coverage_without_filling_gaps():
    spots = {(a,i):dict(first="2022-01-01", last="2022-01-02", valid=2*n, gaps=0, input_rows=2*n,
                        bytes=4000,quality="2/2") for a in ("BTC","ETH") for i,n in coverage.PER_DAY.items()}
    inputs = {a:1234 for a in ASSETS}
    rows = coverage.matrix(spots, 2345, inputs)
    index = {(r["symbol"],r["instrument"],r["interval"]):r for r in rows}
    assert len(index) == len(rows) == 70
    assert index["BTCUSDT","spot","1m"]["valid"] == 0
    assert index["BTCUSDT","spot","30m"]["valid"] == 96
    assert index["ETHUSDT","perpetual","1m"]["valid"] == 132480
    assert index["BTCUSDT","perpetual","5m"]["gaps"] == 288
    assert index["NEARUSDT","perpetual","1h"]["valid"] == 17544
    assert index["NEARUSDT","spot","1h"]["valid"] == 17542
    assert index["NEARUSDT","spot","4h"]["valid"] == 4385
    assert index["NEARUSDT","spot","1d"]["gaps"] == 1
    assert index["AVAXUSDT","perpetual","30m"]["kind"] == "derivable"
    assert index["LINKUSDT","perpetual","1m"]["bytes"] == 1234
    assert all(r["last"] < "2025" for r in rows)


def test_published_summary_preserves_negative_and_empty_exteriors():
    import csv
    folder = Path(__file__).resolve().parents[1]/"results/discovery-0.27.0"
    report = json.loads((folder/"summary.json").read_text(encoding="utf8"))
    assert report["confirmation"] is False and report["candidates"] == 0
    assert sum(report["decisions"].values()) == report["internal"] == 48
    assert report["original"]["result_sha256"] == report["replication"]["result_sha256"]
    assert [c["selected"] for c in report["cuts"]] == [None,None,11]
    assert [c["external"]["count"] for c in report["cuts"]] == [0,0,4]
    assert report["cuts"][-1]["external"]["net"] == pytest.approx(-.004827024494477801)
    with (folder/"coverage.csv").open(encoding="utf8") as stream:
        cells = list(csv.DictReader(stream))
    assert len(cells) == len(set((r["symbol"],r["instrument"],r["interval"]) for r in cells)) == 70
    assert sum(r["kind"] == "absent" for r in cells) == 16
    assert all(r["last"] < "2025" for r in cells)
