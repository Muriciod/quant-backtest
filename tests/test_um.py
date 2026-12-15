from datetime import datetime, UTC
from decimal import Decimal
import pytest
from research import um

T = datetime(2024, 1, 1, tzinfo=UTC)
ROW = dict(symbol="BTCUSDT", fundingTime=1704067200001, fundingRate="-0.00010000", markPrice="")


def test_missing_mark_is_not_inferred():
    stamp, rate, mark = um.payment(ROW, "BTCUSDT", T)
    assert stamp.microsecond == 1000 and rate == Decimal("-.0001") and mark is None


@pytest.mark.parametrize("change", [dict(symbol="ETHUSDT"), dict(fundingTime=1704096000000),
                                    dict(markPrice="0"), dict(fundingRate="NaN")])
def test_bad_payment(change):
    with pytest.raises(ValueError):
        um.payment(ROW | change, "BTCUSDT", T)


def test_no_reserved_urls():
    urls = list(um.urls())
    assert len(urls) == len(set(urls))
    assert all("2025" not in url and "/spot/" not in url for url in urls)
    assert all("endTime=1735689599999" in url or int(url.split("endTime=")[1].split("&")[0]) < 1735689600000
               for url in urls if "fapi." in url)


def test_gap_in_bars():
    with pytest.raises(ValueError):
        um.bar(["1704070800000", "2", "3", "1", "2", "4", "1704074399999"] + ["0"]*5, T)



def test_sources_do_not_overwrite_other_series():
    paths = list(map(um.path_for, um.urls()))
    assert len(paths) == len(set(paths))

def test_archive_rate_disagreement():
    with pytest.raises(ValueError):
        um.funding("BTCUSDT", [ROW], [["1704067200001", "8", "0.0001"]], T, T+8*um.H)


def test_missing_month_hour_cannot_pass():
    with pytest.raises(ValueError):
        um.hourly([], T, T+um.H)


def test_reserve_applies_to_supplemental_requests():
    for url in (*um.urls(), *um.supplements()):
        if "endTime=" in url:
            assert int(url.split("endTime=")[1].split("&")[0]) < 1735689600000

def test_repair_requires_zero_volume_and_identical_hour():
    flat = ["1704067200000", "2", "2", "2", "2", "0", "1704070799999"] + ["0"]*5
    real = ["1704067200000", "2", "3", "1", "2", "4", "1704070799999", "8", "2", "1", "2", "0"]
    assert um.correct([flat], [real])[0] == real
    with pytest.raises(ValueError):
        um.correct([real], [flat])
    with pytest.raises(ValueError):
        um.correct([flat], [["1704070800000", *real[1:]]])

def test_flat_contract_cannot_be_silently_passed_as_traded():
    inconsistent = ["1704067200000", "2", "3", "1", "2", "4", "1704070799999", "8", "0", "1", "2", "0"]
    with pytest.raises(ValueError):
        um.bar(inconsistent, T, contract=True)


def test_corrupt_archive_is_rejected_offline(tmp_path, monkeypatch):
    monkeypatch.setattr(um, "ROOT", tmp_path)
    url = next(u for u in um.urls() if u.endswith(".zip"))
    path = um.path_for(url)
    path.parent.mkdir()
    path.write_bytes(b"modified")
    path.with_suffix(".zip.CHECKSUM").write_text("0"*64+"  "+path.name)
    with pytest.raises(ValueError):
        um.original(url)
