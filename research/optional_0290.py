"""Preparación voluntaria de factibilidad. Nunca forma parte de una simulación."""
import argparse
from contextlib import closing
import csv
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import shutil
from urllib.request import ProxyHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile

from quant_backtest.data import parse_candle
from quant_terminal.discovery.adaptive.contract import ASSETS, BUDGET, RECIPE, RECIPE_SHA
from quant_terminal.discovery.futures import sources as src
from quant_terminal.discovery.journal import Journal, _safe, acquire, ids, location
from quant_terminal.discovery.resources import MIB
from .sources_0280 import ClosedRedirect

NETWORK = BUDGET["download_mib"]*MIB
CACHE = BUDGET["cache_mib"]*MIB
RESERVE = BUDGET["reserve_mib"]*MIB
KINDS = ("klines","markPriceKlines")
INTERVALS = RECIPE["input"]["feasibility_only"]
MONTHS = [f"{y}-{m:02d}" for y in RECIPE["input"]["years"] for m in range(1,13)]
MAX_ZIP = 4*MIB


@dataclass(frozen=True)
class Piece:
    month: src.Month
    interval: str

    def __post_init__(self):
        if type(self.month) is not src.Month or self.month.kind not in KINDS or self.interval not in INTERVALS:
            raise ValueError("Fuente fuera de la matriz de factibilidad.")

    @property
    def minutes(self):
        return int(self.interval[:-1])

    @property
    def name(self):
        return self.month.filename.replace("-1h-",f"-{self.interval}-")

    @property
    def url(self):
        return self.month.url.replace("/1h/",f"/{self.interval}/").replace(self.month.filename,self.name)


def plan(asset,kind,interval,start,end):
    if start not in MONTHS or end not in MONTHS or end<start:
        raise ValueError("Se requieren meses inicial y final válidos de 2021 a 2022.")
    return [Piece(src.Month(asset,kind,m),interval) for m in MONTHS if start<=m<=end]


def parse(piece,data,checksum):
    parts = checksum.split()
    if (len(parts)!=2 or parts[0].lower()!=sha256(data).hexdigest().encode()
            or parts[1].removeprefix(b"*")!=piece.name.encode() or len(data)>MAX_ZIP or len(checksum)>4096):
        raise ValueError("El CHECKSUM no coincide con el original mensual.")
    try:
        with ZipFile(BytesIO(data)) as z:
            name = piece.name[:-3]+"csv"
            if z.namelist()!=[name] or z.getinfo(name).file_size>8*MIB:
                raise ValueError("Se requiere un único CSV mensual acotado.")
            raw = z.read(name).decode("utf-8-sig")
        rows = list(csv.reader(StringIO(raw,newline=""),strict=True))
        if rows and rows[0]==src.HEADER.split(","):
            rows.pop(0)
        step,month = piece.minutes*60000,piece.month
        if (len(rows)!=month.hours*60//piece.minutes or
                any(len(r)!=12 or src._ms(r[0])!=month.ms+i*step or
                    src._ms(r[6])!=month.ms+(i+1)*step-1 for i,r in enumerate(rows))):
            raise ValueError("Serie subhoraria incompleta, duplicada o mixta.")
        trade = month.kind=="klines"
        for r in rows:
            values = r[1:6]+r[7:11] if trade else r[1:6]
            b = parse_candle(src.EPOCH+src._ms(r[0])*src.MS,tuple(values))
            if trade and (b.volume<=0 or not b.number_of_trades or not 0<=b.taker_buy_base_asset_volume<=b.volume
                          or not b.low*b.volume-src.TOLERANCE<=b.quote_asset_volume<=b.high*b.volume+src.TOLERANCE):
                raise ValueError("Actividad o volumen incompatible con la vela.")
        return len(rows)
    except (csv.Error,BadZipFile,ArithmeticError,KeyError,RuntimeError,TypeError) as exc:
        raise ValueError("Mes subhorario defectuoso.") from exc


def fetch(url,limit):
    allowed = (part.url+suffix for a in ASSETS for kind in KINDS for freq in INTERVALS
               for part in plan(a,kind,freq,MONTHS[0],MONTHS[-1]) for suffix in ("",".CHECKSUM"))
    if url not in allowed or limit!=(4096 if url.endswith(".CHECKSUM") else MAX_ZIP):
        raise ValueError("URL o límite fuera de la lista registrada.")
    req = Request(url,headers={"User-Agent":"Quant-Backtest/0.29.0"})
    with build_opener(ProxyHandler({}),ClosedRedirect).open(req,timeout=18) as r:
        length = r.getheader("Content-Length")
        if r.status!=200 or r.geturl()!=url or length and not 0<int(length)<limit:
            raise ValueError("Origen, longitud o estado no verificable.")
        body = r.read(limit)
        if not body or len(body)>=limit or length and len(body)!=int(length):
            raise ValueError("Pieza truncada o excesiva.")
        return body


def acquire_months(root,pieces):
    if not 1<=len(pieces)<=24 or any(type(p) is not Piece for p in pieces) or len(set(pieces))!=len(pieces):
        raise ValueError("Solicitud opcional no registrada.")
    with closing(acquire(location(root))):
        keys = ids(root)
        meta = dict(recipe=RECIPE_SHA,budget={"storage":32},purpose="feasibility")
        if not keys and any(p.name not in ("owner.sqlite3","owner.sqlite3-journal") for p in root.iterdir()):
            raise ValueError("Hay archivos sin registro de adquisición.")
        log = (Journal.load(root,keys[0],verify=True) if keys else Journal.create(root,meta))
        if len(keys)>1 or log.meta!=meta:
            raise ValueError("Registro de descargas incompatible.")
        network = sum(e.get("charge",0) for e in log.events)
        disk = sum(p.stat().st_size for p in root.iterdir())
        known = {e["name"]:e["sha256"] for e in log.events if e["kind"]=="stored"}
        total = 0
        for i,p in enumerate(pieces):
            both = []
            for suffix,limit in ((".CHECKSUM",4096),("",MAX_ZIP)):
                name = p.month.kind+"-"+p.name+suffix
                url = p.url+suffix
                path = _safe(root/name)
                if name in known:
                    body = src._bytes(path,limit)
                    if sha256(body).hexdigest()!=known[name]:
                        raise ValueError("Original opcional modificado.")
                else:
                    if path.exists():
                        raise ValueError("No se sustituye ningún original.")
                    if (network+limit>NETWORK or disk+limit+32*MIB>CACHE
                            or shutil.disk_usage(root).free<RESERVE+limit+32*MIB):
                        raise ValueError("No queda saldo de red o disco para esta solicitud.")
                    log.append("request",url=url,charge=limit)
                    network += limit
                    try:
                        body = fetch(url,limit)
                        if type(body) is not bytes or not 0<len(body)<limit:
                            raise ValueError("Pieza fuera del límite.")
                        with path.open("xb") as out:
                            out.write(body)
                    except Exception as exc:
                        log.append("error",url=url,error=type(exc).__name__)
                        raise
                    log.append("stored",name=name,url=url,sha256=sha256(body).hexdigest(),
                               bytes=len(body),charge=len(body)-limit)
                    network += len(body)-limit
                    disk += len(body)
                both.append(body)
            try:
                count = parse(p,both[1],both[0])
            except ValueError:
                log.append("invalid",url=p.url)
                raise
            total += count
            log.append("verified",url=p.url,rows=count)
            print(f"{i+1}/{len(pieces)} · {p.name} · {count} filas · {network}/{NETWORK} bytes",flush=True)
    return dict(network=network,rows=total)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name,choices in (("asset",ASSETS),("kind",KINDS),("interval",INTERVALS),("start",MONTHS),("end",MONTHS)):
        parser.add_argument("--"+name,required=True,choices=choices)
    pieces = plan(**vars(parser.parse_args()))
    from quant_terminal.discovery.adaptive.inputs import approved
    approved()
    acquire_months(Path.home()/"QuantBacktest"/"ASD-03"/"optional",pieces)


if __name__=="__main__":
    main()
