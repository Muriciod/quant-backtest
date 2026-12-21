"""Prueba opcional de la auditoría contra copias efímeras y comprobadas de la primaria."""
import argparse
from hashlib import file_digest
from pathlib import Path
from shutil import copyfile, disk_usage
from tempfile import TemporaryDirectory
from time import monotonic

from quant_terminal.discovery.diagnosis import share
from quant_terminal.discovery.journal import location, _check_files
from quant_terminal.discovery.alpha.runtime import default_profile
from .agent import isolated
from .alpha_window import check
from .multi_window import prepare
from .night import click
from .window import launch


def fingerprint(path):
    _check_files(path)
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def verify(args):
    proof = share.archive()
    original = location(default_profile()/"multi")
    checks,errors = {},[]
    with TemporaryDirectory(prefix="qa-cal032-") as name:
        profile = location(Path(name)/"perfil")
        isolated(profile)
        copy = profile/"QuantTerminal"/"discovery"/"multi"
        copy.mkdir(exist_ok=False,parents=True)
        assert disk_usage(copy).free>9*1024**3
        archive, = original.glob("*.report."+proof["archive_sha256"][:24]+".zip")
        sid = archive.name.split(".")[0]
        files = {original/(sid+".sqlite3"):proof["database_sha256"],archive:proof["archive_sha256"]}
        for path,expected in files.items():
            assert path.stat().st_size<500*1024**2 and fingerprint(path)==expected
            copyfile(path,copy/path.name)
            assert fingerprint(copy/path.name)==expected
        with launch(profile,exe=args.exe,missing=True) as p:
            prepare(p,args,checks,errors)
            start = monotonic()
            click(p,"multiHistory")
            p.wait_for_selector("#multiHistory [data-do=calAudit]",timeout=150000)
            print("Historial",round(monotonic()-start,2),"s",flush=True)
            click(p,"calAudit",sid)
            p.wait_for_selector("#calAuditProgress progress")
            p.wait_for_selector("#calAudit",timeout=240000)
            text = p.inner_text("#calAudit")
            for label in ("Diario y ZIP verificados","203","1.318,10","-4,394","i0-40369","i1-17133","i2-11461"):
                assert label in text,label
            check(p,None,"diario",True)
            assert not errors,errors
            print("Auditoría desde Historial",round(monotonic()-start,2),"s",flush=True)
        for path,expected in files.items():
            assert fingerprint(copy/path.name)==fingerprint(path)==expected
    print("SHA-256 de diario e informe intactos. Sin evaluación de precios.")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe",type=Path,required=True)
    parser.add_argument("--light",action="store_true")
    parser.add_argument("--advanced",action="store_true")
    verify(parser.parse_args())
