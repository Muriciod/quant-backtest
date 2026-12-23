"""Evaluación por política, con cachés privadas de la fase interior o exterior."""
from functools import lru_cache
from time import perf_counter

import numpy as np
import pandas as pd

from ..config import ASSETS, digest
from . import analytics, data, rules, training
from .account import Account
from .indicators import FACTORS
from .portfolio import Portfolio, allocate

MODELS = ("rule", *training.MINIMUM)
REGIMES = ("any", "up", "down", "flat", "high", "low", "transition", "normal", "aligned")


def boundaries(source, outer):
    if source == "historical":
        year = 2024 if outer else 2023
        return data.stamp(year), int(pd.Timestamp(year, 7, 1, tz="UTC").timestamp()*1000), data.stamp(year+1)
    if source != "synthetic":
        raise ValueError("Fuente no autorizada.")
    a = data.stamp(2019)+(90 if outer else 0)*data.DAY
    return a, a+(15 if outer else 45)*data.DAY, a+(30 if outer else 90)*data.DAY


def _signal_key(rule):
    # Las salidas, el perfil y la lista de activos no cambian la señal por contrato.
    return digest([rule[k] for k in ("long", "short", "direction", "step")] +
                  ["structure" in (rule["stop"],rule["target"])])


class Simulator:
    def __init__(self, source, outer=False):
        self.source, self.outer = source, outer
        self.start, self.mid, self.end = boundaries(source, outer)
        self.load = lru_cache(4)(self._load)
        self.fit = lru_cache(64)(training.fit)
        self.cache = {}
        self.last_signal = None
        self.timing = {}

    def _load(self, step, symbols):
        from .mechanisms import panels
        frames, payments = {}, {}
        loader = data.historical if self.source == "historical" else data.synthetic
        for asset in symbols:
            frame, fees = loader(asset, step, self.outer)
            if int(frame.index[-1].timestamp()*1000) >= self.end or fees[-1, 0] >= self.end:
                raise ValueError("El panel excede la partición.")
            frames[asset], payments[asset] = frame, fees
        groups = [panels(segment, step) for segment in data.continuous(frames, step)]
        if not groups:
            raise ValueError("Sin tramos completos en el calendario solicitado.")
        return groups, payments

    def _models(self, groups, name, rule):
        plans = {}
        if name in training.MINIMUM:
            cuts = (self.start,) if self.outer else (self.start, self.mid, self.end)
            for asset in rule["assets"]:
                history = tuple(group[asset] for group in groups)
                for cutoff in cuts:
                    plans[asset,cutoff] = self.fit(history, name, rule["hold"], cutoff)
        return plans

    def _signals(self, panel, rule, model, regime, variant):
        from .mechanisms import transition
        if panel not in self.cache:
            self.cache[panel] = rules.signals(rule, panel, include_levels=False)
        sig = self.cache[panel]
        if model != "rule" or regime != "any" or variant == "rotate":
            sig = sig.copy()
        if regime == "aligned":
            sig.loc[sig.trend != "up", "long"] = False
            sig.loc[sig.trend != "down", "short"] = False
        elif regime != "any":
            match = transition(panel.regimes()) if regime == "changed" else (
                (sig.trend == regime) | (sig.volatility == regime))
            sig.loc[~match, ["long", "short"]] = False
        if variant == "rotate":
            sig[["long","short"]] = sig[["long","short"]].shift(max(1,1440//panel.step), fill_value=False)
        if model == "simple":
            roc = panel.get("roc:6")
            sig.loc[~(roc > 0),"long"] = False
            sig.loc[~(roc < 0),"short"] = False
        return sig

    def run(self, job):
        started = perf_counter()
        rule = rules.validate(job["rule"])
        model, regime, variant = job["model"], job["regime"], job["variant"]
        if (model not in (*MODELS,"simple") or regime not in (*REGIMES,"changed") or
                variant not in ("base", "delay", "slip", "late", "rotate", "passive")):
            raise ValueError("Combinación fuera de registro.")
        step = rule["step"]
        assets = rule["assets"]
        # El calendario de 15 min y superiores de los cinco contratos tiene el mismo hueco.
        common = rule["origin"]=="local" and step >= 15
        needs_peers = any(ref in str([rule["long"],rule["short"]]) for ref in FACTORS)
        groups, payments = self.load(step, tuple(ASSETS if common or needs_peers else assets))
        prepared = perf_counter()
        before = self.fit.cache_info().hits
        plans = self._models(groups, model, rule)
        fit_records = [p.info | dict(asset=k[0]) for k,p in plans.items()]
        trained = perf_counter()
        scenarios = ("base", "adverse") if variant not in ("delay", "slip") else (variant, "adverse")
        passive = variant == "passive"
        profile = job["profile"]
        if passive or "allocation" in profile:
            prefix = next((g for g in reversed(groups) if g[assets[0]].index[0].timestamp()*1000 < self.start), None)
            if prefix is None:
                raise ValueError("Falta el historial de pesos.")
            budgets = allocate({k:prefix[k].frames[step] for k in assets}, profile.get("allocation","equal"), self.start)
            accounts = [Portfolio(rule, profile, s, budgets, passive) for s in scenarios]
        else:
            accounts = [Account(rule, profile, s) for s in scenarios]
        identity = _signal_key(rule)
        if self.last_signal != identity:
            self.last_signal, self.cache = identity, {}
        spans, fits, signatures = [], [], []
        for group in groups:
            idx = group[assets[0]].index
            if idx[-1].timestamp()*1000 < self.start:
                continue
            frames = {k:group[k].frames[step] for k in assets}
            signals = {k:self._signals(group[k], rule, model, regime, variant) for k in assets}
            for a, b in ((self.start, self.mid), (self.mid, self.end)):
                at = a+(7*data.DAY if variant == "late" else 0)
                first = max(32, 10080//step, int(idx.searchsorted(pd.Timestamp(at, unit="ms", tz="UTC"))))
                end = int(idx.searchsorted(pd.Timestamp(b, unit="ms", tz="UTC")))
                if first+rule["hold"]+3 >= end:
                    continue
                spans.append((int(idx[first].timestamp()*1000), int(idx[end-1].timestamp()*1000)+step*data.MINUTE))
                for asset, sig in signals.items():
                    if plans:
                        fitted = plans[asset,self.start if self.outer else a]
                        pred, info = fitted.predict(group[asset], first, end)
                        allowed = sig[["long","short"]].iloc[first:end].to_numpy()
                        opportunities = int(allowed.sum())
                        for col, sign in (("long", 1), ("short", -1)):
                            sig.loc[sig.index[first:end][pred != sign], col] = False
                        accepted = int(sig[["long","short"]].iloc[first:end].to_numpy().sum())
                        fits.append(info | dict(asset=asset, period=a, opportunities=opportunities, accepted=accepted))
                    signatures.append([asset, first, end, digest(np.packbits(
                        sig[["long","short"]].iloc[first:end].to_numpy()).tobytes().hex())])
                for account in accounts:
                    account.segment(frames, signals, payments, first, end)
        base, adverse = [analytics.stats(account, spans, self.start, self.mid, self.end) for account in accounts]
        training_ok = (all(p.info["eligible"] for p in plans.values()) and
            not any(f.get("prediction_failed") for f in fits) and
            (not plans or all(any(f["predictions"] and f["asset"] == k and f["period"] == a for f in fits)
                              for k in assets for a in (self.start,self.mid))))
        result = analytics.evaluate(base, adverse, job, self.outer, fit_records, fits, training_ok)
        self.timing = dict(load=prepared-started, training=trained-prepared, hits=self.fit.cache_info().hits-before,
                           compute=perf_counter()-trained)
        return result | dict(base=base, adverse=adverse, signature=base["signature"], signals=digest(signatures),
            training=fit_records, training_ok=training_ok, spans=spans, fits=fits, trades=accounts[0].trades,
            adverse_trades=accounts[1].trades, seconds=perf_counter()-started,
            window=[self.start, self.mid, self.end], scenarios=list(scenarios))
