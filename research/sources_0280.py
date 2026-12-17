"""Adquisición pública mensual de ASD-02. Sin etiquetas, ajustes ni evaluación económica."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, UTC
from hashlib import sha256
import json
from pathlib import Path
import shutil
from threading import Lock
from time import monotonic, process_time, sleep
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from quant_terminal.discovery.config import canonical
from quant_terminal.discovery.futures import sources as src
from quant_terminal.discovery.futures.contract import ASSETS, BUDGET, PROTOCOL, RECIPE_SHA
from quant_terminal.discovery.futures.panel import validate
from quant_terminal.discovery.journal import _safe, acquire, location
from quant_terminal.discovery.resources import MIB

MAX_PAYLOAD = src.MAX_PAYLOAD
DISK = BUDGET["cache_mib"]*MIB
NETWORK = BUDGET["download_mib"]*MIB
COPIES = BUDGET["copies_mib"]*MIB
RESERVE = BUDGET["reserve_mib"]*MIB
ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {u for m in src.catalog() for u in (m.url,m.url+".CHECKSUM",m.api)}


class Exhausted(Exception):
    pass


class Changed(ValueError):
    pass


def utc():
    return datetime.now(UTC).isoformat()


class ClosedRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Redirección no autorizada.")


def download(url, limit):
    if url not in ALLOWED or not 1 <= limit <= MAX_PAYLOAD:
        raise ValueError("Solicitud fuera de la lista mensual.")
    req = Request(url,headers={"User-Agent":"Quant-Backtest/0.28.0 (bounded public archive)"})
    with build_opener(ClosedRedirect).open(req, timeout=18) as response:
        if response.geturl() != url or response.status != 200:
            raise ValueError("Respuesta oficial no verificable.")
        length = response.getheader("Content-Length")
        if length and int(length) > limit:
            raise ValueError("El mes supera el límite de respuesta.")
        payload = response.read(limit)
        if not payload or length and len(payload) != int(length) or len(payload) == limit:
            raise ValueError("Respuesta truncada o demasiado grande.")
        return payload


class Transfers:
    def __init__(self, root):
        self.root = location(root)
        self.ledger = _safe(root/"requests.jsonl")
        self.lock = Lock()
        self.downloaded = self.copied = self.cached = 0
        self.requests = self.errors = 0
        self.cpu = 0
        self.started = monotonic()
        self.retry_after = 0.
        self.attempts = Counter()
        self.originals = {}
        if self.ledger.exists():
            for line in self.ledger.read_text(encoding="utf8").splitlines():
                e = json.loads(line)
                self.downloaded += e.get("network",0)
                self.cached += e.get("cached",0)
                self.copied += e.get("copied",0)
                self.cpu = max(self.cpu,e["cpu"])
                if e["event"] == "request":
                    self.attempts[e["url"]] += 1
                    self.requests += 1
                if e["event"] == "error":
                    self.errors += 1
                if e["event"] == "cache":
                    self.originals[e["name"]] = e["sha256"]
        self.initial_cpu = self.cpu

    def log(self, event, **data):
        entry = canonical(dict(event=event,at=utc(),cpu=self.initial_cpu+process_time(),**data))
        with self.ledger.open("a",encoding="utf8") as f:
            f.write(entry+"\n")
            f.flush()

    def guard(self):
        if self.initial_cpu+process_time() >= 900 or monotonic()-self.started > 14400:
            raise Exhausted("Sin margen de CPU o plazo para el preflight.")
        if shutil.disk_usage(self.root).free < RESERVE+32*MIB:
            raise Exhausted("Reserva de disco insuficiente.")

    def get(self, item, part, fetch=download):
        url = {"zip":item.url, "check":item.url+".CHECKSUM", "rest":item.api}[part]
        size = src.LIMITS[part]
        with self.lock:
            self.guard()
            if self.downloaded+size > NETWORK or self.cached+size > DISK or self.attempts[url] >= 3:
                raise Exhausted("Sin saldo para otra solicitud.")
            self.log("request",url=url,network=size)
            self.attempts[url] += 1
            self.requests += 1
            self.downloaded += size
        try:
            data = fetch(url,size)
            if type(data) is not bytes or not 0 < len(data) <= size:
                raise ValueError("Carga no válida.")
        except Exception as exc:
            with self.lock:
                self.errors += 1
                code = getattr(exc,"code",None)
                self.log("error",url=url,error=type(exc).__name__,code=code,reason=str(exc)[:180])
                if code in (418,429):
                    seconds = exc.headers.get("Retry-After","60")
                    self.retry_after = max(self.retry_after,monotonic()+(int(seconds) if seconds.isdigit() else 60))
            raise
        with self.lock:
            self.log("received",url=url,network=len(data)-size,bytes=len(data),sha256=sha256(data).hexdigest())
            self.downloaded += len(data)-size
        return data

    def save(self, item, part, data, local=False):
        size = len(data)
        with self.lock:
            self.guard()
            if (local and self.copied+size > COPIES or self.cached+size > DISK
                    or size > src.LIMITS[part]):
                raise Exhausted("Se alcanzó la cuota de copia o caché.")
            path = src.cache_file(self.root,item,part)
            if path.exists():
                raise ValueError("No se sustituye un original.")
            checksum = sha256(data).hexdigest()
            self.log("cache",name=path.name,sha256=checksum,cached=size,copied=size if local else 0)
            self.originals[path.name] = checksum
            self.cached += size
            if local:
                self.copied += size
            with path.open("xb") as out:
                out.write(data)

    def fetch(self,item,part):
        path = src.cache_file(self.root,item,part)
        if path.exists():
            data = src._bytes(path,src.LIMITS[part])
            if sha256(data).hexdigest() != self.originals.get(path.name):
                raise Changed("Un original diverge del registro de adquisición.")
            return data
        if path.name in self.originals:
            raise Changed("Falta un original registrado.")
        url = {"zip":item.url,"check":item.url+".CHECKSUM","rest":item.api}[part]
        while self.attempts[url] < 3:
            delay = self.retry_after-monotonic()
            if delay > 600:
                raise Exhausted("El servidor exige una espera prolongada.")
            if delay > 0:
                sleep(delay)
            try:
                body = self.get(item,part)
            except HTTPError as exc:
                if exc.code not in (408,429,500,502,503,504):
                    return None
            except (OSError, ValueError):
                pass
            else:
                self.save(item,part,body)
                return body
            if self.attempts[url] < 3:
                sleep(self.attempts[url])
        return None


def local_pair(item):
    base = ROOT/"market-data"/"raw"
    for folder in (base/"um-0100"/item.kind, base/"um-0110"/item.kind,
                   base/"um-0120"/"supplements"/item.kind, base/"carry-0130"/item.symbol):
        if item.kind == "klines" and folder.parent.name == "carry-0130":
            continue
        target = folder/item.filename
        check = target.with_suffix(".zip.CHECKSUM")
        if not target.is_file() or not check.is_file():
            continue
        try:
            payload = src._bytes(_safe(target), MAX_PAYLOAD)
            proof = src._bytes(_safe(check),src.LIMITS["check"])
            src.archive(item,payload,proof)
            return payload,proof
        except (OSError,ValueError):
            continue
    return None


def _inspect(item, ledger):
    issues = []
    payload = proof = page = zipped = api = None
    local = item in ledger.local
    try:
        proof = ledger.fetch(item,"check")
        if proof:
            payload = ledger.fetch(item,"zip")
        if payload:
            zipped = src.archive(item,payload,proof)
        else:
            issues.append("ZIP con CHECKSUM no disponible")
    except Changed:
        raise
    except ValueError as exc:
        issues.append("ZIP · "+str(exc)[:120])
    if item.funding or not zipped:
        try:
            page = ledger.fetch(item,"rest")
            if page:
                api = src.rest(item,page)
            else:
                issues.append("REST mensual no disponible")
        except Changed:
            raise
        except ValueError as exc:
            issues.append("REST · "+str(exc)[:120])
    stats = dict(symbol=item.symbol,kind=item.kind,period=item.period,
                 expected=item.hours//(8 if item.funding else 1),rows=0,proxy=0,source="",first="",last="")
    try:
        values = src.combine(item,zipped,api)
    except ValueError as exc:
        return None,stats | {"notes":" · ".join(issues+[str(exc)])}
    record = src.record(item, payload if zipped else None, proof, page if api else None, local)
    types = (["local" if local else "ZIP"] if zipped else []) + (["REST"] if api else [])
    times = [p.at if item.funding else p.timestamp for p in values]
    stats.update(rows=len(values),source="+".join(types),first=times[0].isoformat(),last=times[-1].isoformat(),
                 proxy=sum(p.mark is None for p in values) if item.funding else 0,notes=" · ".join(issues))
    return record,stats


def _new(path, value):
    raw = (canonical(value)+"\n").encode()
    if path.exists():
        if _safe(path).read_bytes() != raw:
            raise ValueError("El control previo ya existe con otra huella.")
    else:
        with path.open("xb") as f:
            f.write(raw)
    return sha256(raw).hexdigest()


def _audit(root, ledger):
    items = list(src.catalog())
    ledger.local = set()
    for m in items:
        pair = local_pair(m)
        if pair is None:
            continue
        for part,content in zip(("zip","check"),pair,strict=True):
            path = src.cache_file(root,m,part)
            if path.exists():
                if src._bytes(path,src.LIMITS[part]) != content:
                    raise ValueError("Cambió el original local.")
            else:
                ledger.save(m,part,content,local=True)
        ledger.local.add(m)
    print(f"{len(ledger.local)} originales locales íntegros antes de usar red.",flush=True)
    rows, valid = [], {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i,(item,(record,row)) in enumerate(zip(items,pool.map(lambda m:_inspect(m,ledger),items),strict=True),1):
            rows.append(row)
            if record:
                valid[item] = record
            if i%12 == 0:
                print(f"{i}/360 meses por tipo, {len(valid)} admitidos, {ledger.requests} solicitudes, "
                      f"{ledger.errors} errores, {ledger.downloaded/MIB:.2f} MiB computados.",flush=True)
    design,assets = src.choose(valid)
    sha = None
    if design:
        data = dict(recipe=RECIPE_SHA,design=design,assets=assets,
                    records=[valid[m] for m in src.catalog(design,assets)])
        sha = _new(root/"manifest.json",data)
        pinned = dict(sha256=sha,design=design,assets=assets)
        from quant_terminal.discovery.futures.contract import start_date, windows
        for series in src.history(root,pinned):
            ledger.guard()
            validate(*series,start_date(design),windows(design,2)[-1][1])
    _new(root/"coverage.json",rows)
    ledger.guard()
    result = dict(design=design,assets=assets,sha256=sha,verdict="apto" if design else "bloqueado",
                  protocol=PROTOCOL,synthetic=src.SYNTHETIC_VERDICT,recipe=RECIPE_SHA,valid=len(valid),
                  attempted=len(items),copied=ledger.copied,cached=ledger.cached,network_charged=ledger.downloaded,
                  local=len(ledger.local),requests=ledger.requests,errors=ledger.errors,utc=utc(),
                  cpu=ledger.initial_cpu+process_time(),wall=monotonic()-ledger.started,
                  reserved=RESERVE,free_after=shutil.disk_usage(root).free)
    _new(root/"preflight.json",result)
    print(canonical(result))


def run(resume=False):
    root = location(src.data_root())
    if (root/"preflight.json").exists() or resume != (root/"budget.json").is_file():
        raise ValueError("Preflight cerrado o continuación incorrecta.")
    root.mkdir(exist_ok=resume,parents=True)
    owner = acquire(root.parent/"acquisition")
    try:
        ledger = Transfers(root)
        if not resume:
            available = shutil.disk_usage(root).free
            if available < RESERVE+DISK or list(root.iterdir()):
                raise Exhausted("Sin reserva inicial o carpeta no vacía.")
            _new(root/"budget.json",dict(network=NETWORK,copies=COPIES,cache=DISK,reserve=RESERVE,
                                          available=available,cpu=900,utc=utc(),protocol=PROTOCOL,
                                          recipe=RECIPE_SHA,synthetic=src.SYNTHETIC_VERDICT))
        try:
            _audit(root,ledger)
        finally:
            ledger.log("stop",seconds=monotonic()-ledger.started)
    finally:
        owner.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume",action="store_true")
    run(parser.parse_args().resume)
