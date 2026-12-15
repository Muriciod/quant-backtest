from hashlib import sha256
from zipfile import ZipFile
import pytest
from research import micro_data_0140 as data


def test_fixed_pilot_never_requests_holdout():
    items=list(data.plan())
    assert len(items)==60
    assert sum(k=="trades" for _,_,k in items)==10
    assert {d for s,d,k in items}=={"2024-02-03","2024-02-06"}
    assert all("2025" not in data.url(*item) for item in items)
    with pytest.raises(ValueError):
        data.url("BTCUSDT","2025-01-01","trades")


def test_csv_is_streamed_from_zip_not_materialized(tmp_path,monkeypatch):
    path=tmp_path/"tiny.zip"
    with ZipFile(path,"w") as z:
        z.writestr("tiny.csv","a,b\n1,2\n")
    read=data.pd.read_csv
    def streaming(stream,**kwargs):
        assert hasattr(stream,"read") and kwargs["chunksize"]<=100000
        return read(stream,**kwargs)
    monkeypatch.setattr(data.pd,"read_csv",streaming)
    assert next(data.blocks(path,"a,b")).iloc[0].a==1


def test_integrity_and_schema(tmp_path):
    z=tmp_path/"file.zip"
    with ZipFile(z,"w") as f:
        f.writestr("file.csv","a,b\n1,2\n")
    checksum=z.with_suffix(".zip.CHECKSUM")
    checksum.write_text("wrong  file.zip")
    with pytest.raises(ValueError):
        data.inspect(z)
    checksum.write_text(sha256(z.read_bytes()).hexdigest()+"  file.zip")
    assert data.inspect(z)["header"]=="a,b"
    with pytest.raises(ValueError):
        data.blocks(z,"a,b,c").__next__()
