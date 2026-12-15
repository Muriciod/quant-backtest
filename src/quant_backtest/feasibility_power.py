"""Potencia a partir del calendario de pares, sin precios ni retornos históricos."""

from collections import Counter, defaultdict
from datetime import date

import numpy as np

SCENARIOS = ("iid", "shared_day", "shared_week", "changing_scale", "persistent")
PROSPECTIVE = (4,13,26,52,104,208,416,832)


def schedule(daily, start, end):
    """Retiene los trimestres vacíos y calcula concentración diaria y semanal."""
    days = defaultdict(list)
    weeks = defaultdict(Counter)
    def key(d):
        return d.year*4+(d.month-1)//3
    for day, count in sorted(daily.items()):
        if not start <= day < end or count < 1:
            raise ValueError("recuento diario fuera del calendario")
        days[key(day)].append(count)
        weeks[key(day)][day.isocalendar()[:2]] += count
    return [dict(quarter=f"{q//4}-Q{q%4+1}", pairs=sum(days[q]), daily_sq=sum(n*n for n in days[q]),
                 weekly_sq=sum(n*n for n in weeks[q].values()))
            for q in range(key(start),key(date.fromordinal(end.toordinal()-1))+1)]


def _profile(n, calendar):
    daily = np.full(60,n//60)
    daily[:n%60] += 1
    week = daily.reshape(12,5).sum(axis=1)
    return [dict(quarter=row["quarter"], pairs=n, daily_sq=int(daily@daily), weekly_sq=int(week@week))
            for row in calendar]


def simulate(profile, *, draws, seed, sigma, target, critical, power):
    counts = np.array([r["pairs"] for r in profile])
    mask = counts>0
    n = counts[mask]
    if len(n)<2:
        return []
    day_sq = np.array([r["daily_sq"] for r in profile])[mask]
    week_sq = np.array([r["weekly_sq"] for r in profile])[mask]
    iid = 1/n
    day = day_sq/n**2
    week = week_sq/n**2
    daily_mix = .4*iid+.6*day
    scale = np.where(np.arange(len(profile))<len(profile)//2,.75,1.5)[mask]
    factors = (iid,daily_mix,.4*iid+.25*day+.35*week,daily_mix*scale**2,daily_mix)
    rows = []
    for i,(name,variance) in enumerate(zip(SCENARIOS,factors)):
        rng = np.random.default_rng([seed,i])
        errors = rng.normal(size=(draws,len(n),2))*(sigma/np.sqrt(2))*np.sqrt(variance)[None,:,None]
        errors[:,:,1] = errors[:,:,0]-errors[:,:,1]
        if name=="persistent":
            flips = np.where(rng.random((draws,len(profile)))<.20,-1,1)
            flips[:,0] = rng.choice([-1,1],draws)
            drift = 10*np.cumprod(flips,axis=1)[:,mask]
            errors += drift[:,:,None]
        center = errors.mean(axis=1)
        width = critical*errors.std(axis=1,ddof=1)/np.sqrt(len(n))
        low, high = center-width, center+width
        needed = (-low).max(axis=1)
        rows.append(dict(scenario=name, pairs=int(n.sum()), quarters=len(n),
                         coverage=float(((low<=0)&(high>=0)).all(axis=1).mean()),
                         fwer=float((low>0).any(axis=1).mean()), power=float((needed<target).mean()),
                         mde_bp=max(0.,float(np.quantile(needed,power,method="higher"))),
                         effective_pairs=float(sigma**2/center[:,1].var(ddof=1))))
    return rows


def passes(rows, thresholds):
    return bool(rows) and all(row["coverage"]>=thresholds["min_coverage"]
                              and row["fwer"]<=thresholds["max_fwer"]
                              and row["power"]>=thresholds["required_power"] for row in rows)


def assess_power(profile, config):
    inference = config["inference"]
    approval = config["approval"]
    kwargs = dict(draws=inference["draws"],seed=inference["seed"],sigma=inference["sigma_bp"],
                  target=config["minimum_net_edge_bp"],critical=inference["critical"],power=approval["required_power"])
    observed = simulate(profile, **kwargs)
    observations = []
    for n in PROSPECTIVE:
        for row in simulate(_profile(n,profile),**kwargs):
            observations.append(dict(pairs_per_quarter=n,**row))
    required = next((n*len(profile) for n in PROSPECTIVE
                     if passes([row for row in observations if row["pairs_per_quarter"]==n],approval)),None)
    return observed, observations, required
