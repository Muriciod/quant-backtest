from datetime import UTC,datetime
import json

import pytest

from research import pilot_0280 as pilot
from quant_terminal.discovery.futures import contract


def test_guard_no_fresh_attempt_or_replica_without_a_verified_primary(tmp_path):
    for name in ("replica", "second", "resume", "new"):
        with pytest.raises(ValueError):
            pilot.reserve(tmp_path,name,"a"*40,datetime(2026,12,17,tzinfo=UTC))
    stamp = datetime(2026,12,17,16,tzinfo=UTC)
    pilot.reserve(tmp_path,"primary","a"*40,stamp)
    with pytest.raises(ValueError):
        pilot.reserve(tmp_path,"primary","a"*40,stamp)
    with pytest.raises(ValueError):
        pilot.reserve(tmp_path,"replica","a"*40,stamp)
    info = dict(id="c"*32,verified=True,preflight="a"*40,usage={"cpu":55},bytes=1200)
    (tmp_path/"primary.json").write_text(json.dumps(info))
    with pytest.raises(ValueError):
        pilot.reserve(tmp_path,"replica","b"*40,stamp)
    assert pilot.reserve(tmp_path,"replica","a"*40,stamp) == info["id"]
    with pytest.raises(ValueError):
        pilot.reserve(tmp_path,"replica","a"*40,stamp)


def test_utc_and_publication_required_to_start(tmp_path):
    end = datetime.fromisoformat(contract.BUDGET["primary_deadline"])
    with pytest.raises(ValueError):
        pilot.reserve(tmp_path,"primary","b"*40,end)
    with pytest.raises(ValueError):
        pilot.reserve(tmp_path,"primary","unknown",datetime(2026,12,17,tzinfo=UTC))
    assert list(tmp_path.iterdir()) == []


def test_replay_hash_checks_all_keys_and_versions():
    one = dict(result_hash="a", trials={**{f"i{i}-{n}":"a" for i in range(3) for n in range(1,17)},
                                         **{f"e{i}":"b" for i in range(3)}},
               hashes={"BTC":"A"},clock_sha="ab",versions={"sklearn":"1.8.0"},signature="abc",manifest="cd")
    assert pilot.compare(one,one)
    for patch in (dict(signature="x"),dict(hashes={}),dict(versions={}),dict(clock_sha=""),dict(trials={}),
                  dict(trials=one["trials"]|{"e2":"z"}),dict(result_hash=""),dict(manifest="")):
        assert not pilot.compare(one,one|patch)
    assert not pilot.compare(one|{"trials":{}},one|{"trials":{}})
