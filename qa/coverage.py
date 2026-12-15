"""Verificar fuentes instaladas desde el EXE. Solo inventario y consultas descriptivas."""
from tempfile import TemporaryDirectory

from .review import ready, seed
from .window import EXE, launch


def exercise(p):
    def request(action, **arguments):
        result = p.evaluate("([op, args])=>window.pywebview.api.request(op,args)", [action, arguments])
        assert result["ok"], (action, result)
        return result["data"]

    rows = request("datasets")
    assert len(rows) == 15
    for row in rows:
        assert row["available"], row["label"]
        checked = request("verify", id=row["id"])
        assert checked["verified"] and checked["bytes"] > 0
        print(row["id"], checked["bytes"], row["coverage"], flush=True)

    # Fecha común elegida por cobertura. No se calculan retornos ni se generan órdenes.
    for asset in ("BTC", "ETH", "NEAR", "AVAX", "LINK"):
        for interval in ("1h", "4h", "1d", "1m", "5m", "15m"):
            selection = dict(asset=asset, interval=interval, date="2024-01-16")
            replay = request("market", **selection, causal=True)
            bars = replay["bars"]
            assert len(bars) <= 400 and replay["index"] == len(bars)-1
            assert all(b["oi"] is None and b["oi_at"] is None for b in bars)
            assert all(b["t"] <= 1_705_363_200_000 for b in bars)
            assert all(b["l"] <= b["c"] <= b["h"] and b["vwap"] > 0 for b in bars)
            chart = request("market", **selection)
            assert chart["bars"][chart["index"]]["c"] == bars[-1]["c"]
            assert any(b["oi"] is not None for b in chart["bars"])
            assert all((b["delta"] is not None) == interval.endswith("m") for b in chart["bars"])
        print(asset, "· seis intervalos y dos modos", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="quant-datos-") as profile:
        seed(profile)
        with launch(profile, EXE) as page:
            ready(page)
            exercise(page)
