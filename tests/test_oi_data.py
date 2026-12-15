from hashlib import md5

import pytest

from research import oi_data_0220 as data


def test_catalog_exact_universe():
    entries = data.catalog()
    assert len(entries) == 3654
    assert ("NEARUSDT", "2023-12-18") not in entries
    assert sum(v[0][0] for v in entries.values()) == 44768986
    assert all(day[:4] in ("2023", "2024") for _, day in entries)


def test_corrupt_or_truncated_object():
    data.check(b"abc", (3, md5(b"abc").hexdigest()))
    with pytest.raises(ValueError):
        data.check(b"abc", (4, md5(b"abc").hexdigest()))
    with pytest.raises(ValueError):
        data.check(b"abc", (3, md5(b"xyz").hexdigest()))


def test_day_rejects_both_duplicates_and_never_repairs_gaps():
    import numpy as np
    from research.pilot_0140 import HEADERS

    def row(stamp, value="10"):
        return ["2024-01-01 "+stamp, "ETHUSDT", value, "1000", "", "", "", ""]

    records = [row("00:10:00"), row("00:05:00"), row("00:05:00"), row("00:00:00", "0"),
               row("00:15:00", "nan"), row("00:16:00")]
    values, stats = data.day_grid("ETHUSDT", "2024-01-01", records)
    assert np.isfinite(values[:, 0]).sum() == 1
    assert values[2].tolist() == [10, 1000]
    assert stats["out_of_order"] and stats["duplicates"] == 1 and stats["off_grid"] == 1
    assert stats["invalid"] == 2 and stats["absent"] == 284
    with pytest.raises(ValueError):
        data.day_grid("BTCUSDT", "2024-01-01", records)
    with pytest.raises(ValueError):
        data.day_grid("ETHUSDT", "2024-01-01", [HEADERS["metrics"].split(",")[:-1]])


def test_oi_units_price_and_volume_checks():
    import numpy as np
    import pandas as pd

    t = pd.date_range("2024-01-01", periods=4, freq="h", tz="UTC")
    x = pd.DataFrame(dict(mark_close=[100, 90, 90, 90], volume=20.), index=t)
    grid = np.full((48, 2), [100., 10000.])
    grid[24] = [90, 8100]
    grid[36] = [50, 4500]
    out = data.hourly(x, grid)
    assert out.change.iloc[2] == pytest.approx(-1000)  # el nominal cayó 19 %
    assert out.volume_error.iloc[3] and np.isnan(out.change.iloc[3])
    grid[19] = np.nan
    assert np.isnan(data.hourly(x, grid).change.iloc[2])
    grid[19] = [100, 10000]
    grid[24, 1] = 81000
    assert np.isnan(data.hourly(x, grid).change.iloc[2])


def test_price_scale_includes_exact_one_percent():
    import numpy as np
    import pandas as pd

    t = pd.date_range("2024-01-01", periods=3, freq="h", tz="UTC")
    bars = pd.DataFrame(dict(mark_close=100., volume=20.), index=t)
    grid = np.full((36, 2), [100., 10100.])
    assert data.hourly(bars, grid).change.iloc[2] == 0
    grid[24, 1] += .01
    assert np.isnan(data.hourly(bars, grid).change.iloc[2])


def test_missing_bytes_budget_and_incomplete_historical_copy(tmp_path, monkeypatch):
    old, new = tmp_path/"old", tmp_path/"new"
    old.mkdir()
    monkeypatch.setattr(data, "ROOT", new)
    monkeypatch.setattr(data, "CACHE", (old, new))
    key = ("BTCUSDT", "2024-01-02")
    (old/"BTCUSDT-metrics-2024-01-02.zip").write_bytes(b"abc")
    assert data.path_for(*key).parent == new
    with pytest.raises(ValueError):
        data.budget([(key, ((44_999_999, ""), (1, "")))])
    assert data.budget([(key, ((100, ""), (1, "")))]) == 101
