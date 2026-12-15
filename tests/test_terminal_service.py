import json
from pathlib import Path

import pytest

from quant_terminal.service import Terminal, discover

ROOT = Path(__file__).resolve().parents[1]


def terminal(tmp, **kwargs):
    return Terminal(ROOT, tmp / "prefs.json", **kwargs)


def test_project_search_is_bounded_and_not_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert discover(ROOT / "dist/QuantTerminal") == ROOT
    assert discover(tmp_path) == tmp_path


def test_settings_whitelist_atomic_persistence_and_reset(tmp_path):
    app = terminal(tmp_path)
    initial = app.call("boot", {})
    assert initial["ok"]
    assert initial["data"]["prefs"]["theme"] == "dark"
    assert initial["data"]["prefs"]["mode"] == "simple"
    assert not initial["data"]["prefs"]["welcomed"]
    values = dict(welcomed=True, favorites=["BTC", "LINK"], theme="light", motion=False, mode="advanced")
    assert app.call("save", values)["ok"]
    reloaded = terminal(tmp_path)
    prefs = reloaded.call("boot", {})["data"]["prefs"]
    assert all(prefs[k] == v for k, v in values.items())
    for arg in ({"live": True}, {"theme": "abc"}, {"motion": 1}, {"favorites": ["DOGE"]},
                {"favorites": ["BTC", "BTC"]}, {"seconds": 3600}, {"storage": "../C:"},
                {"layers": ["future"]}, {"folders": {"project": "C:/"}}, {"mode": None}):
        assert not app.call("save", arg)["ok"]
    sentinel = tmp_path / "dataset.csv"
    sentinel.write_text("keep")
    assert reloaded.call("reset", {})["data"]["prefs"] == initial["data"]["prefs"]
    assert sentinel.read_text() == "keep"
    assert not list(tmp_path.glob("*.tmp"))


def test_broken_preference_file_recovers_and_does_not_accept_paths_from_js(tmp_path):
    p = tmp_path / "prefs.json"
    p.write_text("{broken")
    data = terminal(tmp_path).call("boot", {})["data"]
    assert data["warning"] and not data["prefs"]["welcomed"]
    app = terminal(tmp_path, choose=lambda key: ROOT)
    assert app.call("choose", {"key": "project"})["ok"]
    assert not app.call("choose", {"key": "project", "path": "C:\\"})["ok"]
    assert not app.call("choose", {"key": "other"})["ok"]
    assert not app.call("choose", {"key": "storage"})["ok"]
    assert terminal(tmp_path).call("boot", {})["data"]["folders"]["project"] == str(ROOT)


@pytest.mark.parametrize("action,args", [
    ("exec", {"cmd": "powershell"}), ("open", {"path": "C:\\"}), ("capture", {"seconds": 30}),
    ("market", {"asset": "BTC", "date": "2025-01-01", "interval": "1h"}),
    ("market", {"asset": "BTC", "date": "2024-01-01", "interval": "1h", "local": "."}),
    ("market", {"asset": "BTC", "interval": "1h", "date": "2024-01-01", "timestamp_ms": 1735689600000}),
    ("market", {"asset": "BTC", "interval": "1h", "date": "2024-01-01", "causal": 0}),
    ("market", {"asset": "BTC", "interval": "1h", "date": "2024-01-01", "limit": 100000}),
    ("footprint", {"asset": "ETH", "date": "2025-01-01", "minute": 1, "width": 5}),
    ("verify", {"id": "../examples"}), ("simulate", {"dataset": "real"}),
    ("document", {"id": "../../.env"}), ("preview", {"seconds": 600}), ("save", "bad"),
])
def test_bridge_rejects_unknown_commands_dates_and_untrusted_arguments(tmp_path, action, args):
    result = terminal(tmp_path).call(action, args)
    assert not result["ok"] and result["error"]
    assert "Traceback" not in result["error"]


def test_only_demo_backtest_persists_last_three_summaries(tmp_path):
    app = terminal(tmp_path)
    for n in range(5):
        payload = dict(dataset="ETH", strategy="ema_crossover", capital="10000", position=5000 + n,
                       entry=10, exit=12, slippage=5, params={})
        result = app.call("simulate", payload)
        assert result["ok"]
    last = terminal(tmp_path).call("boot", {})["data"]["recent"]
    assert len(last) == 3 and last[0]["net"] == result["data"]["metrics"]["net_pnl"]
    assert "params" not in last[0] and "curve" not in last[0]
    assert not app.call("simulate", payload | {"root": "C:"})["ok"]
    assert app.call("market", dict(asset="BTC", interval="1d", date="2024-01-01",
                                    demo=True, causal=True))["data"]["bars"][0]["o"] == 40000
    assert json.dumps(app.call("status", {}), allow_nan=False)
    app.close()
    assert not app.call("preview", {"seconds": 30})["ok"]
