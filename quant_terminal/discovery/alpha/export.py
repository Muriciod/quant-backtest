"""Dos archivos offline por diario sellado. El llamador ya verificó cadena y cargas bajo bloqueo."""
import csv
from hashlib import file_digest, sha256
from io import StringIO
from pathlib import Path
import shutil
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from ..adaptive.report import _Files, trades_csv
from ..config import canonical, digest
from ..journal import Limit, _safe
from ..resources import MIB
from . import campaign, contract, report


class _Bounded:
    """Comprobar incluso los encabezados y el cierre del directorio ZIP."""
    def __init__(self, stream, folder, allowance, *, reserve_mib=contract.BUDGET["reserve_mib"]):
        self.reserve_mib = reserve_mib
        self.stream, self.folder, self.allowance = stream, folder, allowance
        self.seek, self.tell, self.flush = stream.seek, stream.tell, stream.flush
        self.next_check = 0

    def write(self, data):
        end = self.tell()+len(data)
        if end >= self.next_check:
            room = shutil.disk_usage(self.folder).free-self.reserve_mib*MIB
            self.next_check = self.tell()+min(4*MIB, room)
            if len(data)>room:
                raise Limit(f"La exportación invadiría los {self.reserve_mib/1024:g} GiB de reserva.")
        if end>self.allowance:
            raise Limit("La exportación supera la cuota de la campaña.")
        return self.stream.write(data)


def _lines(files, name, chunks):
    checksum = sha256()
    with files.archive.open(name, "w", force_zip64=True) as target:
        for text in chunks:
            raw = text.encode("utf-8")
            checksum.update(raw)
            target.write(raw)
    files.checksums.append(f"{checksum.hexdigest()}  {name}\n")


def _trials(log, full):
    n = 0
    for key,row in campaign.trials(log,prefix="*"):
        n += 1
        if not full:
            row.pop("summaries")
        yield canonical(dict(key=key,sha256=log.slots[key]["sha"],**row))+"\n"
    if n!=log.meta["budget"]["trials"]:
        raise ValueError("Faltan ensayos en la exportación.")


def _csv(log):
    yield "\ufeffkey,number,family,eligible,pruned,first_veto,score_bp,mean_net\r\n"
    buf = StringIO()
    writer = csv.writer(buf)
    for key,e in log.slots.items():
        if r:=e.get("rank"):
            writer.writerow([key,r["number"],r["family"],r["eligible"],r["pruned"],r["reason"],r["score"],r["net"]])
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate()


def _events(log, manifest):
    chain = log.id
    fields = ("seq","kind","at","key","fold","trial","batch","phase","stage","count","rule","seed",
              "performance","usage","sha","task_sha","choices","prefix","total","match","fingerprint","scenario","ordinal")
    for event in log.events:
        public = {k:event[k] for k in fields if k in event}
        chain = digest([chain,public])
        yield canonical(public)+"\n"
    manifest["export_chain"] = chain


def _write(log, archive, full):
    files = _Files(archive)
    data = report.request(log,"report",{"id":log.id})
    report.write_report(files,data)
    public = {k:data[k] for k in ("id","version","config","protocol","recipe","result_hash","created","updated",
              "budget","usage","counts","attempts","done","match")}
    files.writestr("report.json",canonical(public|log.detail("report")))
    contract.read_recipe()
    root = Path(__file__).parent
    for name in ("recipe.json","methods.json","calibration.json"):
        files.writestr(name,(root/name).read_bytes())
    files.writestr("adaptive-recipe.json",(root.parent/"adaptive"/"recipe.json").read_bytes())
    manifest = dict(id=log.id,full=full,result_hash=data["result_hash"],chain=log.head,timezone="UTC",
                    inputs={k:e["identity"] for k,e in log.slots.items() if e["kind"]=="prepared"},
                    selections={k:e["rule"] for k,e in log.slots.items() if e["kind"]=="selected"},
                    units=dict(net="fracción del capital inicial de 10000 USDT",score="pb del capital inicial",
                               drawdown="fracción del máximo",qty="cantidad lineal firmada",time="segundos UTC"),
                    contents=("Métricas por ventana, eventos sin datos de proceso, propuestas, controles y auditorías."
                              if full else "Resumen de cada ensayo, selección y detalle de sus cuentas."),
                    note="Las entradas crudas y el diario privado quedan fuera. Los descartes interiores se reconstruyen "
                         "con la receta, el código y las fuentes verificadas. No hay exteriores de los descartes. "
                         "trials.jsonl conserva parámetros, vetos y huellas. sha256 remite al registro compacto original. "
                         "SHA256SUMS cubre el contenido exportado excepto el índice. La cadena pública, si existe, "
                         "parte del ID y encadena SHA-256 de [anterior,evento] en JSON UTF-8 canónico.")
    _lines(files,"trials.jsonl",_trials(log,full))
    _lines(files,"summary.csv",_csv(log))
    if full:
        _lines(files,"events.jsonl",_events(log,manifest))
    for key,e in log.slots.items():
        if full and e["kind"]=="supplement_done":
            files.writestr(f"diagnostic/{key}.json",canonical(log.detail(key)))
        if e.get("rank") or e["kind"] not in ("finished","proposed"):
            continue
        selected = key.rsplit("-",1)[-1][:1] in ("e","f")
        if not (selected or full):
            continue
        row = log.detail(key)
        if e["kind"]=="finished":
            row.pop("inputs",None)
            if selected:
                trades_csv(files,key,row)
        files.writestr(f"detail/{key}.json",canonical(row))
    files.writestr("manifest.json",canonical(manifest))
    archive.writestr("SHA256SUMS","".join(files.checksums))


def _suffix(path):
    # Nombre corto para perfiles largos de Windows. SHA256SUMS conserva las huellas completas.
    with _safe(path).open("rb") as f:
        return file_digest(f,"sha256").hexdigest()[:24]+".zip"


def export(log,full,*,write=_write):
    if type(full) is not bool or log.events[-1]["kind"]!="completed":
        raise ValueError("Solo se exportan campañas terminadas.")
    folder = log.path.parent
    prefix = log.id+(".full." if full else ".report.")
    existing = list(folder.glob(prefix+"*.zip"))
    if existing:
        output = existing[0]
        if len(existing)!=1 or output.name!=prefix+_suffix(output):
            raise ValueError("Hay una exportación duplicada o alterada. Se conserva sin sobrescribir.")
    else:
        used = sum(_safe(p).stat().st_size for p in folder.glob(log.id+".*"))
        allowance = log.meta["budget"]["output"]*MIB-used
        if allowance < 128*1024:
            raise Limit("No queda presupuesto para la exportación.")
        partial = folder/(prefix+uuid4().hex[:16]+".part")
        with partial.open("xb") as stream:
            try:
                with ZipFile(_Bounded(stream,folder,allowance),"w",ZIP_DEFLATED,compresslevel=6) as archive:
                    write(log,archive,full)
                stream.close()
                output = folder/(prefix+_suffix(partial))
                partial.rename(output)
            except BaseException:
                stream.close()
                partial.unlink(missing_ok=True)
                raise
    return dict(path=str(output),bytes=output.stat().st_size,result_hash=log.events[-1]["fingerprint"])
