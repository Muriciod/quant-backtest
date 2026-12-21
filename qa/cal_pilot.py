"""Única apertura del piloto registrado. Nunca ejecuta la calibración nocturna."""
from contextlib import closing
import os
from pathlib import Path
import subprocess
from uuid import uuid4

from quant_terminal.discovery.alpha import runtime as base
from quant_terminal.discovery.diagnosis import contract as c
from quant_terminal.discovery.diagnosis.runtime import Diagnosis
from quant_terminal.discovery.journal import acquire, ids, location, _safe

REGISTRATION = "c39a0b3557bb516ab2f8ade132419c56e21c2179"


def publication(revision):
    def git(*args):
        return subprocess.check_output(["git",*args],text=True).strip()
    if (git("branch","--show-current")!="main" or git("rev-parse","HEAD")!=revision
            or git("status","--porcelain") or git("ls-remote","origin","refs/heads/main").split()[0]!=revision):
        raise ValueError("La publicación verificada debe coincidir con el árbol limpio.")
    git("merge-base","--is-ancestor",REGISTRATION,revision)
    c.read_recipe()


def pilot():
    folder = Path(os.environ["LOCALAPPDATA"])/"QuantTerminal"/"qa-cal032"/"pilot"
    return Diagnosis(location(folder))


def reserve(app,revision,resume):
    publication(revision)
    with closing(acquire(app.profile)):
        keys = ids(app.root)
        marker = _safe(app.profile/"primary.ref")
        hw = base.hardware(app.profile)
        if resume:
            sid,code = marker.read_text(encoding="ascii").split()
            if keys!=[sid] or code!=revision:
                raise ValueError("La reserva no se puede modificar.")
            log = app._load(sid,verify=True)
            if base.state(log) not in ("paused","interrupted"):
                raise ValueError("Solo puede continuar un piloto interrumpido.")
        else:
            if keys or marker.exists():
                raise ValueError("Esta reserva ya fue abierta.")
            spec = c.experiment({},"pilot")
            log = base.create(app.root,spec,hw,c=c)
            base._commands(log)
            with marker.open("x",encoding="ascii") as file:
                file.write(log.id+" "+revision)
                file.flush()
                os.fsync(file.fileno())
        if log.meta["config"]!=c.experiment({},"pilot"):
            raise ValueError("Diario ajeno al piloto.")
        token = uuid4().hex
        usage = base.prior(log)
        limits = c.limits(hw,log.meta["config"],log.path.stat().st_size//base.MIB)
        for k in ("ram","workers"):
            limits[k] = min(limits[k],log.meta["budget"][k])
        c.guard(usage|dict(ram=0,free=hw["free"],available=hw["available"],age=0),limits,"prepare")
        base.transition(log,"queued",token=token,limits=limits,hardware=hw,usage=usage)
        return token,log.id


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=("open","resume","status"))
    parser.add_argument("--published")
    args = parser.parse_args()
    app = pilot()
    if args.action=="status":
        (sid,) = ids(app.root)
        row = app.request("status",dict(id=sid))
        print({k:row.get(k) for k in ("state","phase","progress","usage","bytes","eta","error","result_hash")})
        return 0
    token,sid = reserve(app,args.published,args.action=="resume")
    print("Piloto CAL-032 registrado. Pares previstos",len(c.jobs("pilot")),flush=True)
    code = base.coordinate(app,sid,token)
    row = app.request("verify",dict(id=sid))
    print(row["state"],row["progress"],row["usage"],row["error"],row.get("result_hash"))
    return code


if __name__=="__main__":
    raise SystemExit(main())
