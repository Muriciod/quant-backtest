import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from quant_terminal.discovery.lab import codex, templates


def fake(monkeypatch, auth="Logged in using ChatGPT", answer=None, extra="", timeout=False):
    calls = []
    monkeypatch.setattr(codex, "executable", lambda: "codex.exe")
    def invoke(args, folder, limit=10, prompt=None, isolated=False):
        if prompt is None:
            payload = {"--version": "codex-cli 0.173.0", "--help": "exec", "exec": "read-only "+
                       " ".join(codex.CLI_OPTIONS)+"\n  --no-tools  Test", "debug": "[]"+extra, "login": auth}
            return SimpleNamespace(stdout=payload[args[1]], stderr="", returncode=0)
        calls.append(args)
        assert args[-1] == "-" and "--no-tools" in args and "read-only" in args and "--ephemeral" in args
        if timeout:
            raise subprocess.TimeoutExpired("codex", limit)
        if answer == "quota":
            return SimpleNamespace(returncode=1, stderr="usage_limit", stdout="")
        value = dict(review="revisión", missing=[], strategies=[json.dumps(templates.library()[0])])
        Path(folder, "result.json").write_text(answer or json.dumps(value), encoding="utf8")
        return SimpleNamespace(returncode=0, stdout='{"type":"turn.completed","usage":{"input_tokens":42}}')
    monkeypatch.setattr(codex, "invoke", invoke)
    return calls


def test_cli_fail_closed(monkeypatch):
    monkeypatch.setattr(codex, "executable", lambda: None)
    assert not codex.probe()["installed"]
    for auth in ("", "Logged in using API Key"):
        calls = fake(monkeypatch, auth)
        with pytest.raises(ValueError):
            codex.request("{}", "test", True)
        assert not calls
    calls = fake(monkeypatch, extra="spawn_agent")
    assert not codex.probe()["ready"] and not calls


def test_mock_subscription_explicit_only(monkeypatch):
    calls = fake(monkeypatch)
    with pytest.raises(ValueError):
        codex.request("{}", "test", False)
    value, usage = codex.request("{}", "test", True)
    assert len(calls) == 1 and value["strategies"][0]["origin"] == "codex"
    assert usage == dict(input_tokens=42)


@pytest.mark.parametrize("answer", ["quota", "{}", "bad", '{"a":1,"a":2}', "a"*65537,
    '{"review":"","missing":[],"strategies":["__import__(1)"]}'])
def test_invalid_and_quota_no_retry(monkeypatch, answer):
    calls = fake(monkeypatch, answer=answer)
    with pytest.raises(ValueError):
        codex.request("{}", "test", True)
    assert len(calls) == 1


def test_timeout(monkeypatch):
    calls = fake(monkeypatch, timeout=True)
    with pytest.raises(subprocess.TimeoutExpired):
        codex.request("{}", "test", True)
    assert len(calls) == 1


def test_safe_summary():
    row = dict(phase="inner", family="flow", step=60, model="rule", rate=-.01, stress=-.02, drawdown=.05,
               direction="short", count=15, interval=None, control="", reasons=["costos"], score=-1,
               note="private")
    sample = [row | dict(ordinal=i) for i in range(100)]
    text = codex.compress(sample, 5, 8192)
    assert "private" not in text and len(text) < len(json.dumps(sample))/3
    assert json.loads(text)["summary"]["reasons"] == {"costos":100}
    for args in [([dict(phase="outer")], 3, 8192), ([], 1, 90), ([], 1, 8192, "2025")]:
        with pytest.raises(ValueError):
            codex.compress(*args)


def test_summary_counts_both_control_roles_regardless_of_arrival():
    row = dict(phase="inner", family="flow", step=60, model="rule", rate=-.01, stress=-.02,
               drawdown=.05, direction="short", count=15, interval=None, reasons=["costos"], score=-1,
               candidate=True, is_control=True, name="Nota privada")
    rows = [row | dict(ordinal=i, control=label) for i, label in enumerate(("", "sin setup"), 1)]
    packet = json.loads(codex.compress(rows, 5, 8192))
    assert packet["summary"]["controls"] == 2
    assert all("regla y control" in sample[-1] for sample in packet["samples"])
    assert "sin setup" in packet["samples"][1][-1] and "Nota privada" not in str(packet)
