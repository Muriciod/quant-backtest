"""Lectura de campañas selladas. El gráfico causal se construye del lado de Python."""
import csv
from datetime import UTC, datetime
from decimal import Decimal
from io import StringIO

from ..config import canonical
from ..journal import Limit
from .account import ESTIMATE, ROUNDTRIP
from .contract import RECIPE, applies
from .funded import diagnose
from .search import decision

ACTIONS = {"window": set(), "decision": {"index", "reveal"}, "decisions": {"kind", "offset", "asset"},
           "funded": {"settings"}}


def _time(w, i):
    return w["curve"][0][0]+(1+i)*3600


def _utc(epoch):
    return datetime.fromtimestamp(epoch, UTC).isoformat()


def _window(w):
    result = {k: w[k] for k in ("metrics", "fit", "prediction", "bounds", "curve", "veto", "breaches",
                                 "funded", "intervals") if k in w}
    controls = w["benchmarks"]
    result.update(reference_curve=controls["reference"]["base"]["curve"],
                  controls={name: {s: v["metrics"] for s, v in pair.items()} for name, pair in controls.items()},
                  scenarios={s: w[s]["metrics"] for s in ("stress", "free", "delay") if s in w},
                  assets=w["inputs"]["symbols"], size=len(w["decisions"]))
    return result


def _items(w, kind="all", offset=0, asset=None):
    names = w["inputs"]["symbols"]
    if (kind not in ("all", "trade", "cash", "win", "loss") or type(offset) is not int or offset < 0
            or asset is not None and asset not in names):
        raise ValueError("Filtro de decisiones inválido.")
    result = []
    matches = 0
    for index, code in enumerate(w["decisions"]):
        i, j = divmod(index, len(names))
        if asset and names[j] != asset:
            continue
        trade = type(code) is int
        if kind in ("trade", "win", "loss") and not trade or kind == "cash" and trade:
            continue
        if kind in ("win", "loss"):
            net = Decimal(w["trades"][code]["net"])
            if kind == "win" and net <= 0 or kind == "loss" and net >= 0:
                continue
        if offset <= matches < offset+40:
            result.append(dict(index=index, signal=_time(w, i), asset=names[j]))
        matches += 1
    return dict(items=result, total=matches, offset=offset)


def explain(w, rule, index, reveal=False):
    if (type(index) is not int or not 0 <= index < len(w["decisions"]) or type(reveal) is not bool):
        raise ValueError("Decisión o revelación no válida.")
    source = w["inputs"]
    i, j = divmod(index, len(source["symbols"]))
    at = _time(w, i)
    forecast = w["forecast"][index] if rule else None
    threshold = rule["threshold"] if rule else None
    proposed = "cash"
    if rule and abs(forecast)-ROUNDTRIP > threshold:
        proposed = "long" if forecast > 0 else "short"
    code = w["decisions"][index]
    names = rule["columns"] if rule else []
    closes = source["close"][j]
    chart = [[at+(k-23)*3600, float(v)] for k, v in enumerate(closes[i+1:i+25])]
    result = dict(index=index, asset=source["symbols"][j], signal=at, chart=chart, rule=rule,
                  quote=source["quote"][j][i], forecast_bp=forecast, estimate_bp=ESTIMATE,
                  features=dict(zip(names, source["features"][index][:len(names)], strict=True)),
                  long_bp=forecast-ROUNDTRIP if rule else None, short_bp=-forecast-ROUNDTRIP if rule else None,
                  threshold=threshold, proposed=proposed, veto=code if code in
                  ("efectivo", "empate", "margen", "liquidez") else None)
    if reveal:
        entry, exit_ = source["open"][j][i+2], source["open"][j][i+6]
        chart.extend([[at+(k+1)*3600, float(v)] for k, v in enumerate(closes[i+25:i+29])])
        chart.append([at+5*3600, float(exit_)])
        trade = w["trades"][code] if type(code) is int else None
        result.update(trade=trade, veto=None if trade else code,
                      outcome=dict(entry=entry, exit=exit_, movement_bp=10000*(float(exit_)/float(entry)-1)))
    return result


def query(log, action, params):
    key, period = params.get("key"), params.get("period", 0)
    if (not applies(log.meta["config"]) or log.events[-1]["kind"] != "completed"
            or type(key) is not str or log.slots.get(key, {}).get("kind") != "finished"
            or type(period) is not int or period not in (0, 1)):
        raise ValueError("Se requiere una ventana de futuros completada.")
    opts = {k: v for k, v in params.items() if k not in ("key", "id", "period")}
    if opts.keys()-ACTIONS[action] or opts.get("kind", "all") not in ("all", "trade", "cash"):
        raise ValueError("Consulta de futuros no permitida.")
    row = log.detail(key)
    if period >= len(row["windows"]):
        raise ValueError("Período no disponible.")
    w = row["windows"][period]
    if "shared" in w:
        shared = log.detail(w["shared"])["windows"][period]
        if shared["bounds"] != w["bounds"]:
            raise ValueError("Reloj de decisiones inválido.")
        w.update(inputs=shared["inputs"], benchmarks=shared["benchmarks"])
    if action == "window":
        return _window(w)
    if action == "funded" and row["stage"] == "external":
        return diagnose(w["path"], **opts)
    if action == "decision" and "index" in opts:
        return explain(w, row["rule"], **opts)
    if action == "decisions":
        return _items(w, **opts)
    raise ValueError("Consulta de futuros incompleta.")


def _csv(log, archive, stream, allowance, trades):
    fields = (["entry_utc", "exit_utc", "qty", "entry_fill", "exit_fill", "gross_usdt", "fees_usdt",
               "spread_usdt", "slippage_usdt", "funding_usdt", "net_usdt", "reason"] if trades else
              ["model", "forecast_bp", "long_bp", "short_bp", "threshold_bp", "veto", "qty", "net_usdt"])
    name = "trades.csv" if trades else "decisions.csv"
    with archive.open(name, "w") as out:
        buf = StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id", "period", "index", "asset", "signal_utc", *fields])
        out.write(buf.getvalue().encode("utf-8-sig"))
        for key, e in log.slots.items():
            if e["kind"] != "finished":
                continue
            row = log.detail(key)
            names = [a+"USDT" for a in log.meta["config"]["assets"]]
            rule = row["rule"] or {}
            for period, w in enumerate(row["windows"]):
                buf.seek(0)
                buf.truncate()
                for index, code in enumerate(w["decisions"]):
                    i, j = divmod(index, len(names))
                    trade = w["trades"][code] if type(code) is int else None
                    if trades and not trade:
                        continue
                    if trades:
                        values = [_utc(trade["entry"]), _utc(trade["exit"]),
                                  *(trade[k] for k in ("qty", "entry_fill", "exit_fill", "gross", "fees",
                                                       "spread", "slippage", "funding", "net", "reason"))]
                    else:
                        r = w["forecast"][index] if rule else None
                        values = [rule.get("model"), r, r-ROUNDTRIP if rule else None, -r-ROUNDTRIP if rule else None,
                                  rule.get("threshold"), None if trade else code,
                                  trade["qty"] if trade else 0, trade["net"] if trade else None]
                    writer.writerow([key, period+1, index, names[j], _utc(_time(w, i)), *values])
                raw = buf.getvalue().encode()
                if stream.tell()+len(raw)+131072 > allowance:
                    raise Limit("El CSV excede la cuota de exportación.")
                out.write(raw)


def export(log, archive, stream, allowance):
    report = dict(recipe=RECIPE, configuration=log.meta["config"], timezone="UTC",
                  decision=decision([log.slots[f"e{i}"]["row"] for i in range(3)]),
                  units=dict(net="fracción de 10000 USDT", gross="fracción de 10000 USDT", costs="fracción de 10000 USDT",
                             adverse="fracción de 10000 USDT", excess="fracción de 10000 USDT",
                             reference="fracción de 10000 USDT", fees="USDT", funding="USDT",
                             spread="USDT", slippage="USDT", score="pb", time="segundos Unix UTC",
                             drawdown="fracción del máximo", turnover="nominal ejecutado / 10000 USDT"),
                  note="Exploratorio. C cerrada. Cuentas simuladas reiniciadas. Sin validación independiente. "
                       "CSV de decisiones y operaciones del escenario base. El JSON incluye los demás escenarios. "
                       "Las variables comunes están en inputs del primer ordinal de cada período, por hora y símbolo. "
                       "Un índice sin ejecución no tiene beneficio por operación.")
    archive.writestr("procedure.json", canonical(report))
    for trades in (False, True):
        _csv(log, archive, stream, allowance, trades)
