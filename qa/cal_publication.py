"""Publicación de una ejecución ya cerrada. Sin generador, ajuste o simulación."""
from collections import Counter, defaultdict
from hashlib import sha256

from quant_terminal.discovery.config import canonical
from quant_terminal.discovery.diagnosis import share
from quant_terminal.discovery.journal import ids
from .cal_pilot import REGISTRATION, pilot

LAUNCHER = "99d3cda2021d381764d95e0cb5e5ac8e9d4ab6d0"


def publication(log):
    data = share.package(log)
    if data["decision"]["preset"]!="pilot" or not data["decision"]["complete"]:
        raise ValueError("Se requiere la reserva cerrada.")
    first = set(share.examples(data["records"]))
    samples = {}
    stages = defaultdict(lambda:defaultdict(Counter))
    for r in data["records"]:
        i = r["index"]
        detail = log.detail(f"p{i}")
        if i in first:
            samples[str(i)] = detail
        for version,out in detail["engines"].items():
            counts = stages[r["case"]][version]
            counts.update(out["stats"])
            for f in out["folds"]:
                counts.update(folds=1,proposed_folds=int(f["matches"]>0),
                              eligible_folds=int(f["eligible_matches"]>0),selected=int(f["match_rank"]==1),
                              passed=int(f["loss"]=="recuperada en el corte"))
                counts["loss · "+f["loss"]] += 1
                for key in ("first","overlap","execution"):
                    counts.update({key+" · "+k:n for k,n in f[key].items()})
    data.update(registration=REGISTRATION,launcher=LAUNCHER,database_sha256=share._sha(log.path),
                stages=stages)
    return data,samples


def save(name,data,private):
    fields = []
    for k,v in sorted(data.items()):
        value = "[\n"+",\n".join(map(canonical,v))+"\n]" if k=="records" else canonical(v)
        fields.append(canonical(k)+":"+value)
    raw = ("{\n"+",\n".join(fields)+"\n}\n").encode()
    if any(secret in raw for secret in (private.encode(),b"Users",b"OneDrive",b"AppData",b"sqlite3",b"token")):
        raise ValueError("El resultado no puede contener datos privados.")
    target = share.RESULTS/(name+".json")
    if target.exists():
        if target.read_bytes()!=raw:
            raise ValueError("La publicación ya existe con otro contenido.")
    else:
        with target.open("xb") as f:
            f.write(raw)
    print(name,len(raw),sha256(raw).hexdigest(),flush=True)


def main():
    app = pilot()
    sid, = ids(app.root)
    if (app.profile/"primary.ref").read_text(encoding="ascii").split()!=[sid,LAUNCHER]:
        raise ValueError("No coincide el inicio registrado.")
    log = app._load(sid,verify=True)
    before = share._sha(log.path)
    data,samples = publication(log)
    if data["database_sha256"]!=before:
        raise ValueError("Cambió el diario.")
    save("examples",samples,sid)
    save("pilot",data,sid)
    print(data["result_hash"],data["metrics"])


if __name__=="__main__":
    main()
