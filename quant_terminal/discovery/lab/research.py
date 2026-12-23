"""ASD-07. Generación por lotes con memoria de evidencias exclusivamente interiores."""
from collections import Counter
from copy import deepcopy
from itertools import chain, islice, product

from . import mechanisms as m, plan, rules

WIDTH = 8
PATIENCE = 32


def weights(c):
    """Preferencia por propuesta principal. El sobrante de Scalping se reasigna antes del inicio."""
    available = {k:c["weights"][k] for k in ("swing","day","scalp") if k in c["styles"] and c["weights"][k]}
    if "scalp" not in available and available:
        target = "swing" if "swing" in available else "day"
        available[target] += c["weights"]["scalp"]
    return {k:100*v/sum(available.values()) for k,v in available.items()}


def _structure(job, change):
    rule = deepcopy(job["rule"])
    family = rule["id"]
    for label,sign in (("long",1),("short",-1)):
        side = rule[label]
        same, other = ("gt","lt") if sign==1 else ("lt","gt")
        if change == "mecanismo":
            if family == "persistence":
                side["trigger"] = m._then(m._test("close", other, "open"), m._test("close", same, "open"))
            elif family == "residual":
                side["trigger"]["left"] = "basket_residual"
            else:
                shock = side["trigger"]["first"]["first"]["args"][0]
                shock.update(op=same, right=1.5*sign)
        else:
            pulse = m._test("roc:6", same, 0)
            active = m._test("count_relative:20", "gt", 1.2)
            quiet = dict(op="not", arg=m._test("vol_pct:50", "gt", 80))
            extra = {"actividad o impulso":m._group("or", active, pulse), "sin extremos":quiet,
                     "impulso y actividad":m._group("and", pulse, active),
                     "primero actividad":m._then(active,pulse),
                     "contexto diario":m._test("roc:3"+("@1440" if rule["step"]<1440 else ""),same,0)}[change]
            old = side["confirm"]
            side["confirm"] = m._group("and", old, extra) if old else extra
    rule["version"] += 1
    why = {"persistence":"Recuperación después de un retroceso",
           "residual":"Cambiar BTC por cesta sin el activo",
           "recovery":"Contrastar continuación tras estabilizarse"}[family] if change=="mecanismo" else change
    return job | dict(rule=rule,why=why)


def seeds(c, style):
    anchors = [m.anchor(c,f,style,step) for step in c["steps"] if step in rules.STEPS[style]
               for f in m.CATALOG if f!="residual" or set(c["assets"])-{"BTC"}]
    changes = (None, "actividad o impulso", "sin extremos", "mecanismo", "impulso y actividad",
               "primero actividad", "contexto diario")
    # Cubrir los mecanismos antes de ampliar universos. Una corrida corta también debe probar ML y horizontes.
    yield from anchors
    early = set()
    for i,change in enumerate(changes[1:]):
        item = _structure(anchors[i%len(anchors)],change)
        early.add(plan.key(item))
        yield item
    for i,model in enumerate(k for k in c["models"] if k!="rule"):
        job = anchors[i%len(anchors)]
        if model=="ridge" and style=="swing":
            job = next((j for j in anchors if j["rule"]["step"]==1440),job)
        yield job | dict(model=model, parent=plan.key(job), why="Calidad incremental del filtro · "+model)
    for i,hours in enumerate(m.HOURS.get(style,())):
        job = anchors[i%len(anchors)]
        r = job["rule"]
        hold = hours*60//r["step"]
        if hold!=r["hold"]:
            item = job | dict(rule=r | dict(hold=hold),why=f"Horizonte de {hours} horas")
            early.add(plan.key(item))
            yield item
    for i,side in enumerate(c["directions"]):
        job = anchors[i%len(anchors)]
        r = job["rule"]
        if len(r["assets"])>1 or r["direction"]!=side:
            item = job | dict(rule=r | dict(assets=r["assets"][:1],direction=side),why="Especialidad por contrato y lado")
            early.add(plan.key(item))
            yield item
    for change in changes[1:]:
        for job in anchors:
            item = _structure(job,change)
            if plan.key(item) not in early:
                yield item
    for job in anchors:
        rule = job["rule"]
        scopes = [rule["assets"]]+([[k] for k in rule["assets"]] if len(rule["assets"])>1 else [])
        sides = [rule["direction"]]+(c["directions"] if rule["direction"]=="both" else [])
        for assets, direction in product(scopes,sides):
            if assets == rule["assets"] and direction == rule["direction"]:
                continue
            for change in (None, "mecanismo", "primero actividad"):
                base = _structure(job, change) if change else job
                item = base | dict(rule=base["rule"] | dict(assets=assets, direction=direction),
                                   why="Especialidad por contrato y lado · "+base["why"])
                if plan.key(item) not in early:
                    yield item
    for hours in m.HOURS.get(style, ()):
        for job in anchors:
            r = job["rule"]
            hold = hours*60//r["step"]
            if hold == r["hold"]:
                continue
            for change in changes:
                parent = _structure(job,change) if change else job
                item = parent | dict(rule=parent["rule"] | dict(hold=hold), why=f"Horizonte de {hours} horas · "+parent["why"])
                if plan.key(item) not in early:
                    yield item


def mutations(c, job, row):
    """Se diagnostica antes de elegir el primer contraste. Nunca se cambia el riesgo para rescatar pérdidas."""
    rule = job["rule"]
    reason = next(iter(row["edge"]["causes"]), "diversidad")
    parent = plan.key(job)
    common = dict(parent=parent, control="", generation=job.get("generation",0)+1)
    def adapt(text, **changes):
        return job | changes | common | dict(why=reason+" · "+text)
    if reason == "A":
        yield adapt("La dirección bruta falla. Exigir tendencia previa alineada", regime="aligned")
    elif reason in ("B","G"):
        yield adapt("Probar menor rotación tras fricción", rule=rule | dict(cooldown=rule["hold"]))
    elif reason in ("C","D"):
        yield adapt("Comprobar dependencia de la transición de estado", regime="changed")
    elif reason == "E":
        yield adapt("Contrastar una salida por etapas con la misma entrada", rule=rule | dict(partial=True))
    for regime in ("changed","aligned","flat","high","normal","low","up","down"):
        if regime != job["regime"]:
            yield adapt("Comparar estado previo y abstención · "+regime, regime=regime)
    for model in c["models"]:
        if model != "rule":
            yield adapt("Filtrar con predicciones purgadas frente a la misma regla · "+model, model=model)
    for variant, change in (("salida escalonada",dict(partial=True,breakeven=True)),
                            ("protección de tendencia",dict(trailing=True)),
                            ("protección al recuperar un R",dict(breakeven=True))):
        yield adapt(variant, rule=rule | change)
    if job.get("generation",0) == 0:
        for modifier in ("sin extremos","actividad o impulso","primero actividad"):
            if modifier not in job["why"]:
                yield adapt("Recombinar con "+modifier, rule=_structure(job,modifier)["rule"])
    for hours in m.HOURS.get(rule["style"], ()):
        hold = hours*60//rule["step"]
        if hold != rule["hold"]:
            yield adapt(f"Separar persistencia y rotación en {hours} horas",rule=rule | dict(hold=hold))


def sensitivity(job):
    r = job["rule"]
    if r["stop"]=="atr" and .1 <= r["atr_mult"]*.9 and r["atr_mult"]*1.1 <= 10:
        for factor in (.9, 1.1):
            yield job | dict(rule=r | dict(atr_mult=round(r["atr_mult"]*factor, 4)),
                why="Sensibilidad de distancia, sin recalibración", parent=plan.key(job), control=f"ATR × {factor}")


def contrasts(c, job):
    yield from m.controls(job)
    if job.get("generation") or job["rule"]["origin"]!="local":
        return
    rule = job["rule"]
    # Los controles de cartera y margen se comparan una vez en cada ancla generalista.
    if job["why"] != rule["rationale"]:
        return
    parent = plan.key(job)
    def money(label, **profile):
        return job | dict(profile=job["profile"] | profile, control=label, parent=parent, why="Contraste de capital")
    if len(rule["assets"])>1:
        yield money("cartera equiponderada", allocation="equal")
        yield money("cartera por riesgo", allocation="inverse")
    for leverage,margin in product(c["leverages"],c["margins"]):
        x = money("margen y exposición", leverage=leverage, margin=margin)
        if plan.key(x)!=parent:
            yield x
        if c["variable"] and leverage>1:
            yield money("margen y exposición", leverage=leverage, margin=margin, variable=True)
    for control in plan.controls(job):
        if control["variant"]!="base":
            yield control


class Memory:
    """La barrera de lote es el único punto de adaptación y de cambio de agenda."""

    def __init__(self, c):
        self.c, self.weights = c, weights(c)
        self.index = self.dry = 0
        self.used, self.fresh, self.progress = Counter(), Counter(), Counter()
        self.streams, self.pool, self.best = {}, {}, {}
        self.active = set()
        self.improved = False
        self.pending = False

    @property
    def stagnant(self):
        return self.dry >= PATIENCE

    def observe(self, row, job):
        if row["phase"] != "inner":
            raise ValueError("La memoria rechaza datos exteriores.")
        if not row["candidate"] or not row["count"] or not row.get("edge"):
            return
        family = row["family"]
        if row["signature"] not in self.active or row["score"] > self.best.get(family, -float("inf")):
            self.improved = True
        self.best[family] = max(self.best.get(family,row["score"]),row["score"])
        self.active.add(row["signature"])
        if (family not in m.CATALOG or job["rule"]["origin"]!="local" or job.get("generation",0)>=2
                or job["model"]!="rule" or job["regime"]!="any" or job["variant"]!="base"):
            return
        group = self.pool.setdefault((row["style"],row["step"],family), {})
        key = row["signals"]
        rank = (-row["score"],row["ordinal"])
        if key not in group or rank < group[key][0]:
            group[key] = rank, row, job
            if len(group)>6:
                del group[max(group,key=lambda k:group[k][0])]

    def complete(self):
        self.dry = 0 if self.improved else self.dry+1
        self.improved = self.pending = False

    def restore(self, state):
        self.index = state["index"]
        self.used = Counter(state["used"])
        self.fresh = Counter(state["fresh"])
        self.progress.update({i:n for i,n in state["changes"]})
        self.streams.clear()
        self.pending = True

    def _adaptive(self, style, changes):
        parents = [value for k,group in self.pool.items() if k[0]==style for value in group.values()]
        for _,row,job in sorted(parents,key=lambda x:(self.progress[x[1]["ordinal"]],x[0])):
            n = row["ordinal"]
            used = self.progress[n]
            if used >= 100:
                continue
            variant = next(islice(mutations(self.c,job,row),used,None),None)
            delta = 1 if variant else 100-used
            self.progress[n] += delta
            changes[n] += delta
            if variant:
                return variant

    def _new(self, style):
        if style not in self.streams:
            self.streams[style] = islice(seeds(self.c, style), self.fresh[style], None)
        item = next(self.streams[style],None)
        if item:
            self.fresh[style] += 1
        return item

    def batch(self):
        if self.stagnant or self.c["specific"] and self.index:
            return [], {}
        proposals, changes = [], Counter()
        if self.index == 0:
            proposals.extend(plan.basic(self.c,rule,"Regla del editor") for rule in self.c["rules"])
        options = {} if self.c["specific"] else self.weights.copy()
        while options and len(proposals) < WIDTH:
            style = min(options, key=lambda s: self.used[s]/options[s])
            item = self._adaptive(style,changes) if self.index and len(proposals)%2 else None
            item = item or self._new(style) or self._adaptive(style,changes)
            if not item:
                del options[style]
                continue
            proposals.append(item)
            self.used[style] += 1
        if not proposals:
            return [], {}
        self.index += 1
        self.pending = True
        state = dict(index=self.index, used=dict(self.used), fresh=dict(self.fresh), changes=list(changes.items()))
        return proposals + list(chain.from_iterable(contrasts(self.c,j) for j in proposals)), state


def qualify(rows, jobs):
    """La selección usa solo comparaciones realizadas sobre el interior."""
    if any(r["phase"]!="inner" for r in rows):
        raise ValueError("Selección posterior al cierre.")
    known = {r["identity"]:r for r in rows}
    decisions = []
    for r in rows:
        if not r["candidate"] or not r["eligible"]:
            decisions.append(r)
            continue
        job = jobs[r["ordinal"]]
        checks = [known.get(plan.key(j)) for j in sensitivity(job)]
        reasons = []
        if job["rule"]["stop"]=="atr":
            if len(checks)!=2 or not all(checks):
                reasons.append("falta contraste")
            elif not any(x["rate"]>0 for x in checks):
                reasons.append("sensibilidad insuficiente")
        increment = None
        if job["model"]!="rule":
            simple = known.get(plan.key(job | dict(model="rule")))
            if not simple:
                reasons.append("falta contraste")
            else:
                increment = r["rate"]-simple["rate"]
                if increment<=0:
                    reasons.append("sin mejora frente a la regla")
        edge = r["edge"] | dict(ml_delta=increment, sensitivity=[x["rate"] if x else None for x in checks])
        if "sensibilidad insuficiente" in reasons:
            edge["causes"] = edge["causes"]+["F"]
        decisions.append(r | dict(eligible=not reasons,reasons=list(dict.fromkeys(reasons)),edge=edge))
    return decisions
