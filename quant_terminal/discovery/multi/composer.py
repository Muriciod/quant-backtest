"""Composición canónica y selector causal de oportunidades para ASD-05."""
from math import ceil, sqrt
import random

import numpy as np

from ..adaptive.search import _fit
from ..config import ASSETS, canonical, digest
from .contract import RECIPE
from .features import GRAMMAR, Panel, direction

G = GRAMMAR
DOMAINS = dict(asset="assets",side="sides",meta="meta",context="context",model="models",
               profile="profiles",threshold="thresholds_bp",exit="exits")


def _confirmations(family,context):
    skip = set()
    if family in ("ema","pullback"):
        skip.update(("macd","slope"))
    if family=="rsi":
        skip.add("rsi")
    if context=="active":
        skip.add("volume")
    return [k for k in G["confirm"] if k not in skip]


def compose(rule,**changes):
    r = rule | changes
    family = r["family"]
    step = str(r["step"])
    checks = sorted(r["confirm"])
    if (family not in G["families"] or r["trigger"] not in G["families"][family]
            or step not in G["horizons"] or r["horizon"] not in G["horizons"][step]
            or any(r[field] not in G[domain] for field,domain in DOMAINS.items())
            or len(checks)>G["max_confirm"] or len(set(checks))!=len(checks)
            or not set(checks).issubset(_confirmations(family,r["context"]))
            or {"macd","slope"}<=set(checks)):
        raise ValueError("Cláusulas incompatibles en ASD-05.")
    level = G["models"][r["model"]]
    complexity = (1+len(checks)+(r["trigger"]!="now")+(r["asset"]!="all")+(r["side"]!="both")
                  +(r["context"]!="any")+(r["exit"]!="time")+2*(r["meta"]=="pair")
                  +(1 if r["model"]=="ridge" else 3*level))
    return dict(family=family,setup=family,step=int(step),horizon=int(r["horizon"]),trigger=r["trigger"],
                confirm=checks,complexity=complexity,**{k:r[k] for k in DOMAINS})


def validate_rule(rule):
    try:
        if type(rule) is dict and type(rule["threshold"]) is int and canonical(rule)==canonical(compose(rule)):
            return
    except (KeyError,TypeError,ValueError):
        pass
    raise ValueError("Estrategia ajena a la gramática de ASD-05.")


def baseline(asset="all",step=60):
    return compose(dict(family="ema",asset=asset,side="both",step=step,
                        horizon=4 if step==60 else G["horizons"][str(step)][0],
                        trigger="now",context="any",confirm=[],model="rule",threshold=0,
                        meta="single",exit="time",profile="flat1"))


def propose(seed,fold,ordinal,steps,parent=None):
    if (type(ordinal) is not int or ordinal not in range(80000) or fold not in range(3)
            or not steps or not set(steps)<=set(map(int,G["horizons"]))):
        raise ValueError("Propuesta fuera de contrato.")
    anchor = baseline(step=60 if 60 in steps else steps[0])
    if ordinal<6:
        return compose(anchor,asset=G["assets"][ordinal])
    if 28<=ordinal<38:
        return compose(anchor,profile=G["profiles"][ordinal-27])
    rng = random.Random(digest([seed,fold,ordinal]))

    def checks(family,context):
        pool = _confirmations(family,context)
        chosen = []
        for _ in range(rng.randint(0,G["max_confirm"])):
            key = rng.choice(pool)
            chosen.append(key)
            pool.remove(key)
            if key in ("macd","slope"):
                pool = [k for k in pool if k not in ("macd","slope")]
        return chosen

    if parent is not None:
        validate_rule(parent)
        allowed = {k:list(G[v]) for k,v in DOMAINS.items()}
        allowed["trigger"] = G["families"][parent["family"]]
        allowed["horizon"] = G["horizons"][str(parent["step"])]
        key = rng.choice([*allowed,"confirm"])
        if key=="confirm":
            return compose(parent,confirm=checks(parent["family"],parent["context"]))
        value = rng.choice([v for v in allowed[key] if v!=parent[key]])
        confirm = parent["confirm"]
        if key=="context" and value=="active":
            confirm = [c for c in confirm if c!="volume"]
        return compose(parent,confirm=confirm,**{key:value})

    i = ordinal-6-(10 if ordinal>=38 else 0)
    turn,j = divmod(i,len(G["families"]))
    # Tras el primer lote, las mutaciones pueden ocupar todos los ordinales impares.
    family = list(G["families"])[(j+(turn%2 if ordinal>=38 else 0))%len(G["families"])]
    asset_index = i+(turn//2 if ordinal>=38 else turn)
    # Rotar el reloj tras recorrer activos y lados evita fijar un símbolo a una frecuencia.
    step = steps[(asset_index+turn//36)%len(steps)]
    context = rng.choice(G["context"])
    return compose(dict(family=family,step=step,horizon=rng.choice(G["horizons"][str(step)]),
                        side=G["sides"][(i+(turn//12 if ordinal>=38 else turn))%3],asset=G["assets"][asset_index%6],
                        context=context,confirm=checks(family,context),trigger=rng.choice(G["families"][family]),
                        model=rng.choice(list(G["models"])),profile=G["profiles"][i%len(G["profiles"])],
                        threshold=rng.choice(G["thresholds_bp"]),exit=rng.choice(G["exits"]),
                        meta=rng.choice(G["meta"])))


def controls(rule):
    validate_rule(rule)
    variants = dict(generalist=dict(asset="all"),both=dict(side="both"),
                    context=dict(context="any"),trigger=dict(trigger="now"))
    for name in rule["confirm"]:
        variants["without_"+name] = dict(confirm=[c for c in rule["confirm"] if c!=name])
    variants.update(model=dict(model="rule"),meta=dict(meta="single"),margin=dict(profile="flat1"))
    variants["simple"] = baseline(step=rule["step"]) | {k:rule[k] for k in ("horizon","profile","exit")}
    result = {}
    for name,changes in variants.items():
        other = compose(rule,**changes)
        if other!=rule and other not in result.values():
            result[name] = other
    return result


def _predict(panel,rule,start,end,purge,warmup):
    step,h,model = rule["step"],rule["horizon"],rule["model"]
    key = step,h,model,start,end
    if key in panel.cache:
        pred,until = panel.cache[key]
        return pred,dict(fits=0,hits=1,misses=0,predictions=0,trained_until=until)
    x = panel.x[step]
    opens = panel.frames[step]["open"]
    train = np.arange(warmup,start-purge,max(1,ceil((start-purge-warmup)/G["training_bars"])))
    y = 10000*(opens[train+2+h]/opens[train+2]-1)

    def matrix(idx):
        return np.column_stack([x[k][idx].ravel() for k in G["columns"]])

    model_spec = dict(model=model,level=G["models"][model])
    raw = _fit(model_spec,matrix(train),y.ravel(),matrix(slice(start,end)),{})
    if not np.isfinite(raw).all():
        raise ValueError("Pronóstico no finito.")
    pred = raw.round(8).reshape(-1,len(ASSETS))
    until = int(train[-1])+2+h
    panel.cache[key] = pred,until
    return pred,dict(fits=1,hits=0,misses=1,predictions=pred.size,trained_until=until)


def _setup(x,c,family):
    if family=="ema":
        return direction(x["ema8"]>x["ema21"],x["ema8"]<x["ema21"])
    if family=="rsi":
        return direction(x["rsi"]<30,x["rsi"]>70)
    if family=="vwap":
        return direction(c<x["vwap"],c>x["vwap"])
    if family=="flow":
        return direction((x["flow"]>.1)&(x["basis"]<0),(x["flow"]<-.1)&(x["basis"]>0))
    return x[family]


def _context(panel,step,start,end,name,side):
    if name=="any":
        return True
    slow = G["context_minutes"][str(step)]
    x = panel.x[slow]
    i = (np.arange(start,end)+1)*step//slow-1
    if name=="market":
        return x["roc"][i,:1]*side>0
    if name=="active":
        return x["relative"][i]>=1.2
    if name=="volatile":
        return x["volatile"][i]
    spread = x["ema8"][i]-x["ema21"][i]
    if name=="range":
        return abs(spread)<.5*x["atr"][i]
    return (spread*side>0)&(abs(spread)>=.5*x["atr"][i])


def _combine(a,b):
    return np.where(a*b<0,0.,np.where(abs(b)>abs(a),b,a))


def signals(panel,rule,start,stop):
    validate_rule(rule)
    step,h,model = rule["step"],rule["horizon"],rule["model"]
    frame = panel.frames[step]
    warmup = G["warmup_hours"]*60//step
    purge = G["purge_hours"]*60//step
    end = stop-purge
    if not warmup+purge<start<end or stop>len(frame["close"]):
        raise ValueError("Partición insuficiente para ASD-05.")
    family,trigger = rule["family"],rule["trigger"]
    history = G["setup_life"]-1
    x = {k:v[start-history:end] for k,v in panel.x[step].items()}
    setup = _setup(x,frame["close"][start-history:end],family)
    side = setup[history:]
    funnel = dict(setup=int(np.count_nonzero(side)))
    if trigger=="retest":
        side = x[family+"_retest"][history:]
    elif trigger!="now":
        for k in range(1,history+1):
            side = np.where(side==0,setup[history-k:len(setup)-k],side)
        side = side*(side*x[trigger][history:]>0)
    funnel["trigger"] = int(np.count_nonzero(side))
    allowed = {"both":0,"long":1,"short":-1}[rule["side"]]
    if allowed:
        side = side*(side==allowed)
    if rule["asset"]!="all":
        side = side*(np.arange(len(ASSETS))==ASSETS.index(rule["asset"]))
    funnel["side"] = int(np.count_nonzero(side))
    side = side*_context(panel,step,start,end,rule["context"],side)
    funnel["context"] = int(np.count_nonzero(side))
    for name in rule["confirm"]:
        key = {"volume":"relative","macd":"histogram"}.get(name,name)
        a = x[key][history:]
        side = side*((a>=1.2) if name=="volume" else (a-(50 if name=="rsi" else 0))*side>0)
    funnel["confirm"] = int(np.count_nonzero(side))
    size = 10000*sqrt(h)*frame["atr"][start:end]/frame["close"][start:end]
    info = dict(fits=0,hits=0,misses=0,predictions=0,trained_until=None)
    gross = size
    if model!="rule":
        raw,info = _predict(panel,rule,start,end,purge,warmup)
        gross = raw*side
        side = side*(gross>0)
    funnel["model"] = int(np.count_nonzero(side))
    cost = G["costs_bp"][str(step)]
    net = gross-cost
    primary = np.where(net>rule["threshold"],net*side,0.)
    funnel["costs"] = int(np.count_nonzero(primary))
    opportunities = side!=0
    if rule["meta"]=="pair":
        alt = x["cross"][history:]
        if allowed:
            alt = alt*(alt==allowed)
        alt = alt*_context(panel,step,start,end,"trend",alt)
        opportunities |= alt!=0
        secondary = np.where(size-cost>rule["threshold"],(size-cost)*alt,0.)
        funnel["secondary"] = int(np.count_nonzero(secondary))
        funnel["opposed"] = int(np.count_nonzero(primary*secondary<0))
        primary = _combine(primary,secondary)
    funnel["selected"] = int(np.count_nonzero(primary))
    info.update(opportunities=int(opportunities.sum()),funnel=funnel)
    return np.pad(primary,((0,purge),(0,0))),frame["atr"][start:stop],info


SETUPS = dict(ema="EMA8 por encima de EMA21",rsi="RSI14 inferior a 30 (Short superior a 70)",
              vwap="cierre bajo el VWAP de 20 barras",donchian="cierre sobre los 20 máximos anteriores",
              pullback="EMA8 mayor que EMA21 con cierre bajo EMA8",
              sweep="perforación del mínimo confirmado y cierre por encima",
              breakout="BOS por cruce del cierre sobre el máximo confirmado",
              fvg="mínimo superior en al menos 5 pb al máximo de hace dos barras y cuerpo intermedio positivo",
              block="BOS con cuerpo alcista de al menos un ATR14 tras una barra bajista que define la zona",
              reversion="cierre bajo la banda de SMA20 menos dos desviaciones",
              expansion="ruptura Donchian de 20 barras tras un ancho relativo de Bollinger inferior a su media de 20",
              flow="compras agresivas por encima del 55 % y cierre bajo la marca")
TRIGGERS = dict(now="ese cierre",cross="cruce de EMA8 y EMA21",roc="retorno de seis barras alineado",
                reclaim="recuperación del VWAP diario UTC",choch="BOS opuesto al último quiebre",
                bos="ruptura del swing confirmado",retest="primera visita válida con recuperación en seis barras")
CONFIRM = dict(discount="descuento o prima del rango",equal="pivotes iguales a 5 pb",
               macd="histograma MACD 12/26/9",rsi="RSI14 frente a 50",slope="pendiente SMA20",
               volume="actividad relativa de al menos 1,2")
CONTEXT = dict(any="sin filtro",trend="EMA8 y EMA21 separadas al menos medio ATR14 en sentido favorable",
               range="EMA8 y EMA21 separadas menos de medio ATR14",market="retorno de BTC a seis barras alineado",
               active=CONFIRM["volume"],volatile="volatilidad de 20 barras sobre su media de 20")


def describe(rule):
    validate_rule(rule)
    side = dict(both="Long y Short",long="Long",short="Short")[rule["side"]]
    asset = "Cinco contratos" if rule["asset"]=="all" else rule["asset"]
    scope = (" Se combina con cruces EMA8/21 de los cinco contratos en tendencia. "
             "Conflictos opuestos se anulan y prevalece la señal coincidente más fuerte."
             if rule["meta"]=="pair" else "")
    confirms = ", ".join(CONFIRM[k] for k in rule["confirm"]) or "ninguna"
    step,trigger,model = str(rule["step"]),rule["trigger"],rule["model"]
    delay = " en la misma barra o las dos siguientes" if trigger not in ("now","retest") else ""
    predictor = ("Escala supuesta de ATR14 por raíz del horizonte" if model=="rule"
                 else f"Pronóstico alineado de {model} ({G['models'][model]}), ajustado en el prefijo purgado")
    margin = RECIPE["margin"]
    mode,lev,gross,cap = margin["profiles"][rule["profile"]]
    exit_rule = ("solo por tiempo o riesgo" if rule["exit"]=="time" else
                 f"stop a {margin['distance_atr'][rule['exit']]} ATR14 como mínimo, piso 5 pb y objetivo al doble")
    return (f"{asset} · {side} · {step} min. Contexto de {G['context_minutes'][step]} min, {CONTEXT[rule['context']]}. "
            f"Patrón alcista de referencia, {SETUPS[rule['family']]}. Se invierte para Short. "
            f"Disparador en {TRIGGERS[trigger]}{delay}. Confirmaciones alineadas, {confirms}. "
            f"{predictor}. Se exige superar {G['costs_bp'][step]+rule['threshold']} pb brutos.{scope} "
            f"Entrada en la apertura i+2 tras cerrar i. Salida en hasta {rule['horizon']} barras, {exit_rule}. "
            f"Margen {'aislado' if mode=='isolated' else 'cruzado'} {lev}×. "
            f"Tope {gross/10000:g}× conjunto y {cap/10000:g}× por contrato, riesgo 25 pb por operación.")
