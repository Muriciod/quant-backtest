"""Diagnóstico de una trayectoria congelada. No modifica las decisiones de la cuenta."""
from decimal import Decimal, localcontext

from quant_backtest.execution import ACCOUNTING_CONTEXT
from .contract import RECIPE


def diagnose(path, settings=None):
    defaults = RECIPE["funded"]
    if settings is None:
        settings = {}
    if (type(settings) is not dict or settings.keys()-defaults.keys() or not path
            or any(type(v) is not int or not 1 <= v <= (365 if k == "days" else 100)
                   for k, v in settings.items())):
        raise ValueError("Parámetros inválidos del perfil de fondeo.")
    with localcontext(ACCOUNTING_CONTEXT):
        return _diagnose(path, defaults | settings)


def _diagnose(path, profile):
    capital = Decimal(RECIPE["capital_usdt"])
    target = capital*(100+profile["target_pct"])/100
    floor = capital*profile["floor_pct"]/100
    daily = capital*profile["daily_pct"]/100
    days = set()
    day = ambiguous = failure = None
    status = "pending"
    last = path[0][0]-3600
    equity = capital
    for at, carried, possible, proved, close, fills in path:
        if at != last+3600 or Decimal(carried) != equity:
            raise ValueError("Trayectoria de fondeo discontinua.")
        last = at
        if at//86400 != day:
            day = at//86400
            daily_floor = equity-daily
        if fills:
            days.add(day)
        equity = Decimal(close)
        low = min(Decimal(proved), equity)
        threshold = max(daily_floor, floor)
        if low <= threshold:
            failure = "total" if low <= floor else "diaria"
            status = "breach"
            break
        if Decimal(possible) <= threshold and ambiguous is None:
            ambiguous = at
        if at % 86400 == 23*3600 and equity >= target and len(days) >= profile["days"]:
            status = "met"
            break
    if ambiguous is not None and not failure:
        status = "indeterminate"
    assessed = low if failure else equity
    return dict(state=status, at=last, breach=failure, ambiguous=ambiguous, days=len(days), profile=profile,
                daily_margin=float(assessed-daily_floor), total_margin=float(assessed-floor),
                distance=float(max(0, target-equity)), equity=float(equity), lowest_proved=float(low))
