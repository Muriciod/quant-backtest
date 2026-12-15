"""CAR-01. Fuentes con reloj fijo, anteriores a la reserva."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree

from quant_backtest.binance_vision import Archive
from research import um
from research.um import START, END, EPOCH, MS, H
from research.um_0120 import Cache, PRIORITY, network

ROOT = Path("market-data/raw/carry-0130")
TIMES = tuple(START+i*H for i in range((END-START)//H))
HALT = datetime(2023,3,24,12,tzinfo=UTC)
HASHES = {"protocolo":"b13f247680ed3e8b5120c0bb4fa0deb8f1d46081f71cd91f6881b850fd7e4dc4",
          "addenda-carry":"4a2c63e8ba1ca72cf03ddcae958fa89101931427104f27f8eef3f6ef431a3fc2"}


def protocol():
    for name,digest in HASHES.items():
        if sha256(Path(f"docs/{name}-0.13.0.md").read_bytes()).hexdigest()!=digest:
            raise ValueError("cambió el registro previo")
    return HASHES


def halt(t):
    return HALT <= t < HALT+2*H


def grid(times):
    if tuple(times)!=TIMES:
        raise ValueError("reloj horario incompleto, duplicado o fuera de muestra")


def months(s):
    for y in (2023,2024):
        for m in range(1,13):
            yield Archive(s,"1h",START.date().replace(year=y,month=m),"monthly")


def requests():
    for s in PRIORITY:
        yield f"{s}/halt.json", (f"https://api.binance.com/api/v3/klines?symbol={s}&interval=1h"
                                  "&startTime=1679652000000&endTime=1679673599999&limit=6")
        if s in um.SYMBOLS:
            continue
        for ar in months(s):
            for suffix in (".CHECKSUM",""):
                yield f"{s}/spot/{ar.filename}{suffix}",ar.url+suffix
                name=f"{s}-fundingRate-{ar.period}.zip{suffix}"
                yield f"{s}/{name}",f"{um.BASE}/monthly/fundingRate/{s}/{name}"
        for kind in um.KINDS[:3]:
            key="pair" if kind=="indexPriceKlines" else "symbol"
            for i in range(0,len(TIMES),1000):
                a=(TIMES[i]-EPOCH)//MS
                b=(min(END,TIMES[i]+1000*H)-EPOCH)//MS
                yield f"{s}/{kind}-{i}.json",(f"https://fapi.binance.com/fapi/v1/{kind}?{key}={s}"
                            f"&interval=1h&startTime={a}&endTime={b-1}&limit=1000")


def catalogs():
    for s in PRIORITY:
        for kind in ("aggTrades","trades","bookDepth","bookTicker","metrics","liquidationSnapshot"):
            for year in (2023,2024):
                yield f"inventory/{s}-{kind}-{year}.xml",f"{um.CAT}/daily/{kind}/{s}/{s}-{kind}-{year}-"


def collect(fetch=False):
    protocol()
    cache=Cache(ROOT,network() if fetch else None)
    def pull(item):
        cache.read(*item)
    with ThreadPoolExecutor(5) as pool:
        for group in (requests(),catalogs()):
            for i,_ in enumerate(pool.map(pull,group),1):
                if fetch and i%50==0:
                    print(i,flush=True)
    cache.seal()


def read_spot(s, receipts):
    spot={}
    check=json.loads((ROOT/s/"halt.json").read_bytes())
    for ar in months(s):
        if s in um.SYMBOLS:
            folder=ar.cache_path(Path("market-data"))
            _,digest,checksum=ar.cached(Path("market-data"))
        else:
            folder=ROOT/s/"spot"
            digest,checksum=ar._checked_digests((folder/ar.filename).read_bytes(),
                                                (folder/(ar.filename+".CHECKSUM")).read_bytes())
        receipts[ar.url]=dict(sha256=digest,checksum_sha256=checksum)
        batch=list(um.rows(folder/ar.filename))
        if ar.period=="2023-03":
            rows=[r for r in batch if HALT-2*H<=EPOCH+int(r[0])*MS<HALT+4*H]
            if rows!=[list(map(str,r)) for r in check]:
                raise ValueError(f"REST no confirma la suspensión en {s}")
        for row in batch:
            t=EPOCH+int(row[0])*MS
            if t in spot or t.month!=ar.start.month or t.year!=ar.start.year:
                raise ValueError("duplicado o mes incorrecto")
            if halt(t) and int(row[8])==0 and float(row[5])==0:
                spot[t]=None
            else:
                spot[t]=um.bar(row,t,contract=True)
    for t in (HALT,HALT+H):
        spot.setdefault(t,None)
    grid(sorted(spot))
    return spot


def extra_rates():
    from research import um_0120 as src
    cache=src.Cache()
    rates={s:[] for s in PRIORITY[2:]}
    for a,b in src.quarters():
        if a>=(START-EPOCH)//MS:
            for row in src.rates(cache,a,b):
                if row["symbol"] in rates:
                    rates[row["symbol"]].append(row)
    return rates


def futures(s, rates):
    if s in um.SYMBOLS:
        series,paid,_=um.load(s)
        return series,paid
    series={}
    for kind in um.KINDS[:3]:
        rows=[]
        for i in range(0,len(TIMES),1000):
            rows.extend(json.loads((ROOT/s/f"{kind}-{i}.json").read_bytes()))
        series[kind]=um.hourly(rows,START,END,contract=kind=="klines")
    archive=[]
    for ar in months(s):
        name=f"{s}-fundingRate-{ar.period}.zip"
        path=ROOT/s/name
        if (ROOT/s/(name+".CHECKSUM")).read_text().split()!=[sha256(path.read_bytes()).hexdigest(),name]:
            raise ValueError(f"checksum incorrecto {name}")
        rows=um.rows(path)
        if next(rows)!=["calc_time","funding_interval_hours","last_funding_rate"]:
            raise ValueError("cabecera de funding")
        archive.extend(rows)
    return series,um.funding(s,rates[s],archive,START,END)


def panel(s, rates, receipts):
    if s not in PRIORITY:
        raise ValueError(s)
    spot=read_spot(s,receipts)
    hourly,paid=futures(s,rates)
    for bars in hourly.values():
        grid(bars)
    for t in TIMES:
        if (not halt(t) and (spot[t] is None or not spot[t].volume)) or not hourly["klines"][t].volume:
            raise ValueError(f"hora sin negociación {s} {t}")
    return spot, hourly["klines"], hourly["markPriceKlines"], hourly["indexPriceKlines"], paid


def catalog_counts():
    for name,url in catalogs():
        xml=ElementTree.fromstring((ROOT/name).read_bytes())
        if xml.findtext("{*}IsTruncated")!="false":
            raise ValueError(f"listado incompleto {name}")
        keys={item.text for item in xml.findall("{*}Contents/{*}Key")}
        symbol,kind,year=Path(name).stem.split("-")
        files=[key for key in keys if key.endswith(".zip") and key+".CHECKSUM" in keys]
        if len(files)*2!=len(keys):
            raise ValueError(f"falta checksum {name}")
        size=sum(int(item.findtext("{*}Size")) for item in xml.findall("{*}Contents")
                 if item.findtext("{*}Key").endswith(".zip"))
        yield dict(symbol=symbol,kind=kind,year=year,files=len(files),zip_bytes=size,
                   first=min((x[-14:-4] for x in files),default=None),
                   last=max((x[-14:-4] for x in files),default=None),url=url)



if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true")
    collect(parser.parse_args().fetch)
