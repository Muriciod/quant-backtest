"""Trabajo por configuración. Cada instancia vive en un único proceso y una única fase."""
from functools import lru_cache
from time import perf_counter

import numpy as np
import pandas as pd

from ..config import digest
from . import analytics, data, rules
from .account import Account
from .indicators import Panel

MODELS = ("rule", "logit", "ridge", "tree", "boost", "hist")
REGIMES = ("any", "up", "down", "flat", "high", "low", "transition", "normal", "aligned")


def boundaries(source, outer):
    if source == "historical":
        year = 2024 if outer else 2023
        return data.stamp(year), int(pd.Timestamp(year, 7, 1, tz="UTC").timestamp()*1000), data.stamp(year+1)
    if source != "synthetic":
        raise ValueError("Fuente no autorizada.")
    a = data.stamp(2019)+(90 if outer else 0)*data.DAY
    return a, a+(15 if outer else 45)*data.DAY, a+(30 if outer else 90)*data.DAY


def fit_filter(panel, name, horizon, start, end, cutoff):
    from sklearn.ensemble import GradientBoostingClassifier, HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    frame = panel.frames[panel.step]
    opens = frame.open.to_numpy()
    columns = ("roc:6", "rsi:14", "relative:20", "flow", "width:20", "vol_pct:50")
    x = np.column_stack([panel.get(k) for k in columns])
    ok = np.isfinite(x).all(axis=1)
    warm = max(32, 10080//panel.step)
    train = np.flatnonzero(ok[warm:max(warm, cutoff-horizon-2)])+warm
    test = np.flatnonzero(ok[start:end])+start
    if len(train) > 4096:
        train = train[-4096:]
    side = np.zeros(end-start, dtype=np.int8)
    if len(train) < 64 or not len(test):
        return side, dict(samples=len(train), reason="prefijo insuficiente")
    target = opens[train+2+horizon]/opens[train+2]-1
    labels = (target > 0).astype(int)
    if len(np.unique(labels)) < 2:
        return side, dict(samples=len(train), reason="una sola clase")
    seed = dict(random_state=3306)
    model = dict(logit=LogisticRegression(max_iter=200, C=.1, **seed), ridge=Ridge(alpha=10),
                 tree=DecisionTreeClassifier(max_depth=3, min_samples_leaf=24, **seed),
                 boost=GradientBoostingClassifier(n_estimators=16, max_depth=2, **seed),
                 hist=HistGradientBoostingClassifier(max_iter=16, max_leaf_nodes=7, early_stopping=False, **seed))[name]
    scaler = StandardScaler()
    model.fit(scaler.fit_transform(x[train]), target if name == "ridge" else labels)
    test_x = scaler.transform(x[test])
    pred = model.predict(test_x) if name == "ridge" else model.predict_proba(test_x)[:, 1]-.5
    if not np.isfinite(pred).all():
        raise ValueError("Pronóstico no finito.")
    threshold = .002 if name == "ridge" else .05
    side[test-start] = np.where(abs(pred) >= threshold, np.sign(pred), 0)
    # La calibración descriptiva se calcula tras predecir. Nunca realimenta al modelo.
    known = test+2+horizon < end
    labelled = test[known]+2
    realized = (opens[labelled+horizon] > opens[labelled]).astype(float)
    brier = None
    if len(labelled) and name != "ridge":
        brier = float(np.mean((pred[known]+.5-realized)**2))
    return side, dict(samples=len(train), brier=brier, evaluated=len(labelled), last_label=int(frame.index[train[-1]+2+horizon].timestamp()),
                      first_test=int(frame.index[start].timestamp()), positive=float(labels.mean()),
                      mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist(),
                      shift=float(abs(test_x.mean(axis=0)).max()))


class Simulator:
    def __init__(self, source, outer=False):
        self.source, self.outer = source, outer
        self.start, self.mid, self.end = boundaries(source, outer)
        self.key = None
        self.predict = lru_cache(20)(fit_filter)

    def prepare(self, assets, step):
        key = (tuple(assets), step)
        if key == self.key:
            return
        self.key = None
        self.groups, self.payments = [], {}
        self.last_signal, self.cache = None, {}
        self.predict.cache_clear()
        frames = {}
        loader = data.historical if self.source == "historical" else data.synthetic
        for asset in assets:
            frame, payments = loader(asset, step, self.outer)
            if int(frame.index[-1].timestamp()*1000) >= self.end or payments[-1, 0] >= self.end:
                raise ValueError("El panel excede la partición.")
            frames[asset], self.payments[asset] = frame, payments
        for segment in data.continuous(frames, step):
            if int(next(iter(segment.values())).index[-1].timestamp()*1000) < self.start:
                continue
            panels = {k: Panel(v, step) for k, v in segment.items()}
            self.groups.append(({k:p.frames[step] for k,p in panels.items()}, panels))
        self.key = key

    def run(self, job):
        started = perf_counter()
        rule = rules.validate(job["rule"])
        model, regime, variant = job["model"], job["regime"], job["variant"]
        if model not in MODELS or regime not in REGIMES or variant not in ("base", "delay", "slip", "late", "rotate"):
            raise ValueError("Combinación fuera de registro.")
        scenarios = ("base", "adverse") if variant not in ("delay", "slip") else (variant, "adverse")
        accounts = [Account(rule, job["profile"], s) for s in scenarios]
        step = rule["step"]
        self.prepare(rule["assets"], step)
        identity = rules.fingerprint(rule)
        if self.last_signal != identity:
            self.last_signal, self.cache = identity, {}
        spans, fits, signatures = [], [], []
        for frames, panels in self.groups:
            idx = next(iter(frames.values())).index
            warm = max(32, 10080//step)
            signals = {}
            for asset, panel in panels.items():
                if panel not in self.cache:
                    self.cache[panel] = rules.signals(rule, panel, include_levels=False)
                sig = self.cache[panel]
                if model != "rule" or regime != "any" or variant == "rotate":
                    sig = sig.copy()
                if regime == "aligned":
                    sig.loc[sig.trend != "up", "long"] = False
                    sig.loc[sig.trend != "down", "short"] = False
                elif regime != "any":
                    match = (sig.trend == regime) | (sig.volatility == regime)
                    sig.loc[~match, ["long", "short"]] = False
                if variant == "rotate":
                    sig[["long","short"]] = sig[["long","short"]].shift(max(1, 1440//step), fill_value=False)
                signals[asset] = sig
            for a, b in ((self.start, self.mid), (self.mid, self.end)):
                at = a+(7*data.DAY if variant == "late" else 0)
                first = max(warm, int(idx.searchsorted(pd.Timestamp(at, unit="ms", tz="UTC"))))
                end = int(idx.searchsorted(pd.Timestamp(b, unit="ms", tz="UTC")))
                if first+rule["hold"]+3 >= end:
                    continue
                spans.append((int(idx[first].timestamp()*1000), int(idx[end-1].timestamp()*1000)+step*data.MINUTE))
                for asset, sig in signals.items():
                    if model != "rule":
                        # En el exterior también el segundo semestre conserva el ajuste previo al año.
                        cutoff = int(idx.searchsorted(pd.Timestamp(self.start, unit="ms", tz="UTC"))) if self.outer else first
                        pred, info = self.predict(panels[asset], model, rule["hold"], first, end, cutoff)
                        fits.append(info | dict(asset=asset))
                        for col, sign in (("long", 1), ("short", -1)):
                            mask = sig.index[first:end][pred != sign]
                            sig.loc[mask, col] = False
                    signatures.append([asset, first, end, digest(np.packbits(
                        sig[["long","short"]].iloc[first:end].to_numpy()).tobytes().hex())])
                for account in accounts:
                    account.segment(frames, signals, self.payments, first, end)
        base, adverse = [analytics.stats(account, spans, self.start, self.mid, self.end) for account in accounts]
        result = analytics.judge(base, adverse, self.outer)
        return result | dict(base=base, adverse=adverse, signature=base["signature"], signals=digest(signatures),
            spans=spans, fits=fits, trades=accounts[0].trades, adverse_trades=accounts[1].trades,
            seconds=perf_counter()-started, window=[self.start, self.mid, self.end], scenarios=list(scenarios))
