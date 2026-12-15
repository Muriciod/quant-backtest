"""Originales de OFA-01. La red solo se usa al pedir --fetch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import sleep
from urllib.request import urlopen
from xml.etree import ElementTree

import pandas as pd

from research.micro_data_0140 import BASE, PRIORITY, PROTOCOL, digest, inspect
from research.carry_data_0130 import ROOT as CATALOG
from quant_backtest.binance_vision import download_bytes

ROOT = Path.home()/"AppData"/"Local"/"QuantBacktest"/"um-0150"
DAYS = tuple(pd.date_range("2023-11-01","2024-01-31").strftime("%Y-%m-%d"))
MONTHS = sorted({d[:7] for d in DAYS})
REPAIRS = {s:("2023-11-10" if s=="BTCUSDT" else "2023-11-14") for s in PRIORITY}
NOMINAL = ("2023-11-18","2023-11-19","2023-12-15")
QUALITY = "0ed05b26e2a39b1cd927fdf7eed3cff6b28af540f46876f24681182a2305da25"
NOTE = "d94e3c174d6a3d8c1f0bbf4b846eaec4a400c38cba8e25fa421ed31d022ec92b"


def registration():
    if (digest(Path("docs/protocolo-0.14.0.md"))!=PROTOCOL or
            digest(Path("docs/aclaraciones-0.15.0.md"))!=NOTE):
        raise ValueError("cambió el registro de OFA-01")
    if digest(Path("docs/calidad-0.15.0.md"))!=QUALITY:
        raise ValueError("cambió el control de integridad")
    return dict(protocol=PROTOCOL, clarifications=NOTE, quality=QUALITY)


@lru_cache
def catalog():
    sizes = {}
    manifest = json.loads((CATALOG/"sources.json").read_bytes())
    for s in PRIORITY:
        for k in ("trades","metrics","bookTicker"):
            for year in ("2023","2024"):
                name = f"inventory/{s}-{k}-{year}.xml"
                p = CATALOG/name
                if digest(p)!=manifest[name]["sha256"]:
                    raise ValueError(name)
                xml = ElementTree.fromstring(p.read_bytes())
                entries = {n.findtext("{*}Key"):int(n.findtext("{*}Size"))
                           for n in xml.findall("{*}Contents")}
                for key,size in entries.items():
                    if key.endswith(".zip") and key[-14:-4] in DAYS and key+".CHECKSUM" in entries:
                        sizes[s,key[-14:-4],k] = size
    return sizes


def url(s,d,k):
    if s not in PRIORITY:
        raise ValueError(s)
    if k=="1m" and d in MONTHS:
        return f"{BASE}/monthly/klines/{s}/1m/{s}-1m-{d}.zip"
    if (s,d,k) in catalog():
        return f"{BASE}/daily/{k}/{s}/{s}-{k}-{d}.zip"
    raise ValueError(f"fuera del catálogo {s} {d} {k}")


def archive(*item):
    name = url(*item).split("/")[-1]
    if item[2]=="metrics":
        for folder in ("um-0100","um-0110"):
            old = CATALOG.parent/folder/"metrics"/name
            if old.exists():
                return old
    return ROOT/name


def plan(stage,rows):
    if stage=="nominal":
        return [("BTCUSDT",d,"trades") for d in NOMINAL]
    if stage=="repair":
        return [(s,d,"trades") for s,d in REPAIRS.items()]
    if stage=="minutes":
        return [(s,month,"1m") for s in PRIORITY for month in MONTHS]
    if stage not in ("detail","quotes"):
        raise ValueError(stage)
    items = set()
    for r in rows:
        if stage=="quotes" and r["status"] not in ("paired","unmatched"):
            continue
        for d in (r["day"],r.get("control_day")):
            if not d:
                continue
            for k in (("bookTicker",) if stage=="quotes" else ("trades","metrics")):
                if k!="metrics" or (r["symbol"],d,k) in catalog():
                    items.add((r["symbol"],d,k))
    return sorted(items)


def acquire(item):
    target = archive(*item)
    if target.exists() or target.parent!=ROOT:
        return
    if shutil.disk_usage(ROOT).free < 2_000_000_000+catalog().get(item,10_000_000):
        raise OSError("espacio insuficiente para otro archivo")
    with TemporaryDirectory(dir=ROOT) as tmp:
        path = Path(tmp)/target.name
        for suffix in (".CHECKSUM",""):
            dest = Path(str(path)+suffix)
            for retry in range(3):
                try:
                    with urlopen(url(*item)+suffix,timeout=90) as response, dest.open("wb") as f:
                        shutil.copyfileobj(response,f,1024*1024)
                    break
                except OSError:
                    if retry==2:
                        raise
                    sleep(2**retry)
        inspect(path)
        for src in (path.with_suffix(".zip.CHECKSUM"),path):
            final = ROOT/src.name
            if not final.exists():
                src.rename(final)
            elif digest(final)!=digest(src):
                raise ValueError(f"archivo distinto {final}")


def rest(s,day):
    if REPAIRS.get(s)!=day and not (s=="BTCUSDT" and day in NOMINAL):
        raise ValueError(day)
    start = int(pd.Timestamp(day,tz="UTC").timestamp()*1000)
    for i in (0,720):
        stamp = start+i*60000
        link = (f"https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=1m"
                f"&startTime={stamp}&endTime={stamp+720*60000-1}&limit=720")
        yield ROOT/f"{s}-{day}-{i}.json", link


def inventory(stage,rows,fetch=False):
    registration()
    items = plan(stage,rows)
    if fetch and items:
        ROOT.mkdir(parents=True,exist_ok=True)
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(acquire,items))
    files = []
    for item in items:
        s,d,k = item
        meta = inspect(archive(*item))
        if k!="1m" and meta["zip_bytes"]!=catalog()[item]:
            raise ValueError(f"tamaño distinto al catálogo {item}")
        files.append(dict(symbol=s,date=d,kind=k,url=url(*item),**meta))
        if stage in ("repair","nominal"):
            for path, link in rest(s,d):
                if fetch and not path.exists():
                    payload = download_bytes(link)
                    if len(json.loads(payload))!=720:
                        raise ValueError(link)
                    with path.open("xb") as f:
                        f.write(payload)
                    sleep(.25)
                files.append(dict(symbol=s,date=d,kind="rest",url=link,sha256=digest(path),
                                  zip_bytes=0,csv_bytes=0,json_bytes=path.stat().st_size))
    return files


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["minutes","detail","quotes","repair","nominal"])
    parser.add_argument("selection",type=Path,nargs="?")
    parser.add_argument("--fetch",action="store_true")
    args = parser.parse_args()
    records = json.loads(args.selection.read_bytes()) if args.selection else []
    files = inventory(args.stage,records,args.fetch)
    print(ROOT,len(files),sum(x["zip_bytes"] for x in files),sum(x["csv_bytes"] for x in files))
