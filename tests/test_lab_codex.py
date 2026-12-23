import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from quant_terminal.discovery.lab import codex, templates


def fake(monkeypatch, answer=None, timeout=False, events=None, **overrides):
    calls = []
    info = dict(installed=True, binary="codex.exe", compatible=True, ready=True, isolated=True,
                zero_extra_cost=True, auth="ChatGPT", reason="Se continúa localmente.") | overrides
    monkeypatch.setattr(codex, "probe", lambda: info)
    def invoke(args, folder, limit=10, prompt=None, isolated=False):
        calls.append(args)
        assert isolated and Path(folder, "contract.json").is_file()
        assert args[-1] == "-" and "--no-tools" in args and "read-only" in args and "--ephemeral" in args
        if timeout:
            raise subprocess.TimeoutExpired("codex", limit)
        if answer == "quota":
            return SimpleNamespace(returncode=1, stderr="usage_limit", stdout="")
        value = dict(review="revisión", missing=[], strategies=[json.dumps(templates.library()[0])])
        Path(folder, "result.json").write_text(answer or json.dumps(value), encoding="utf8")
        return SimpleNamespace(returncode=0, stdout=events if events is not None else
                               '{"type":"turn.completed","usage":{"input_tokens":42}}')
    monkeypatch.setattr(codex, "invoke", invoke)
    return calls


def test_cli_fail_closed(monkeypatch):
    monkeypatch.setattr(codex, "executable", lambda: None)
    info = codex.probe()
    assert not info["installed"] and not info["isolated"] and not info["zero_extra_cost"]
    assert info["cost_reason"] and info["isolation_reason"]


@pytest.mark.parametrize("missing", [dict(auth=""), dict(auth="API Key"), dict(compatible=False),
    dict(ready=False), dict(isolated=False), dict(zero_extra_cost=False), dict(zero_extra_cost="sí")])
def test_consent_and_cached_ready_cannot_replace_each_guarantee(monkeypatch, missing):
    calls = fake(monkeypatch, **missing)
    with pytest.raises(ValueError):
        codex.request("{}", "test", True)
    assert not calls


@pytest.mark.parametrize("preview, tools", [
    ("[]", []), ("", []), ("[]spawn_agent", []),
    (json.dumps([{"type": "additional_tools", "tools": [
        {"name": "functions", "tools": [{"name": "apply_patch"}]},
        {"name": "collaboration", "tools": [{"name": "spawn_agent"}]}]}]), ["apply_patch", "spawn_agent"])])
def test_local_probe_never_inspects_credentials_or_accepts_help_as_proof(monkeypatch, preview, tools):
    monkeypatch.setattr(codex, "executable", lambda: "codex.exe")
    def inspect(args, folder, **kwargs):
        assert kwargs.get("isolated") is True
        if args[1] == "exec":
            assert args[2:] == ["--help"]
        payload = {"--version": "codex-cli 0.173.0", "--help": "exec",
                   "exec": "read-only "+" ".join(codex.CLI_OPTIONS)+"\n  --no-tools  Test",
                   "debug": preview}
        return SimpleNamespace(stdout=payload[args[1]], stderr="", returncode=0)
    monkeypatch.setattr(codex, "invoke", inspect)
    info = codex.probe()
    assert info["compatible"] and info["auth"] == "sin verificar" and info["tools"] == tools
    assert not info["isolated"] and not info["zero_extra_cost"] and not info["ready"]
    with pytest.raises(ValueError):
        codex.request("{}", "test", True)


def test_isolated_preview_never_inherits_personal_profile_or_api_keys(monkeypatch, tmp_path):
    for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        monkeypatch.setenv(key, "private")
    def inspect(args, **kwargs):
        env = kwargs["env"]
        assert "private" not in env.values()
        assert env["CODEX_HOME"] == env["USERPROFILE"] == env["HOME"] == str(tmp_path)
    monkeypatch.setattr(subprocess, "run", inspect)
    codex.invoke(["codex.exe", "--help"], str(tmp_path), isolated=True)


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


@pytest.mark.parametrize("events", [
    "", '{"type":"turn.started"}', '{"type":"turn.failed"}',
    '{"type":"item.updated","item":{"type":"command_execution"}}\n{"type":"turn.completed"}',
    '{"type":"turn.failed","type":"turn.completed"}',
    '{"type":"turn.completed"}\n{"type":"turn.completed"}',
    '{"type":"turn.completed","usage":{"input_tokens":-1}}',
    '{"type":"turn.completed","usage":{"output_tokens":true}}'])
def test_reject_unsafe_or_incomplete_events_even_with_valid_reply(monkeypatch, events):
    calls = fake(monkeypatch, events=events)
    with pytest.raises(ValueError):
        codex.request("{}", "test", True)
    assert len(calls) == 1


def test_simulated_batch_only_returns_observed_token_counts(monkeypatch):
    events = '\n'.join(['{"type":"thread.started"}', '{"type":"turn.started"}',
        '{"type":"item.completed","item":{"type":"agent_message"}}',
        '{"type":"turn.completed","usage":{"output_tokens":7,"reasoning_output_tokens":4,"extra":"private"}}'])
    fake(monkeypatch, events=events)
    _, usage = codex.request(codex.compress([], {"calls": 1}, 8192), "test", True)
    assert usage == {"output_tokens": 7, "reasoning_output_tokens": 4}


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


def test_manual_and_batch_use_same_contract_with_authorized_domain(monkeypatch):
    monkeypatch.setattr(codex, "invoke", lambda *a, **k: pytest.fail("No corresponde invocar la CLI."))
    allowed = dict(styles=["swing"], steps=[240], assets=["ETH"], directions=["short"])
    budget = dict(calls=3, trials=80, allowed=allowed)
    row = dict(phase="inner", family="recovery", step=240, direction="short", model="simple",
               rate=-.01, stress=-.02, drawdown=.04, count=5, score=-1, interval=[-.04, .01],
               indicators=["flow", "rsi", "private"], control="sin actividad del shock", reasons=["costos adversos"],
               why="private", trades=["private"], months={"private": 1}, history="private")
    rows = [row | dict(ordinal=i) for i in range(1, 10)]
    text = codex.compress(rows, budget, 4096)
    assert text == codex.compress(rows[::-1], budget, 4096)
    packet = json.loads(text)
    assert "ASD-07" in packet["task"] and "ASD-06" not in text
    assert "private" not in text and len(text.encode()) <= 4096
    assert packet["budget"] == budget and packet["summary"]["trials"] == 9
    assert packet["samples"][0][1] == "recovery" and ["flow", "rsi"] in packet["samples"][0]
    assert packet["samples"][0][-1] == "sin actividad del shock"
    assert len({s[0] for s in packet["samples"]}) == len(packet["samples"])
    manual = json.loads(codex.compress([], {"calls": 1}, 8192, "Falta una regla de salida."))
    assert manual["schema"] == packet["schema"] and manual["ideas"] == "Falta una regla de salida."
    reply = dict(review="Posible mecanismo", missing=[], strategies=[json.dumps(packet["example"])])
    strategy = codex.response(json.dumps(reply))["strategies"][0]
    assert strategy["id"] in {"persistence", "residual", "recovery"}
    assert (strategy["assets"], strategy["step"], strategy["style"], strategy["direction"]) == (
        ["ETH"], 240, "swing", "short")


def test_untrusted_labels_do_not_escape_in_aggregates_or_samples():
    row = dict(ordinal=1, phase="inner", family="private", step=60, direction="long", model="rule",
               rate=0., stress=0., drawdown=0., count=0, interval=None, score=0., control="private",
               reasons=["private", "muestra insuficiente"])
    text = codex.compress([row], 3, 8192)
    assert "private" not in text and "muestra insuficiente" in text
    for unsafe in (dict(interval=["private", 0]), dict(rate="private"), dict(model="private"),
                   dict(direction="private"), dict(ordinal="private"), dict(step="private")):
        with pytest.raises(ValueError):
            codex.compress([row | unsafe], 3, 8192)


@pytest.mark.parametrize("budget", [{"calls": 1, "history": "private"},
    {"calls": 1, "allowed": {"assets": ["private"]}}, {"calls": "private"}, {"calls": 26}])
def test_reject_private_or_invalid_budget(budget):
    with pytest.raises(ValueError):
        codex.compress([], budget, 8192)


@pytest.mark.parametrize("text", ["2026", "2024", "https://example.org", "/home/user/fichas",
                                  "registro.sqlite", "persona@ejemplo.org", "SK-test", r"\\host\datos"])
def test_manual_idea_rejects_external_dates_and_private_references(text):
    with pytest.raises(ValueError):
        codex.compress([], 1, 8192, text)
