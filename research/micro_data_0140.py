"""Descarga acotada al piloto UTC y verificación offline de originales USDⓈ-M."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import sleep
from urllib.request import urlopen
from zipfile import ZipFile

import pandas as pd

from quant_backtest.reporting import _write_json
from research.um import BASE
from research.um_0120 import PRIORITY

ROOT = Path("market-data/raw/micro-0140")
DATES = ("2024-02-03", "2024-02-06")
KINDS = ("aggTrades", "metrics", "bookDepth", "1m", "trades", "bookTicker")
PROTOCOL = "3f18bc7ab2c553c372782626a4542398de72dbcaac51d66e08002672c717b5c6"


def plan():
    for day in DATES:
        for kind in KINDS:
            for symbol in PRIORITY:
                yield symbol, day, kind


def url(symbol, day, kind):
    if symbol not in PRIORITY or day not in DATES or kind not in KINDS:
        raise ValueError("fuera del piloto")
    folder = f"klines/{symbol}/1m" if kind == "1m" else f"{kind}/{symbol}"
    return f"{BASE}/daily/{folder}/{symbol}-{kind}-{day}.zip"


def archive(*item):
    return ROOT / url(*item).split("/")[-1]


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def inspect(path):
    checksum = path.with_suffix(".zip.CHECKSUM")
    h = digest(path)
    if checksum.read_text().split() != [h, path.name]:
        raise ValueError(f"SHA-256 incorrecto {path}")
    with ZipFile(path) as z:
        if z.namelist() != [path.stem+".csv"]:
            raise ValueError(f"miembro inesperado {path}")
        member, = z.infolist()
        with z.open(member) as f:
            header = f.readline(1024).decode("utf8").strip()
    return dict(sha256=h, checksum_sha256=digest(checksum), zip_bytes=path.stat().st_size,
                csv_bytes=member.file_size, header=header)


def blocks(path, header, **options):
    # Pandas puede leer el ZIP entero antes de dividir el CSV en bloques.
    with (ZipFile(path) as z, z.open(path.stem+".csv") as raw,
          pd.read_csv(raw, chunksize=100000, **options) as reader):
        for block in reader:
            if ",".join(block.columns) != header or block.isna().any().any():
                raise ValueError(f"esquema o nulos en {path.name}")
            yield block


def download(item):
    path = archive(*item)
    if path.exists() and path.with_suffix(".zip.CHECKSUM").exists():
        return
    with TemporaryDirectory(dir=ROOT) as folder:
        tmp = Path(folder) / path.name
        for suffix in (".CHECKSUM", ""):
            target = Path(str(tmp)+suffix)
            for i in range(3):
                try:
                    with urlopen(url(*item)+suffix, timeout=60) as r, target.open("wb") as f:
                        shutil.copyfileobj(r, f, 1024*1024)
                    break
                except OSError:
                    if i == 2:
                        raise
                    sleep(2**i)
        inspect(tmp)
        for src in (tmp.with_suffix(".zip.CHECKSUM"), tmp):
            dest = ROOT / src.name
            if not dest.exists():
                src.rename(dest)
            elif digest(dest) != digest(src):
                raise ValueError(f"original distinto {dest}")
        print(path.name, flush=True)


def inventory(fetch=False):
    if digest(Path("docs/protocolo-0.14.0.md")) != PROTOCOL:
        raise ValueError("registro modificado")
    if fetch:
        ROOT.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(ROOT).free < 3_000_000_000:
            raise OSError("espacio insuficiente")
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(download, plan()))
    rows = [dict(symbol=s, day=d, kind=k, url=url(s,d,k), **inspect(archive(s,d,k)))
            for s,d,k in plan()]
    # Los agregados no concilian a un minuto. Conservar la primera descarga intacta.
    n = len(PRIORITY)
    for name, records in (("sources", rows[:-2*n]), ("supplement", rows[-2*n:-n]), ("quotes", rows[-n:])):
        manifest = ROOT / f"{name}.json"
        if fetch and not manifest.exists():
            _write_json(manifest, records)
        if json.loads(manifest.read_bytes()) != records:
            raise ValueError("inventario modificado")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    print(len(inventory(parser.parse_args().fetch)), "archivos validados")
