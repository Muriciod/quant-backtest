"""Registro y criterios de viabilidad independientes del motor de simulación."""

from datetime import date
from decimal import Decimal, localcontext
from hashlib import sha256
import json
import re

from .engine import RESEARCH_END
from .execution import ACCOUNTING_CONTEXT, BPS, ExecutionCosts

DATA_FIELDS = {
    "compression": {"timestamp", "open", "high", "low", "close"},
    "session": {"timestamp"},
    "cross_section": {"timestamp", "open", "close", "quote_asset_volume"},
}


def freeze(path):
    """Devuelve la definición validada y los bytes exactos utilizados."""
    payload = path.read_bytes()
    config = json.loads(payload)
    if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", config["id"])
            or not re.fullmatch(r"[1-9][0-9]*\.[0-9]+\.[0-9]+", config["version"])):
        raise ValueError("identificador o versión inválidos")
    start, end = (date.fromisoformat(config["period"][bound]) for bound in ("start", "end"))
    if not start < end <= RESEARCH_END.date():
        raise ValueError("período fuera de la investigación")
    data = config["data"]
    kind = config["signal"]["kind"]
    inference = config["inference"]
    approval = config["approval"]
    interval = "1d" if kind=="cross_section" else "15m"
    unit = 1440 if interval=="1d" else 15
    horizon = config["horizon_minutes"]
    if (kind not in DATA_FIELDS or set(data["fields"]) != DATA_FIELDS[kind]
            or data["interval"]!=interval or horizon<unit or horizon%unit or data["minimum_assets"]<2
            or data["point_in_time_universe"] != (kind=="cross_section")
            or inference["method"]!="quarterly_t" or inference["draws"]<1
            or not 0 < inference["sigma_bp"] or not 0 < inference["critical"]
            or not 0 < config["minimum_net_edge_bp"]
            or any(not 0 < approval[k] < 1 for k in
                   ("required_power","max_fwer","min_coverage","min_match_rate"))
            or any(type(approval[k]) is not int or approval[k]<1 for k in
                   ("min_years","min_quarters","min_pairs_per_asset"))):
        raise ValueError("definición de investigación inválida")
    if not all(isinstance(config[k], str) and config[k].strip()
               for k in ("economic_hypothesis","name","benchmark")):
        raise ValueError("requiere hipótesis y benchmark explícitos")
    if set(config["costs"]) != {"base","stress"}:
        raise ValueError("se requieren ambos escenarios de costo")
    for costs in config["costs"].values():
        ExecutionCosts(*costs)
    return config, sha256(payload).hexdigest(), payload


def economics(costs, target):
    with localcontext(ACCOUNTING_CONTEXT):
        buy, sell, slip = (Decimal(str(v))/BPS for v in costs)
        retention = (1-sell)*(1-slip)/((1+buy)*(1+slip))
        factor = 1+Decimal(str(target))/BPS
        return dict(retention=float(retention), flat_net_bp=float((retention-1)*BPS),
                    break_even_gross_bp=float((1/retention-1)*BPS),
                    gross_for_net_target_bp=float((factor/retention-1)*BPS),
                    gross_excess_for_net_target_bp=float(Decimal(str(target))/retention))


def screen(complete, sample, calibrated):
    if not complete:
        return "LIMITADA"
    return "VIABLE" if sample and calibrated else "INVIABLE"
