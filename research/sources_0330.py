"""Adquisición separada del EXE. Catálogo cerrado, sin etiquetas ni retornos."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import shutil
import sys
from threading import Event
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from quant_terminal.discovery.futures.contract import ASSETS
from quant_terminal.discovery.journal import acquire, location, _safe
from quant_terminal.discovery.resources import MIB
from .sources_0280 import ClosedRedirect, Exhausted, Transfers, ROOT

HOME = Path.home()/"QuantBacktest"
RAW = HOME/"ASD-06"/"originals"
BUDGET = 20480*MIB
RESERVE = 10240*MIB
KINDS = ("klines", "markPriceKlines", "fundingRate", "indexPriceKlines")
GRIDS = {"15m": 1, "5m": 2, "1m": 6, "1h": 1, "fundingRate": 1}


def catalog():
    for step in ("fundingRate", "1h", "15m", "5m", "1m"):
        for asset in ASSETS:
            for year in range(2021, 2025):
                for month in range(1, 13):
                    kinds = KINDS[2:3] if step == "fundingRate" else KINDS[3:] if step == "1h" else KINDS[:2]
                    for kind in kinds:
                        yield kind, asset+"USDT", step, f"{year}-{month:02}"


def address(key):
    kind, symbol, step, period = key
    if key not in ALLOWED:
        raise ValueError("Serie fuera del registro.")
    interval = "" if step == "fundingRate" else step+"/"
    name = f"{symbol}-{step}-{period}.zip"
    return kind+"-"+name, f"https://data.binance.vision/data/futures/um/monthly/{kind}/{symbol}/{interval}{name}"


ALLOWED = frozenset(catalog())


def prior(key):
    kind, symbol, step, _ = key
    name, _ = address(key)
    raw = ROOT/"market-data/raw"
    paths = [HOME/("ASD-02" if step == "fundingRate" else "ASD-05")/"data"/name]
    if kind in KINDS[2:]:
        paths.append(raw/"um-0100"/kind/name.removeprefix(kind+"-"))
    if step == "fundingRate":
        paths.append(raw/"carry-0130"/symbol/name.removeprefix(kind+"-"))
    return next((p for p in paths if p.is_file() and p.with_suffix(".zip.CHECKSUM").is_file()), None)


def checked(body, proof, name):
    fields = proof.split()
    if (len(fields) != 2 or fields[0].lower() != sha256(body).hexdigest().encode()
            or fields[1].removeprefix(b"*") != name.encode()):
        raise ValueError("CHECKSUM inválido en "+name)


class Cache(Transfers):
    def __init__(self, root):
        super().__init__(root)
        self.stop = Event()

    def fetch(self, url, limit):
        while self.attempts[url] < 3:
            with self.lock:
                if (self.stop.is_set() or self.downloaded+limit > BUDGET
                        or shutil.disk_usage(self.root).free < RESERVE+64*MIB):
                    raise Exhausted("Reserva de ASD-06 o servidor no disponible.")
                self.log("request", url=url, network=limit)
                self.downloaded += limit
                self.attempts[url] += 1
            try:
                req = Request(url, headers={"User-Agent": "Quant-Backtest/0.33.0 (public archive)"})
                with build_opener(ClosedRedirect).open(req, timeout=30) as res:
                    size = int(res.getheader("Content-Length", 0))
                    if res.status != 200 or res.geturl() != url or not 0 <= size < limit:
                        raise ValueError("Respuesta no verificable.")
                    data = res.read(limit)
                    if not 0 < len(data) < limit or size and len(data) != size:
                        raise ValueError("Datos incompletos.")
            except (OSError, ValueError) as exc:
                with self.lock:
                    self.log("error", url=url, error=type(exc).__name__, reason=str(exc)[:150])
                if isinstance(exc, HTTPError):
                    if exc.code in (418, 429, 403):
                        self.stop.set()
                        raise Exhausted("Límite del proveedor.") from exc
                    if exc.code == 404:
                        break
                sleep(self.attempts[url])
                continue
            with self.lock:
                self.downloaded += len(data)-limit
                self.log("received", url=url, network=len(data)-limit, bytes=len(data), sha256=sha256(data).hexdigest())
            return data
        raise ValueError("No disponible "+url)

    def prepare(self, key):
        name, url = address(key)
        limit = GRIDS[key[2]]*MIB
        path = _safe(self.root/name)
        local = None if path.exists() else prior(key)
        payload = []
        for suffix, cap in ((".CHECKSUM", 4096), ("", limit)):
            dest = _safe(self.root/(name+suffix))
            source = _safe(local.with_name(local.name+suffix)) if local and not dest.exists() else dest
            if source.is_file():
                if source.stat().st_size > cap:
                    raise ValueError("Exceso de tamaño.")
                body = source.read_bytes()
                if dest.exists() and sha256(body).hexdigest() != self.originals.get(dest.name):
                    raise ValueError("Original alterado "+name)
            else:
                body = self.fetch(url+suffix, cap)
            payload.append((dest, body))
        checked(payload[1][1], payload[0][1], name.split("-", 1)[1])
        with self.lock:
            if shutil.disk_usage(self.root).free < RESERVE+limit+4096:
                raise Exhausted("Espacio insuficiente.")
            for dest, body in payload:
                if not dest.exists():
                    self.log("cache", name=dest.name, sha256=sha256(body).hexdigest(), url=url+dest.name[len(name):],
                             cached=len(body), copied=len(body) if local else 0)
                    with dest.open("xb") as out:
                        out.write(body)


def run(download=False):
    root = location(RAW)
    with closing(acquire(root)):
        cache = Cache(root)
        keys = list(catalog())
        pending = [k for k in keys if not (root/address(k)[0]).exists()]
        missing = [k for k in pending if not prior(k)]
        upper = sum(GRIDS[k[2]]*MIB+4096 for k in missing)
        free = shutil.disk_usage(root).free
        print(dict(total=len(keys), pending=len(pending), local=len(pending)-len(missing),
                   missing=len(missing), max_bytes=upper, used=cache.downloaded, free=free), flush=True)
        if not download:
            return
        if cache.downloaded+upper > BUDGET or free < RESERVE+upper+1024*MIB:
            raise Exhausted("Revisar presupuesto antes de adquirir.")
        failed = []
        def check(key):
            try:
                cache.prepare(key)
            except ValueError as exc:
                return str(exc)
        with ThreadPoolExecutor(4) as executor:
            for i, error in enumerate(executor.map(check, keys), 1):
                if error:
                    failed.append(error)
                    print(error, flush=True)
                if i % 50 == 0:
                    print(i, cache.downloaded, len(failed), flush=True)
        print("Fin", cache.downloaded, len(failed))
        if failed:
            raise ValueError("Revisar faltantes.")


if __name__ == "__main__":
    run(sys.argv[1:] == ["--download"])
