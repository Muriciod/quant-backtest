"""Preparación acotada de ASD-05. No forma parte del ejecutable."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
import shutil
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from quant_terminal.discovery.alpha import inputs
from quant_terminal.discovery.futures.contract import HISTORY
from quant_terminal.discovery.futures.sources import _bytes
from quant_terminal.discovery.journal import acquire, _safe
from quant_terminal.discovery.multi import data
from quant_terminal.discovery.resources import MIB
from .sources_0280 import ClosedRedirect, Exhausted, Transfers, _new, utc

ALLOWED = {m.url+s for f in (5, 15) for m in data.catalog(f) for s in ("", ".CHECKSUM")}
LIMIT = 4096*MIB
RESERVE = DISK = 8192*MIB
PASS = 240*(data.ZIP_LIMIT+data.CHECK_LIMIT)
RECOVERY = 256*(2*data.DAY_LIMIT+data.CHECK_LIMIT)*3


class Acquisition(Transfers):
    def __init__(self, root):
        super().__init__(root)
        self.days = {f: {u for u in self.attempts if "/daily/" in u and f"/{f}m/" in u
                         and u.endswith(".CHECKSUM")} for f in (5, 15)}

    def fetch(self, item, suffix):
        path = data.path(self.root, item, suffix)
        url = item.api if suffix == ".json" else item.url+suffix
        if item.day:
            with self.lock:
                self.days[item.minutes].add(item.url+".CHECKSUM")
                if len(self.days[item.minutes]) > 256:
                    raise Exhausted("Tope de días de recuperación.")
        elif url not in ALLOWED:
            raise ValueError("URL no registrada.")
        limit = data.CHECK_LIMIT if suffix == ".CHECKSUM" else data.DAY_LIMIT if item.day else data.ZIP_LIMIT
        if path.exists() or path.name in self.originals:
            raw = _bytes(path, limit)
            if sha256(raw).hexdigest() != self.originals.get(path.name):
                raise ValueError("Cambió un original privado.")
            return raw
        while self.attempts[url] < 3:
            with self.lock:
                self.guard()
                if self.downloaded+limit > LIMIT or self.cached+4*data.ZIP_LIMIT > DISK:
                    raise Exhausted("Cuota agotada.")
                self.log("request", url=url, network=limit)
                self.attempts[url] += 1
                self.requests += 1
                self.downloaded += limit
            request = Request(url, headers={"User-Agent": "Quant-Backtest/0.31.0 (public archive)"})
            try:
                with build_opener(ClosedRedirect).open(request, timeout=18) as response:
                    if response.geturl() != url or response.status != 200:
                        raise ValueError("Respuesta no verificable.")
                    size = int(response.getheader("Content-Length", "0"))
                    if not 0 <= size <= limit:
                        raise ValueError("Longitud excesiva.")
                    raw = response.read(limit)
                    if not raw or size and len(raw) != size or not size and len(raw) == limit:
                        raise ValueError("Respuesta incompleta.")
            except (OSError, ValueError) as exc:
                with self.lock:
                    self.errors += 1
                    self.log("error", url=url, error=type(exc).__name__, reason=str(exc)[:120])
                if isinstance(exc, HTTPError):
                    if exc.code in (418, 429):
                        raise Exhausted("Límite del servidor. Revisar el registro antes de reanudar.") from exc
                    if exc.code == 404:
                        break
                sleep(self.attempts[url])
                continue
            with self.lock:
                self.guard()
                digest = sha256(raw).hexdigest()
                self.log("cache", name=path.name, sha256=digest, cached=len(raw))
                self.cached += len(raw)
                self.originals[path.name] = digest
                with path.open("xb") as out:
                    out.write(raw)
            return raw
        if not item.day:
            raise ValueError("Objeto mensual no disponible.")

    def inspect(self, item):
        originals = []

        def fetch(d, suffix):
            raw = self.fetch(d, suffix)
            if raw:
                originals.append(data.record(d, suffix, raw))
            return raw

        proof = fetch(item, ".CHECKSUM")
        frame = data.decode(item, fetch(item, ""), proof, fetch)
        return dict(symbol=item.symbol, period=item.period, kind=item.kind, minutes=item.minutes,
                    originals=originals, rows=len(next(iter(frame.values()))),
                    inactive=int((frame["volume"] == 0).sum()) if "volume" in frame else 0)


def run():
    root = data.data_root()
    with closing(acquire(root.parent/"acquisition")):
        root.mkdir(exist_ok=True)
        free = shutil.disk_usage(root).free
        used = sum(p.stat().st_size for p in root.iterdir() if p.is_file())
        budget = _safe(root/"budget.json")
        if (free < RESERVE+PASS+RECOVERY or used+PASS+RECOVERY > DISK or (root/"eligibility-r2.json").exists()
                or used and not budget.exists()):
            raise Exhausted("Espacio insuficiente, carpeta ajena o preflight cerrado.")
        terms = dict(protocol=data.PROTOCOL, recipe=data.RECIPE_SHA, network=LIMIT, disk=DISK, reserve=RESERVE)
        if not budget.exists():
            _new(budget, terms | dict(free=free, utc=utc()))
        elif not terms.items() <= json.loads(budget.read_bytes()).items():
            raise ValueError("El presupuesto no coincide.")
        verified = inputs.preflight()
        ledger = Acquisition(root)
        print(f"Libres {free} B. Cota por pasada + recuperación {PASS+RECOVERY} B. Reserva {RESERVE} B.", flush=True)
        excluded = []
        records = []
        minutes = [60, 240]
        for freq in (5, 15):
            try:
                with ThreadPoolExecutor(max_workers=4) as pool:
                    items = list(data.catalog(freq))
                    batch = []
                    for i in range(0, len(items), 12):
                        batch.extend(pool.map(ledger.inspect, items[i:i+12]))
                        print(freq, len(batch), ledger.cached, ledger.errors, flush=True)
                records = batch
                minutes = ([5, 15] if freq == 5 else [15])+minutes
                break
            except ValueError as exc:
                print(f"Exclusión {freq}m · {exc}", flush=True)
                excluded.append(dict(minutes=freq, reason=str(exc), completed=len(batch)))
        ledger.guard()
        proof = dict(id="ASD-05", protocol=data.PROTOCOL, recipe=data.RECIPE_SHA, labels=False, returns=False,
                     addendum=data.ADDENDUM,
                     minutes=minutes, source_sha256=HISTORY["sha256"], source_months=verified["months"],
                     records=records, excluded=excluded, utc=utc(), requests=ledger.requests, errors=ledger.errors,
                     retained_bytes=ledger.cached, network_charged=ledger.downloaded, free_start=free,
                     free_end=shutil.disk_usage(root).free, coverage=data.coverage(records, minutes))
        print(_new(root/"eligibility-r2.json", proof))


if __name__ == "__main__":
    run()
