"""Meses inventados. El transporte real nunca se invoca en estas pruebas."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest

from research import optional_0290 as source


def content(piece,change=None):
    step = piece.minutes*60000
    m = piece.month
    lines = [[m.ms+i*step,10,11,9,10,10000,m.ms+(i+1)*step-1,100000,30,1,10,0]
             for i in range(m.hours*60//piece.minutes)]
    if change:
        change(lines)
    raw = BytesIO()
    with ZipFile(raw,"w") as archive:
        archive.writestr(piece.name[:-3]+"csv","\n".join(",".join(map(str,r)) for r in lines)+"\n")
    data = raw.getvalue()
    return data,f"{sha256(data).hexdigest()}  {piece.name}\n".encode()


def example():
    return source.plan("ETH","klines","15m","2021-01","2021-01")[0]


@pytest.mark.parametrize("values",[("NEAR","klines","5m","2021-01","2022-12"),
                                   ("BTC","markPriceKlines","15m","2021-01","2022-12")])
def test_public_monthly_routes_and_only_allowed_dates(values):
    plan = source.plan(*values)
    assert len(plan)==24 and len(set(plan))==24
    assert plan[0].url==("https://data.binance.vision/data/futures/um/monthly/"
                         f"{values[1]}/{values[0]}USDT/{values[2]}/{values[0]}USDT-{values[2]}-2021-01.zip")
    assert plan[-1].url.endswith("2022-12.zip")
    assert source.parse(plan[1],*content(plan[1]))==28*24*60//plan[1].minutes
    for i,invalid in enumerate(("BTCUSDT/../","metrics","1m","2020-12","2025-01")):
        invalid_args = list(values)
        invalid_args[i] = invalid
        with pytest.raises(ValueError):
            source.plan(*invalid_args)


def test_modified_zip_gap_and_mixed_utc_month_rejected():
    part = example()
    data,sha = content(part)
    for pair in ((data+b"x",sha),(data,b"xx"),content(part,lambda x:x.pop()),
                 content(part,lambda x:x[2].__setitem__(0,1735689600000)),
                 content(part,lambda x:x[3].__setitem__(9,"20000"))):
        with pytest.raises(ValueError):
            source.parse(part,*pair)


def test_failures_are_charged_and_good_originals_are_not_replaced(tmp_path,monkeypatch):
    piece = example()
    data,sha = content(piece)
    calls = []
    def fake(url,limit):
        calls.append(url)
        if len(calls)==1:
            raise OSError("Corte simulado")
        return sha if url.endswith("CHECKSUM") else data
    monkeypatch.setattr(source,"fetch",fake)
    with pytest.raises(OSError):
        source.acquire_months(tmp_path,[piece])
    usage = source.acquire_months(tmp_path,[piece])
    assert len(calls)==3 and usage["network"]==4096+len(data)+len(sha)
    assert usage["rows"]==31*24*4
    assert source.acquire_months(tmp_path,[piece])["network"]==usage["network"] and len(calls)==3
    original = next(tmp_path.glob("*.zip"))
    original.write_bytes(data+b"abc")
    with pytest.raises(ValueError):
        source.acquire_months(tmp_path,[piece])
    assert len(calls)==3


def test_network_and_disk_limits_are_checked_before_request(tmp_path,monkeypatch):
    monkeypatch.setattr(source,"fetch",lambda *a:pytest.fail("Prohibida la red"))
    monkeypatch.setattr(source,"NETWORK",4095)
    with pytest.raises(ValueError,match="saldo"):
        source.acquire_months(tmp_path,[example()])
    monkeypatch.setattr(source,"NETWORK",1<<30)
    monkeypatch.setattr(source,"CACHE",4095)
    with pytest.raises(ValueError,match="saldo"):
        source.acquire_months(tmp_path,[example()])
