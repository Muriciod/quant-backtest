"""Catorce hipótesis iniciales editables. No contienen resultados ni reglas privadas."""
from ..config import ASSETS
from .indicators import STEPS as INTERVALS
from .rules import STEPS, validate

_CATALOG = (
    ("vwap_pullback", "VWAP TREND PULLBACK",
     "Las compras o ventas fraccionadas pueden continuar después de un retroceso.",
     "Contrastar el sesgo superior con la recuperación del VWAP y el regreso de impulso o volumen."),
    ("sweep", "LIQUIDITY SWEEP REVERSAL",
     "Una incursión breve fuera del último extremo puede agotar las órdenes agresivas.",
     "Exigir recuperación en el barrido y después la ruptura de la estructura contraria."),
    ("silver_bullet", "ICT SILVER BULLET",
     "La concentración horaria de actividad podría amplificar el desplazamiento tras un barrido.",
     "Buscar una brecha de tres velas tras el barrido y confirmar el cuerpo en una ventana de Nueva York."),
    ("order_block", "ORDER BLOCK + MARKET STRUCTURE",
     "La primera vuelta a la zona previa a un impulso puede encontrar interés residual.",
     "Exigir ruptura con desplazamiento, primer retorno a la vela contraria y cierre favorable."),
    ("opening_range", "OPENING RANGE BREAKOUT",
     "La incorporación de participantes de Nueva York puede prolongar la primera ruptura.",
     "Fijar el rango de 09:30 a 10:00 locales y exigir volumen superior al habitual."),
    ("vwap_reversion", "VWAP MEAN REVERSION",
     "En lateralidad, una desviación transitoria puede revertir al precio ponderado.",
     "Exigir una desviación normalizada y recuperación de RSI antes de alcanzar la media."),
    ("donchian", "DONCHIAN + ATR",
     "Una ruptura de extremos recientes puede atraer más órdenes en el mismo sentido.",
     "Excluir baja volatilidad relativa y seguir el movimiento con un stop basado en ATR."),
    ("swing_trend", "SWING TREND FOLLOWING",
     "La reducción transitoria de presión podría permitir retomar una tendencia de varios días.",
     "Combinar sesgo diario, estructura de cuatro horas y recuperación de una media horaria."),
    ("compression", "COMPRESSION BREAKOUT",
     "Después de una compresión, un incremento de actividad puede acompañar la expansión.",
     "Combinar bandas estrechas y ATR bajo antes del cruce con volumen y volatilidad crecientes."),
    ("momentum", "MULTI-TIMEFRAME MOMENTUM",
     "La persistencia en horizontes distintos puede reflejar ejecución repartida en el tiempo.",
     "Confirmar el impulso superior con tres observaciones inferiores y cerrar al debilitarse."),
    ("failed_breakout", "FAILED BREAKOUT",
     "Quienes quedan atrapados tras una ruptura fallida podrían acelerar el retorno al rango.",
     "Exigir ruptura de pivote, recuperación rápida del nivel y vela de confirmación."),
    ("flow_activity", "FLOW + ACTIVITY",
     "Una presión agresiva sesgada puede importar solo cuando también aumenta la actividad.",
     "Cruzar fracción de flujo firmado, importe relativo y número relativo de operaciones."),
    ("reaction", "SUPPORT AND RESISTANCE REACTION",
     "Un extremo confirmado puede atraer liquidez contraria cerca de la zona.",
     "Acotar distancia en ATR, exigir rechazo al cierre y apuntar al extremo opuesto."),
    ("continuation", "TREND CONTINUATION AFTER CONSOLIDATION",
     "Una pausa de baja volatilidad puede preceder a una segunda etapa de ejecución.",
     "Exigir tendencia y pendiente alineadas al romper un canal tras una consolidación."),
)


def _group(op, *args):
    return dict(op=op, args=list(args))


def _cmp(left, op, right):
    return dict(left=left, op=op, right=right)


def _blocks(key, sign, context):
    positive = sign == 1
    same, reverse = ("gt", "lt") if positive else ("lt", "gt")
    cross = "cross_up" if positive else "cross_down"
    zone = "support" if positive else "resistance"
    extreme = "high" if positive else "low"
    pullback = "low" if positive else "high"
    body = _cmp("close", same, "open")
    active = _cmp("relative:20", "gt", 1.2)
    rsi = _cmp("rsi:14", same, 50)
    broken = _cmp("close", reverse, zone)
    opposing = _cmp("bos", "eq", -sign)

    def above(left, right):
        return _cmp(left, same, right)

    def sequence(first, then, bars=6):
        return dict(op="sequence", first=first, then=then, bars=bars)

    def window(start, end):
        return dict(op="window", zone="America/New_York", start=start, end=end)

    def side(setup, confirm, trigger, invalidation):
        return dict(setup=setup, confirm=confirm, trigger=trigger,
                    invalidation=invalidation, abstain=_cmp("volume", "eq", 0))

    if key == "vwap_pullback":
        near, far = context[0], context[-1]
        trend = above(f"close@{far}", f"ema:20@{far}")
        dip = _cmp(f"{pullback}@{near}", "le" if positive else "ge", f"ema:8@{near}")
        setup = _group("and", trend, dict(op="within", bars=6, arg=dip))
        return side(setup, _group("or", rsi, active), _cmp("close", cross, "vwap_day"),
                    _cmp("close", reverse, f"ema:20@{far}"))
    if key == "sweep":
        return side(None, body, sequence(_cmp("sweep", "eq", sign), _cmp("bos", "eq", sign)), broken)
    if key == "silver_bullet":
        times = _group("or", window("03:00", "04:00"), window("10:00", "11:00"),
                       window("14:00", "15:00"))
        return side(times, body, sequence(_cmp("sweep", "eq", sign), _cmp("fvg", "eq", sign)), opposing)
    if key == "order_block":
        return side(dict(op="within", bars=7, arg=_cmp("block", "eq", sign)), body,
                    _cmp("block_retest", "eq", sign), opposing)
    if key == "opening_range":
        return side(window("10:00", "16:00"), active, _cmp("close", cross, "opening_" + extreme),
                    _cmp("close", reverse, "opening_" + pullback))
    if key == "vwap_reversion":
        stretch = _cmp("vwap_z:20", reverse, -sign)
        recovery = _cmp("rsi:14", cross, 35 if positive else 65)
        return side(_cmp("adx:14", "lt", 25), _cmp("close", reverse, "vwap_day"),
                    sequence(stretch, recovery, 4), _cmp("close", "ge" if positive else "le", "vwap_day"))
    if key == "donchian":
        return side(None, _cmp("vol_pct:50", "ge", 30), above("close", "donchian_" + extreme + ":20"),
                    _cmp("close", reverse, "ema:20"))
    if key == "swing_trend":
        pivot = _cmp("hl@240" if positive else "lh@240", "eq", 1)
        setup = _group("and", above("close@1440", "ema:20@1440"), dict(op="within", bars=24, arg=pivot))
        return side(setup, rsi, sequence(_cmp(pullback, reverse, "ema:8"), _cmp("close", cross, "ema:8")),
                    _cmp("close@240", reverse, "ema:20@240"))
    if key == "compression":
        squeeze = _group("and", _cmp("width:20", "lt", .03), _cmp("vol_pct:50", "lt", 30))
        expand = _group("and", active, _cmp("vol_pct:50", "ge", 30))
        return side(dict(op="within", bars=5, arg=squeeze), expand,
                    _cmp("close", cross, "upper:20" if positive else "lower:20"),
                    _cmp("close", reverse, "sma:20"))
    if key == "momentum":
        return side(above(f"roc:6@{context[-1]}", 0), above("histogram", 0),
                    dict(op="consecutive", bars=3, arg=above("roc:6", 0)),
                    _cmp("roc:6", "le" if positive else "ge", 0))
    if key == "failed_breakout":
        return side(None, body, sequence(opposing, _cmp("close", cross, zone), 4),
                    dict(op="consecutive", bars=5, arg=broken))
    if key == "flow_activity":
        return side(above("flow", sign * .12), _cmp("count_relative:20", "gt", 1), active,
                    _cmp("flow", reverse, -sign * .10))
    if key == "reaction":
        return side(_cmp(zone + "_gap", "le", .35), above("close", zone), body, broken)
    consolidation = _group("and", _cmp("width:20", "lt", .04), _cmp("vol_pct:50", "lt", 30))
    return side(above("ema:8", "ema:21"), above("slope:20", 0),
                sequence(consolidation, above("close", "donchian_" + extreme + ":10")),
                _cmp("ema:8", reverse, "ema:21"))


def make(name, style, step):
    row = next((item for item in _CATALOG if name in item[:2]), None)
    if row is None or type(style) is not str or type(step) is not int or step not in STEPS.get(style, ()):
        raise ValueError("Plantilla, modalidad o temporalidad no habilitada.")
    key, title, hypothesis, rationale = row
    if ((key in ("silver_bullet", "opening_range") and step > 15)
            or (key in ("vwap_pullback", "vwap_reversion", "momentum") and step == 1440)
            or (key == "swing_trend" and (style, step) != ("swing", 60))):
        raise ValueError("La plantilla necesita otra combinación de modalidad y temporalidad.")
    context = []
    if key in ("vwap_pullback", "swing_trend", "momentum"):
        context = [m for m in INTERVALS if m > step][:1 if key == "momentum" else 2]
    duration = dict(scalp=30, day=240, swing=4320)[style]
    limits = "Hipótesis exploratoria. Las velas no identifican órdenes individuales ni el recorrido intravela."
    if style == "scalp":
        limits += " Escalping limitado por la granularidad y la latencia de ejecución."
    return validate(dict(
        schema=1, id=key, name=title, version=1, origin="local", hypothesis=hypothesis, rationale=rationale,
        refutation="Descartar si no supera los requisitos de muestra, riesgo y resultado neto de ASD-06.",
        limitations=limits, market="USD-M", data=["ohlcv", "quote", "buy", "count", "mark", "funding"],
        assets=list(ASSETS), direction="both", style=style, step=step, context=context,
        long=_blocks(key, 1, context), short=_blocks(key, -1, context), entry="next_open",
        hold=duration // step, cooldown=2, risk_bp=10, stop="structure" if key in ("sweep", "reaction") else "atr",
        atr_mult=1.5, target="structure" if key == "reaction" else "fixed", reward=2.0,
        partial=key == "swing_trend", trailing=key in ("donchian", "swing_trend"), breakeven=key == "swing_trend"))


def library():
    return [make(key, "swing", 60) if key == "swing_trend" else make(key, "day", 15)
            for key, *_ in _CATALOG]
