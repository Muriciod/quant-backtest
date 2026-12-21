"""El ZIP breve omite el diario y las series. La opción completa conserva el detalle."""
import csv
from io import StringIO
from pathlib import Path
import shutil

from ..adaptive.report import _Files
from ..alpha.export import _events, _lines, export as publish
from ..config import canonical
from ..journal import Limit
from ..resources import MIB
from . import campaign, contract as c, report


def _csv(log):
    yield "key,rule,asset,side,step,family,profile,eligible,selected,score_bp,net,stress,reasons\r\n"
    chosen = {e["trial"] for e in log.events if e["kind"]=="selected"}
    buf = StringIO()
    writer = csv.writer(buf)
    for key,e in log.slots.items():
        if r:=e.get("rank"):
            writer.writerow([key,r["number"],r["asset"],r["side"],r["step"],r["family"],r["profile"],
                             r["eligible"],key in chosen,r["score"],r["net"],r["stress"],"|".join(r["reasons"])])
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate()


def _write(log,archive,full):
    files = _Files(archive)
    data = report.result(log)
    files.writestr("report.json",canonical(data))
    c.read_recipe()
    for name in c.HASHES:
        files.writestr(name+".json",Path(__file__).with_name(name+".json").read_bytes())
    manifest = dict(id=log.id,full=full,chain=log.head,result_hash=data["result_hash"],
                    inputs=log.slots.get("panel",{}).get("identity"),evidence=c.EVIDENCE,
                    units="UTC en segundos, patrimonio en USDT, retornos como fracción, score en pb",
                    note="Requiere programa, receta y originales verificados para reconstruir interiores. "
                         "No incluye históricos, rutas locales ni retornos exteriores de descartes.")
    msg = ["# ASD-05 · Multi-Strategy Alpha Discovery","Histórico reutilizado 2021–22" if
           data["config"]["source"]=="asd05" else "Precios ficticios",
           "Los cinco contratos son supervivientes conocidos. Ejecución OHLC y margen hipotético. "
           "Calibración reducida. Sin confirmación ni operaciones reales.",
           f'{data["stats"]["done"]} ensayos, {data["stats"]["eligible"]} elegibles interiores.']
    if d:=data["decision"]:
        msg += ["Candidatura exploratoria." if d["candidate"] else "Sin candidatura completa.",
                f'Media de tres cuentas independientes de 10.000 USDT · base {d["mean"]:.3%}, adversa {d["adverse"]:.3%}.']
    for f in data["folds"]:
        key = "e"+str(f["fold"])
        m = f["window"]["base"]
        msg += [f'## Corte {f["fold"]+1}',f["description"],
                f'{m["count"]} cierres · base {f["net"]*10000:.2f} USDT · adverso {f["stress"]*10000:.2f} USDT · '
                f'caída {m["drawdown"]:.2%} · liquidaciones {m["liquidations"]}.']
        if not full:
            files.writestr(f"trades/{key}.json",canonical(campaign.base_trades(log,log.detail(key)["window"])))
    for name,r in data["calibration"].items():
        msg.append(f'{name} · {r["candidates"]}/{r["n"]} candidaturas ficticias.')
    files.writestr("informe.md","\n\n".join(msg)+"\n")
    _lines(files,"summary.csv",_csv(log))
    if full:
        _lines(files,"events.jsonl",_events(log,manifest))
        _lines(files,"trials.jsonl",(canonical(row|dict(key=k))+"\n" for k,row in campaign.trials(log)))
        for k,e in log.slots.items():
            if not e.get("rank") and "sha" in e and k!="report":
                files.writestr(f"detail/{k}.json",canonical(log.detail(k)))
    files.writestr("manifest.json",canonical(manifest))
    archive.writestr("SHA256SUMS","".join(files.checksums))


def export(log,full):
    estimate = (log.path.stat().st_size if full else log.meta["budget"]["trials"]*200+MIB)
    if shutil.disk_usage(log.path.parent).free<8192*MIB+estimate:
        raise Limit("Espacio insuficiente para el ZIP y la reserva.")
    return publish(log,full,write=_write)
