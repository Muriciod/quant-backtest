"""Conciliación del ZIP contra el diario ficticio de QA sin usar el simulador."""
from collections import Counter
from csv import DictReader
from datetime import datetime
from decimal import Decimal as D, localcontext
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from quant_terminal.discovery.journal import Journal, location


def verify_export(archive):
    """Se puede ejecutar solo con el ZIP, incluso sin el perfil que lo produjo."""
    names = archive.namelist()
    entries = archive.read("SHA256SUMS").decode("ascii").splitlines()
    assert len(names)==len(set(names))==len(entries)+1
    pending = set(names)-{"SHA256SUMS"}
    for entry in entries:
        expected,name = entry.split("  ",1)
        pending.remove(name)
        assert sha256(archive.read(name)).hexdigest()==expected,name
    assert not pending
    audit = json.loads(archive.read("audit.json"))
    chain = json.loads(archive.read("report.json"))["id"]
    for i,event in enumerate(audit["events"],1):
        assert event["seq"]==i and not {"token","pid","pids","birth"} & event.keys()
        encoded = json.dumps([chain,event],sort_keys=True,separators=(",",":"),ensure_ascii=False)
        chain = sha256(encoded.encode("utf-8")).hexdigest()
    assert chain==audit["export_chain"]


def rows(archive,name):
    with archive.open(name) as stream, TextIOWrapper(stream,encoding="utf-8-sig",newline="") as text:
        yield from DictReader(text)


def same(x,y):
    assert abs(D(x)-D(y))<=D("1e-16"),(x,y)


def account(data,stress=False):
    fee,half,slip = (8,2,4) if stress else (5,1,1)
    totals = Counter()
    for trade in data["trades"]:
        q = D(trade["qty"])
        side = 1 if q>0 else -1
        a,b = D(trade["entry_ref"]),D(trade["exit_ref"])
        entry = a*(10000+side*(half+slip))/10000
        exit_price = b*(10000-side*(half+slip))/10000
        assert q and trade["signal"]<trade["entry"]<trade["exit"]
        assert abs(q)<=D(trade["authorized"])
        same(trade["entry_fill"],entry)
        same(trade["exit_fill"],exit_price)
        nominal = abs(q)*(a+b)
        funding = D(0)
        for p in trade["payments"]:
            assert trade["entry"]<datetime.fromisoformat(p["at"]).timestamp()<=trade["exit"]
            value = -q*D(p["mark"])*D(p["rate"])
            same(p["cash"],value)
            funding += value
        parts = dict(gross=q*(b-a),fees=abs(q)*(entry+exit_price)*fee/10000,
                     spread=nominal*half/10000,slippage=nominal*slip/10000,funding=funding)
        parts["net"] = parts["gross"]+funding-parts["fees"]-parts["spread"]-parts["slippage"]
        for k,v in parts.items():
            same(trade[k],v)
        totals.update(parts)
    m = data["metrics"]
    assert m["count"]==len(data["trades"])
    for k in ("gross","fees","spread","slippage","funding","net"):
        same(m[k+"_usdt"],totals[k])
    same(m["capital_end_usdt"],10000+totals["net"])
    return m["count"]


def audit(log,source):
    assert log.meta["config"]["source"]=="fictitious" and log.events[-1]["kind"]=="completed"
    with ZipFile(source) as archive,localcontext() as ctx:
        ctx.prec = 48
        report = json.loads(archive.read("report.json"))
        journal = json.loads(archive.read("audit.json"))
        assert report["config"]==log.meta["config"] and report["id"]==log.id
        assert journal["chain"]==log.head==report["chain"] and "token" not in journal["events"][0]
        assert report["result_hash"]==log.events[-1]["fingerprint"]
        for key,h in journal["hashes"].items():
            event = log.slots[key]
            if event["kind"]=="finished":
                assert h==event["sha"]
            else:
                public = {k:v for k,v in event.items() if k not in ("at","seq")}
                assert h==sha256(json.dumps(public,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
        n = report["evaluated"]
        assert len(journal["hashes"])==n+18+report["counts"]["batches"]
        summary = {(r["key"],int(r["period"])):r for r in rows(archive,"summary.csv")}
        counts = Counter()
        refs = {}
        for key,e in log.slots.items():
            if e["kind"]!="finished":
                continue
            raw = archive.read(f"detail/{key}.json")
            detail = json.loads(raw)
            if key.startswith("b"):
                full = log.detail(key)
                full.pop("inputs")
                assert full==detail
                refs[key] = detail["controls"]["reference"]["base"]["metrics"]["net_usdt"]
                assert detail["controls"]["cash"]["base"]["metrics"]["net"]==0
                for name in ("reference","passive"):
                    for cost in ("base","adverse"):
                        counts["control_trades"]+=account(detail["controls"][name][cost],cost=="adverse")
                continue
            assert sha256(raw).hexdigest()==e["sha"]
            outside = key.startswith("e")
            fold = detail["fold"]
            if outside:
                chosen = log.slots[f"s{fold}"]
                assert chosen["seq"]<log.slots[f"b{fold}-3"]["seq"]<e["seq"]
                assert chosen["rule"]==detail["rule"] and len(detail["windows"])==1
                assert report["selected"][fold]==(detail["rule"] or {}).get("number")
            iterator = rows(archive,f"trades/{key}.csv")
            for index,w in enumerate(detail["windows"]):
                r = summary.pop((key,index+1))
                assert r["sha256"]==e["sha"] and r["stage"]==e["stage"]
                assert r["reference_net_usdt"]==refs[f"b{fold}-{3 if outside else index}"]
                assert r["adverse_net_usdt"]==w["stress"]["metrics"]["net_usdt"]
                for k in ("gross","fees","spread","slippage","funding","net","capital_end"):
                    assert r[k+"_usdt"]==w["metrics"][k+"_usdt"]
                counts["external_accounts" if outside else "inner_accounts"]+=1
                counts["external_base" if outside else "inner_base"]+=account(w)
                counts["adverse_trades"]+=account(w["stress"],True)
                for t in w["trades"]:
                    row = next(iterator)
                    assert int(row["period"])==index+1 and row["asset"]==t["asset"]
                    for k in ("qty","entry_ref","entry_fill","exit_ref","exit_fill","risk_usdt",
                              "fees","spread","slippage","gross","net","funding"):
                        assert row[k if k in row else k+"_usdt"]==t[k]
            assert next(iterator,None) is None
        assert not summary
        assert counts["inner_accounts"]==3*n-2*report["pruned"]
        assert counts["inner_base"]==report["operations"] and counts["external_accounts"]==3
        return dict(counts=dict(counts),fingerprints=len(journal["hashes"]),result_hash=report["result_hash"],
                    journal_bytes=log.path.stat().st_size,zip_bytes=source.stat().st_size)


def main(label):
    from .window import LOCAL
    assert __debug__ and re.fullmatch("[a-z0-9-]{2,40}",label)
    folder = location(LOCAL/"qa-0290"/label/"profile"/"QuantTerminal"/"discovery"/"night")
    for source in sorted(folder.glob("*.zip")):
        log = Journal.load(folder,source.name.split(".")[0])
        print(json.dumps(audit(log,source)),flush=True)
    assert any(folder.glob("*.zip"))


if __name__=="__main__":
    main(sys.argv[1])
