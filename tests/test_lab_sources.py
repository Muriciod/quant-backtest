from hashlib import sha256
import pytest
from research import sources_0330 as source


def test_closed_catalog_and_checksums():
    keys = list(source.catalog())
    assert len(keys) == len(set(keys)) == 48*5*8
    for k in keys:
        name, url = source.address(k)
        assert url.startswith("https://data.binance.vision/data/futures/um/monthly/")
        assert k[3][:4] in {"2021", "2022", "2023", "2024"}
        assert url.endswith(name.split("-", 1)[1])
    for period in ("2020-12", "2025-01", "2026-01", "../", "2024-13"):
        with pytest.raises(ValueError):
            source.address(("klines", "BTCUSDT", "1m", period))
    proof = sha256(b"test").hexdigest().encode()+b"  prices.zip"
    source.checked(b"test", proof, "prices.zip")
    with pytest.raises(ValueError):
        source.checked(b"changed", proof, "prices.zip")
