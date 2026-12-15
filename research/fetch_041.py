"""Descarga explícita solo de archivos mensuales anteriores a 2021."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from itertools import product
from pathlib import Path

from quant_backtest.binance_vision import Archive, INTERVALS, SYMBOLS, download_bytes


def fetch(archive):
    archive.ensure_cached(Path("market-data"), download_bytes)
    return archive.filename


if __name__ == "__main__":
    archives = [Archive(pair, interval, date(year, month, 1), "monthly")
                for year, month, pair, interval in product(range(2017, 2021), range(1, 13), SYMBOLS.values(), INTERVALS)
                if (year, month) >= (2017, 8)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, name in enumerate(pool.map(fetch, archives), 1):
            if i % 8 == 0:
                print(i, name, flush=True)
