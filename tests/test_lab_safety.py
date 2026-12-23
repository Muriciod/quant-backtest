import ctypes
from decimal import Decimal as D
from itertools import islice
import os
from pathlib import Path
from threading import Thread, current_thread

import numpy as np
import pandas as pd
import pytest

from quant_terminal.discovery.lab import analytics, codex, plan, runtime, study, templates
from quant_terminal.discovery.lab.account import Account
from quant_terminal.discovery.lab.data import DAY


def simulate(side, *, bars=None, payments=(), leverage=1, variable=False, atr=2, quote=1e9, **params):
    rule = templates.make("flow_activity", "swing", 1440) | dict(hold=2, atr_mult=1, risk_bp=25) | params
    account = Account(rule, dict(leverage=leverage, variable=variable, margin="isolated"), "base")
    idx = pd.date_range("2019-01-01", periods=7, freq="D", tz="UTC")
    frame = pd.DataFrame(100., index=idx, columns=["open", "high", "low", "mark_open", "mark_high", "mark_low"])
    frame["quote"], frame["count"] = quote, 10
    for i, changes in (bars or {}).items():
        frame.loc[idx[i], list(changes)] = list(changes.values())
    signals = pd.DataFrame(dict(long=False, short=False, exit_long=False, exit_short=False, atr=atr,
                                trend="flat", volatility="normal"), index=idx)
    signals.loc[idx[0], side] = True
    start = int(idx[0].timestamp()*1000)
    fees = np.array([[start+2*DAY+h*3600000, rate, proxy] for h, rate, proxy in payments]).reshape(-1, 3)
    account.segment({"BTC": frame}, {"BTC": signals}, {"BTC": fees}, 0, len(idx))
    stats = analytics.stats(account, [(start, start+7*DAY)], start, start+3*DAY, start+7*DAY)
    trade, = account.trades
    return trade, stats


@pytest.mark.parametrize("side,sign,quote,mark,weak,minimum", [
    ("long", 1, 100020, 91.5, "low", "-.04605"),
    ("short", -1, 100000, 108.2, "high", "-.02894"),
])
def test_insolvency_at_funding_is_independent_of_later_payments_and_extremes(side, sign, quote, mark, weak, minimum):
    def run(rate, later):
        return simulate(side, leverage=10, atr=10, quote=quote, hold=1, bars={2: {weak: later, "mark_"+weak: later}},
                        payments=[(0, .9, 100), (8, sign*.001, mark), (16, rate, later), (24, .5, 100)])
    trade, stats = run(-sign*.001, mark)
    assert trade["reason"] == "liquidación" and stats["payments"] == 1
    assert trade["exit"] == trade["entry"] + 8*3600000
    assert D(trade["qty"]) == sign and D(trade["buffer"]) == D(minimum)
    assert D(trade["exits"][0]["ref"]) == D(str(mark)) and trade["exits"][0]["funding_proxy"]
    assert (trade, stats) == run(sign*.01, mark-10*sign)


def test_worst_mark_cannot_assume_a_later_funding_credit():
    trade, _ = simulate("long", leverage=10, atr=10, quote=100020, hold=1,
                        bars={2: dict(mark_low=91.5, low=91.5)}, payments=[(8, .001, 100), (16, -.001, 100)])
    assert D(trade["buffer"]) == D("-.05455") and trade["reason"] == "liquidación"


@pytest.mark.parametrize("side,sign,quote,mark,opening", [("long", 1, 100020, 91.5, 91), ("short", -1, 100000, 108.2, 109)])
def test_payment_at_exit_precedes_expiry_and_uses_the_known_open(side, sign, quote, mark, opening):
    trade, _ = simulate(side, leverage=10, atr=10, quote=quote, hold=1,
                        bars={3: dict(open=opening, mark_open=mark)}, payments=[(0, .5, 100), (24, sign*.001, mark)])
    exit_, = trade["exits"]
    assert len(trade["payments"]) == 1 and trade["payments"][0]["at"] == trade["exit"]
    assert exit_["reason"] == "liquidación" and D(exit_["ref"]) == opening and not exit_["funding_proxy"]


@pytest.mark.parametrize("side,strong,price", [("long", "high", 103), ("short", "low", 97)])
@pytest.mark.parametrize("at,column,role", [(2, "count", "entrada"), (3, "quote", "parcial"), (4, "count", "salida")])
def test_inactive_execution_is_audited_without_changing_fills(side, strong, price, at, column, role):
    bars = {2: {strong: price}}
    clean, _ = simulate(side, partial=True, bars=bars)
    bars.setdefault(at, {})[column] = 0
    trade, stats = simulate(side, partial=True, bars=bars)
    assert trade["indeterminate"] == [role] and stats["indeterminate"] == 1
    assert trade | dict(indeterminate=[]) == clean
    good = dict(count=30, rate=.02, drawdown=.04, gross=400, liquidation=0, without_best=.01,
                halves=[dict(net=.01, count=15)]*2)
    bad = good | {"indeterminate": stats["indeterminate"]}
    assert not analytics.judge(good, bad)["eligible"] and not analytics.judge(bad, good, outer=True)["eligible"]


@pytest.mark.parametrize("side,strong,price", [("long", "mark_high", 130), ("short", "mark_low", 70)])
def test_drawdown_includes_surviving_peaks_only_for_later_observations(side, strong, price):
    trade, stats = simulate(side, reward=20, bars={2: {strong: price}})
    assert trade["reason"] == "vencimiento" and stats["drawdown"] >= .030623
    _, recovered = simulate(side, reward=20, bars={2: {strong: price},
        3: dict.fromkeys(["open", "high", "low", "mark_open", "mark_high", "mark_low"], price)}, hold=1)
    assert recovered["drawdown"] < .001


@pytest.mark.parametrize("side,strong,price,gap,goal", [("long", "high", 105, 95, 104), ("short", "low", 95, 105, 96)])
def test_gap_stop_keeps_original_target_trigger(side, strong, price, gap, goal):
    trade, _ = simulate(side, bars={2: {strong: price}, 3: dict(open=gap)})
    exit_, = trade["exits"]
    assert exit_["reason"] == "stop" and D(exit_["ref"]) == gap and exit_["at"] == trade["entry"]+DAY
    assert exit_["trigger"] == "objetivo" and D(exit_["trigger_level"]) == goal
    assert exit_["trigger_bar"] == trade["entry"]


def test_risk_ceiling_leaves_ten_identical_quantities_and_compact_rows_distinguish_exposure():
    quantities = set()
    for lev in (1, 2, 3, 5, 10):
        for variable in (False, True):
            trade, stats = simulate("long", leverage=lev, variable=variable)
            quantities.add(trade["qty"])
            assert trade["binding_cap"] == "riesgo" and stats["binding_caps"] == {"riesgo": 1}
            assert stats["effective_exposure"] == stats["max_exposure"] == float(trade["exposure"])
    assert quantities == {"10.50420168"}
    trade, stats = simulate("long", quote=100020)
    assert trade["binding_cap"] == "volumen" and stats["binding_caps"] == {"volumen": 1}
    job = plan.basic(plan.DEFAULT, templates.make("flow_activity", "swing", 1440))
    start = trade["entry"] - 2*DAY
    result = analytics.judge(stats, stats) | dict(base=stats, adverse=stats, trades=[trade],
                                                window=[start, start+3*DAY, start+7*DAY],
                                                signals="s", signature="x", seconds=1)
    row = study.compact(1, "inner", job, result)
    assert row["effective_exposure"] == row["max_exposure"] == .010002
    assert row["binding_caps"] == {"volumen": 1} and row["indeterminate"] == row["adverse_indeterminate"] == 0
    assert row["economic_sha"] == study.compact(1, "inner", job, result | dict(seconds=2))["economic_sha"]
    assert row["size_sha"] != study.compact(1, "inner", job, result | dict(trades=[]))["size_sha"]


def test_constant_blocks_with_different_strata_means_are_insufficient():
    assert analytics.uncertainty([np.ones(28), 2*np.ones(28)]) == dict(blocks=8, interval=None, p=None)
    assert analytics.uncertainty([np.ones(28), np.arange(28)])["interval"] is not None


@pytest.mark.parametrize("control_first", [True, False])
@pytest.mark.parametrize("timing", ["same_batch", "pending", "finished", "resumed"])
def test_equivalent_candidate_and_control_keep_both_roles_and_one_charge(tmp_path, timing, control_first):
    private = templates.make("donchian", "day", 60) | dict(name="Privada")
    private["long"]["setup"] = dict(op="gt", left="rsi:14", right=100)
    log = study.create(tmp_path, dict(rules=[private], ram=512, storage=32))
    runner = study.Study(log, lambda: "", lambda _: None)
    agenda = list(islice(plan.agenda(runner.c), 25))
    control = next(job for job in agenda if job["control"] == "sin setup")
    candidate = next(job for job in agenda if job["rule"]["origin"] == "local" and job["rule"]["id"] == "donchian")
    assert plan.key(control) == plan.key(candidate)
    first, second = (control, candidate) if control_first else (candidate, control)
    runner.propose([first, second] if timing == "same_batch" else [first])
    if timing == "pending":
        runner.propose([second])
    row = dict(ordinal=1, phase="inner", eligible=True, score=1, signature="unique", count=30,
               control=first["control"], name=first["rule"]["name"], origin=first["rule"]["origin"],
               assets=private["assets"], direction="both", rate=.1, drawdown=.01, per_day=1)
    runner.event("charge", size=1, ordinal=1, stage="inner")
    runner.event("finished", row=row, key="i1")
    if timing == "resumed":
        runner.event("paused")
        runner = study.Study(study.load(tmp_path, log.id), lambda: "", lambda _: None)
    if timing in ("finished", "resumed"):
        if control_first:
            assert analytics.freeze(runner.rows) == []
        runner.propose([second])
    runner.propose([first, second])
    saved = study.load(tmp_path, log.id, True)
    for state in (runner, study.Study(saved, None, None)):
        assert state.attempts == len(state.jobs) == state.counts["done"] == 1
        assert state.counts["controls"] == state.counts["inner"] == 1
        assert analytics.freeze(state.rows) == [1]
        assert state.rows == study.projected_rows(saved)
    assert saved.slots["i1"]["row"] == row and "candidate" not in row
    result, = runtime.results(saved, dict(filter="controls"))["rows"]
    assert result["candidate"] and result["is_control"] and result["origin"] == first["rule"]["origin"]
    if control_first:
        assert result["name"] == "Privada"


def test_specialist_counts_describe_the_completed_subset(tmp_path):
    runner = study.Study(study.create(tmp_path, dict(ram=512, storage=32)), lambda: "", lambda _: None)
    for i, (assets, direction) in enumerate([(runner.c["assets"], "both"), (runner.c["assets"], "long"),
                                            (["BTC"], "short")], 1):
        job = plan.basic(runner.c, templates.make("donchian", "day", 60) | dict(assets=assets, direction=direction))
        runner.propose([job])
        runner.event("charge", size=1, ordinal=i, stage="inner")
        runner.event("finished", row=dict(ordinal=i, phase="inner", control="", count=0, eligible=False,
                                          assets=assets, direction=direction), key="i"+str(i))
    assert runner.counts["specialists"] == 2 and runner.counts["asset_specialists"] == 1


def test_only_explicit_human_rule_can_qualify_in_specific_mode(tmp_path):
    private = templates.make("donchian", "day", 60)
    private["long"]["setup"] = dict(op="gt", left="rsi:14", right=100)
    log = study.create(tmp_path, dict(rules=[private], specific=True, ram=512, storage=32))
    runner = study.Study(log, lambda: "", lambda _: None)
    runner.propose(list(plan.agenda(runner.c)))
    for n, job in runner.jobs.items():
        runner.event("charge", size=1, ordinal=n, stage="inner")
        runner.event("finished", key="i"+str(n), row=dict(ordinal=n, control=job["control"], eligible=True,
            score=n, signature=str(n), count=30, phase="inner", assets=private["assets"], direction="both"))
    assert analytics.freeze(runner.rows) == [1]
    assert analytics.freeze(study.projected_rows(log)) == [1]


def test_pause_charges_coordinator_cpu_on_the_worker_clock_and_resumes(tmp_path, monkeypatch):
    log = study.create(tmp_path, dict(ram=512, storage=32))
    bridge = current_thread()
    for n in (1, 2):
        cpu = iter([1., 2., 4.])
        monkeypatch.setattr(study, "thread_time", lambda: 80. if current_thread() is bridge else next(cpu))
        runner = study.Study(log, lambda: "paused" if runner.phase == "ready" else "", lambda _: None)
        monkeypatch.setattr(runner, "start_pool", lambda: runner.tick(True))
        thread = Thread(target=runner.run)
        thread.start()
        thread.join()
        log = study.load(tmp_path, log.id, True)
        assert log.events[-1]["kind"] == "paused" and log.events[-1]["usage"]["cpu"] == 3*n
        usage = [e["usage"]["cpu"] for e in log.events if "usage" in e]
        assert usage == sorted(usage)


@pytest.mark.parametrize("phase", ["outer_validation", "reporting", "completed"])
def test_window_exit_waits_for_unrepeatable_result_or_zip(tmp_path, phase):
    class Saving:
        remaining = 15

        def is_alive(self):
            return self.remaining > 0

        def join(self, timeout=None):
            self.remaining -= self.remaining if timeout is None else timeout

    lab = runtime.Lab(tmp_path)
    lab.current = dict(state=phase)
    lab.thread = Saving()
    lab.close()
    assert not lab.active and lab.intent == "paused"


@pytest.mark.skipif(os.name != "nt", reason="Búsqueda de ejecutables en Windows")
def test_windows_cli_uses_only_absolute_local_installations(tmp_path, monkeypatch):
    cwd = tmp_path/"cwd"
    relative = cwd/"relative"
    safe = tmp_path/"safe"
    for folder in (cwd, relative, safe):
        folder.mkdir()
        (folder/"codex.exe").touch()
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", "relative", str(cwd), str(safe)]))
    assert codex.executable() == str(safe/"codex.exe")
    official = tmp_path/"npm/node_modules/@openai/codex/node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe"
    official.parent.mkdir(parents=True)
    official.touch()
    assert codex.executable() == str(official)
    monkeypatch.setattr(ctypes.windll.kernel32, "GetDriveTypeW", lambda root: 4)
    assert codex.executable() is None


@pytest.mark.skipif(os.name != "nt", reason="Búsqueda de ejecutables en Windows")
def test_windows_cli_rejects_redirect_to_working_directory(tmp_path, monkeypatch):
    unsafe = tmp_path/"unsafe"
    unsafe.mkdir()
    (unsafe/"codex.exe").touch()
    (tmp_path/"codex.exe").touch()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APPDATA", "")
    monkeypatch.setenv("PATH", str(unsafe))
    resolve = Path.resolve
    def redirect(path, *args, **kwargs):
        if path == unsafe or path.parent == unsafe:
            return tmp_path/path.relative_to(unsafe)
        return resolve(path, *args, **kwargs)
    monkeypatch.setattr(Path, "resolve", redirect)
    assert codex.executable() is None
