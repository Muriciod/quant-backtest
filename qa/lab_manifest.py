"""Recuento independiente sin señales ni etiquetas, incluidos los límites de 2024."""
from hashlib import file_digest
import json
from calendar import isleap

import numpy as np

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.lab import data


def verify():
    doc = data.coverage()
    sources = json.loads((data.ROOT/"sources.json").read_bytes())
    assert digest(sources) == doc["originals"] and len(sources) == doc["count"]
    assert doc["returns"] is False and doc["downloaded"] <= 20*2**30
    for entry in sources:
        path = entry["url"].split("/")
        assert path[2:6] == ["data.binance.vision", "data", "futures", "um"]
        name = path[7]+"-"+path[-1]
        for suffix, kind in (("", "sha256"), (".CHECKSUM", "check")):
            with (data.ROOT/"originals"/(name+suffix)).open("rb") as f:
                assert file_digest(f, "sha256").hexdigest() == entry[kind]
    for grid in data.inventory():
        assert grid["available"]
        step, count = grid["step"], 0
        for year in range(2021, 2025):
            sub = min(step, 15)
            name = data.filename(grid["asset"], year, sub)
            path = data.ROOT/"frames"/name
            with path.open("rb") as f:
                assert file_digest(f, "sha256").hexdigest() == doc["files"][name]["sha256"]
            with np.load(path, allow_pickle=False) as package:
                times = package["clock"]
                assert np.all(np.diff(times) > 0)
                assert times.min() >= data.stamp(year) and times.max() < data.stamp(year+1)
                assert len(package["funding"]) == (365+isleap(year))*3
                groups, size = np.unique(times//(step*60000), return_counts=True)
                count += int(np.count_nonzero(size == step//sub))
        assert grid["rows"] == count and grid["missing"] == 1461*1440//step-count
    print(len(sources), len(doc["files"]), len(doc["grids"]), doc["originals"])


if __name__ == "__main__":
    verify()
