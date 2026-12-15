"""Calendario causal de eventos y controles. Las salidas son solo timestamps."""

from bisect import bisect_left
from collections import defaultdict
from datetime import date, time

import numpy as np
import pandas as pd

from .engine import RESEARCH_END

STEP = pd.Timedelta(minutes=15)


def _session(index, signal, hold):
    target, control = (time.fromisoformat(signal[k]) for k in ("target_utc","control_utc"))
    def minutes(t):
        return 60*t.hour+t.minute
    gap = minutes(target)-minutes(control)
    if (target.second or control.second or target.microsecond or control.microsecond
            or minutes(target)%15 or minutes(control)%15 or gap < 15*(hold+2)):
        raise ValueError("horas de sesión desalineadas o superpuestas")
    entry = index+STEP
    signals = (entry.hour==target.hour)&(entry.minute==target.minute)
    return signals, gap//15


def _compression(frame, signal):
    short = signal["short"]
    reference = signal["reference"]
    if (type(short) is not int or short < 1 or type(reference) is not int or reference < 1
            or not 0 < signal["maximum_ratio"] < signal["control_ratio"]
            or signal["max_control_days"] < 1 or signal["reference_range_bp_boundary"] <= 0):
        raise ValueError("configuración de compresión inválida")
    ranges = (frame.high-frame.low)/frame.open
    fast = ranges.shift().rolling(short).mean()
    baseline = ranges.shift(short+1).rolling(reference).mean()
    ratio = fast/baseline.where(baseline>0)
    breaks = frame.close > frame.high.shift().rolling(short).max()
    return (breaks & ratio.le(signal["maximum_ratio"]), breaks & ratio.ge(signal["control_ratio"]),
            baseline.ge(signal["reference_range_bp_boundary"]/10000))


def detect(frame, config):
    times = pd.DatetimeIndex(frame.timestamp)
    if (times.tz is None or str(times.tz)!="UTC" or times.hasnans
            or not len(times)
            or times[-1]+STEP>RESEARCH_END or not (times==times.floor("15min")).all()
            or not np.all((times[1:]-times[:-1])==STEP)):
        raise ValueError("se requiere secuencia UTC continua anterior a 2025")
    start, end = (date.fromisoformat(config["period"][k]) for k in ("start","end"))
    horizon = config["horizon_minutes"]//15
    last = 1+horizon
    quarters = times.year*4 + (times.month-1)//3
    signal = config["signal"]
    kind = signal["kind"]
    if kind=="session":
        marked, offset = _session(times, signal, horizon)
        positions = np.flatnonzero(marked)
        candidates = {}
    elif kind=="compression":
        marked, neutral, high_range = _compression(frame, signal)
        positions = np.flatnonzero(marked)
        strata = list(zip(quarters,times.hour//6,high_range))
        candidates = defaultdict(list)
        for i in np.flatnonzero(neutral):
            if start <= times[i].date() < end:
                candidates[strata[i]].append(i)
    else:
        raise ValueError("detector requiere un universo contemporáneo")
    used = set()
    events = []
    for i in positions:
        if not start <= times[i].date() < end:
            continue
        window = range(i,i+last+1)
        match = None
        if (i+last >= len(times) or quarters[i]!=quarters[i+last] or times[i+last].date()>=end):
            status = "censored"
        elif not used.isdisjoint(window):
            status = "overlap"
        else:
            used.update(window)
            if kind=="session":
                options = [i-offset] if i>=offset and times[i-offset].date()>=start else []
            else:
                pool = candidates[strata[i]]
                keep = bisect_left(pool,i-last)
                first = bisect_left(pool,i-signal["max_control_days"]*96)
                options = reversed(pool[first:keep])
            for j in options:
                earlier = range(j,j+last+1)
                if (quarters[j]==quarters[i] and used.isdisjoint(earlier)):
                    used.update(earlier)
                    match = j
                    break
            status = "matched" if match is not None else "unmatched"
        events.append(dict(index=int(i), signal=times[i], entry=times[i]+STEP, exit=times[i]+last*STEP,
                           status=status, control_entry=times[match]+STEP if match is not None else None,
                           control_exit=times[match]+last*STEP if match is not None else None))
    return events
