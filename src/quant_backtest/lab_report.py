"""Tablas y gráficos descriptivos de una matriz completa."""

from collections import defaultdict
import csv
import json
from statistics import median
from xml.sax.saxutils import escape

from .reporting import _write_json


LABELS = {
    "cash": "Efectivo", "full": "B&H pleno", "ema_crossover": "EMA", "donchian": "Donchian",
    "bollinger": "Bollinger", "rsi": "RSI", "macd": "MACD", "momentum": "Momentum",
}
COLORS = ("#64748b", "#17243b", "#1571cf", "#d85a00", "#00836f", "#9333b9", "#b91c42", "#8c6d10")


def _flatten(row):
    flat = {k: v for k, v in row.items() if not isinstance(v, dict)}
    flat["parameters"] = json.dumps(row["parameters"], default=str, sort_keys=True)
    for control in ("cash", "full", "matched"):
        for metric in ("net_return", "max_drawdown", "mean_weight", "market_exposure", "total_costs", "order_notional"):
            flat[f"{control}_{metric}"] = row[control][metric]
    return flat


def _pct(value):
    if value is None:
        return "s/d"
    return f"{value:.2%}".replace(".", ",")


def _med(rows, key="net_return"):
    values = [r[key] for r in rows if r[key] is not None]
    return median(values) if values else None


def _by_dimension(rows, field):
    groups = defaultdict(list)
    for row in rows:
        groups[row[field]].append(row)
    return {name: _med(group) for name, group in groups.items()}


def assess(rows):
    valid = [r for r in rows if r["phase"] == "validation"]
    assets = _by_dimension(valid, "symbol")
    intervals = _by_dimension(valid, "interval")
    normal = _med([r for r in valid if not r["sustained_uptrend"]])
    concentration = _med(valid, "top3_share")
    enough = sum(not r["insufficient_sample"] for r in valid)
    if _med(valid) <= 0 and _med(valid, "excess_matched") <= 0:
        decision = "Descarte provisional"
    elif (enough >= 0.75 * len(valid) and _med(valid, "excess_matched") > 0
          and _med(valid, "stress_return") > 0 and _med(valid, "max_drawdown") <= 0.25
          and concentration is not None and concentration <= 0.50
          and len(assets) >= 2 and len(intervals) >= 2 and min(assets.values()) > 0
          and min(intervals.values()) > 0 and normal is not None and normal > 0):
        decision = "Revisar"
    else:
        decision = "Inconclusa"
    return decision, enough, valid


def _report(rows, environment):
    groups = defaultdict(list)
    for row in rows:
        if row["scenario"] == "base":
            groups[row["strategy"]].append(row)
    lines = [
        "# Laboratorio cuantitativo · " + environment["quant_backtest"], "",
        f"Se registraron {len(rows)} experimentos, incluidos {sum(r['net_return'] < 0 for r in rows)} con pérdida. "
        "Cada ventana arranca en efectivo y con indicadores vacíos. Las fechas finales son exclusivas en UTC.",
        "", "## Validación interna", "",
        "Medianas por configuración con el mismo peso por celda. El exceso se calcula primero por celda, "
        "en puntos porcentuales frente a la compra pasiva con igual peso invertido medio. "
        "La última columna de conteo indica cuántas celdas base alcanzan 30 cierres.", "",
        "| Estrategia | Base | Estrés | Exceso (pp) | DD máximo | 3 mejores / ganancias | ≥30 cierres | Decisión |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for name, group in groups.items():
        decision, enough, valid = assess(group)
        excess = _pct(_med(valid, "excess_matched")).rstrip("%")
        lines.append(f"| {LABELS[name]} | {_pct(_med(valid))} | {_pct(_med(valid, 'stress_return'))} | "
                     f"{excess} | {_pct(_med(valid, 'max_drawdown'))} | {_pct(_med(valid, 'top3_share'))} | "
                     f"{enough}/{len(valid)} | {decision} |")
    lines.extend(["", "El descarte exige medianas no positivas de retorno base y exceso. La revisión exige "
                  "75 % de celdas con muestra suficiente, exceso y estrés positivos, drawdown ≤25 %, concentración "
                  "≤50 % y medianas positivas en cada activo, frecuencia y fuera del alza sostenida. "
                  "Los demás casos quedan inconclusos. Son filtros exploratorios.", "",
                  "## Operaciones y sensibilidad en validación", "",
                  "Los conteos de ventaja y pérdidas usan las mismas combinaciones de activo, temporalidad y ventana. "
                  "La concentración alta significa que las tres mejores operaciones aportaron más de la mitad "
                  "de las ganancias positivas realizadas.", "",
                  "| Estrategia | Supera B&H equivalente en base | Pierde en estrés | Concentración alta en base | "
                  "Mediana de cierres en base |",
                  "|---|---:|---:|---:|---:|"])
    for name, group in groups.items():
        valid = [r for r in group if r["phase"] == "validation"]
        wins = sum(r["excess_matched"] > 0 for r in valid)
        losses = sum(r["stress_return"] < 0 for r in valid)
        shares = [r["top3_share"] for r in valid if r["top3_share"] is not None]
        high = f"{sum(v > 0.5 for v in shares)}/{len(shares)}" if shares else "s/d"
        lines.append(f"| {LABELS[name]} | {wins}/{len(valid)} | {losses}/{len(valid)} | {high} | "
                     f"{_med(valid, 'total_trades'):g} |")
    affected = [r for r in rows if r["rejected_orders"]]
    lines.extend(["", f"En la matriz completa hubo {sum(r['rejected_orders'] for r in affected)} rechazos "
                  f"en {len(affected)} experimentos. El nominal fijo puede superar el efectivo tras sufrir pérdidas. "
                  "Las señales posteriores pueden volver a intentarlo. Esto limita la exposición y afecta la "
                  "comparación entre costos. El registro de órdenes incluye cada motivo.", "",
                  "## Riesgo y comparaciones pasivas", "",
                  "Medianas de validación base. El peso mide la fracción invertida del equity. El tiempo mide "
                  "la fracción de velas con posición. El efectivo tiene rendimiento y drawdown cero.", "",
                  "| Estrategia | Peso | Tiempo | B&H equivalente | DD equivalente | B&H pleno | DD pleno | Costos USDT |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"])
    for name, group in groups.items():
        valid = [r for r in group if r["phase"] == "validation"]
        controls = [_pct(_med([r[key] for r in valid], metric)) for key in ("matched", "full")
                    for metric in ("net_return", "max_drawdown")]
        lines.append(f"| {LABELS[name]} | {_pct(_med(valid, 'mean_weight'))} | {_pct(_med(valid, 'market_exposure'))} | "
                     + " | ".join(controls) + f" | {_med(valid, 'total_costs'):.2f} |")
    for title, field in (("Activo", "symbol"), ("Temporalidad", "interval"), ("Inicio UTC", "start"),
                         ("Alza sostenida", "sustained_uptrend")):
        categories = list(dict.fromkeys(row[field] for row in rows))
        labels = [{True: "Sí", False: "No"}.get(v, str(v)) for v in categories]
        lines.extend(["", f"## {title} · retorno mediano base", "",
                      "| Estrategia | " + " | ".join(labels) + " |", "|---|" + "---:|" * len(categories)])
        for name, group in groups.items():
            values = _by_dimension(group, field)
            lines.append(f"| {LABELS[name]} | " + " | ".join(_pct(values.get(v)) for v in categories) + " |")
    lines.extend(["", "## Períodos y sensibilidad", "",
                  "| Fase | Inicio UTC | Fin UTC | Activo | Intervalo | Retorno activo | Alza sostenida |",
                  "|---|---|---|---|---|---:|---|"])
    for r in next(iter(groups.values())):
        phase = "Desarrollo" if r["phase"] == "development" else "Validación"
        lines.append(f"| {phase} | {r['start']} | {r['end']} | {r['symbol']} | {r['interval']} | "
                     f"{_pct(r['underlying_return'])} | {'Sí' if r['sustained_uptrend'] else 'No'} |")
    lines.extend(["", "Los desgloses por activo, temporalidad, inicio y régimen incluyen las dos fases. "
                  "Se identifica alza sostenida con subida de al menos 20 % y dos tercios de meses positivos "
                  "en la ventana, incluidos meses parciales. La etiqueta se calcula a posteriori.", "",
                  "## Alcance estadístico", "",
                  "La exposición equivalente se estima a posteriori y solo sirve como comparación descriptiva. "
                  "La concentración ignora posiciones abiertas y se omite cuando faltan operaciones ganadoras. "
                  "Los costos son escenarios hipotéticos. El drawdown se mide al cierre. Las ventanas tienen "
                  "duraciones distintas y las medianas de retornos simples no constituyen una curva acumulada.", "",
                  "Los activos, las temporalidades y los escenarios comparten información. Los conteos de celdas "
                  "no son réplicas independientes. Los resultados previos ya cubren parte del historial. La selección "
                  "entre varias hipótesis y la escasez de regímenes limitan la inferencia. El año 2025 queda reservado. "
                  "La validación interna no demuestra una ventaja estadística ni rentabilidad futura.", "",
                  "[Equity](equity.svg) · [Drawdown](drawdown.svg) · [Tabla completa](comparison.csv) · "
                  "[Resultados y controles](results.json) · [Órdenes](orders.csv) · [Parámetros](plan.toml)", ""])
    return "\n".join(lines)


def _chart(panels, index):
    names = list(next(iter(panels.values())))
    title = ("Equity en USDT", "Drawdown en %")[index]
    height = 150 + 265 * ((len(panels) + 1) // 2)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="{height}" viewBox="0 0 1440 {height}">',
           f'<title>{title} | Escenario base</title>', '<rect width="100%" height="100%" fill="#f5f7fa"/>',
           '<g font-family="Segoe UI, sans-serif" fill="#17243b" font-size="14">',
           f'<text x="32" y="40" font-size="26" font-weight="bold">{title} · Escenario base</text>']
    note = ("Cierre diario en UTC", "Máxima caída observada en los cierres de cada día UTC")[index]
    svg.append(f'<text x="32" y="68">{note} · Cada panel reinicia el capital · Escala propia por panel</text>')
    for j, name in enumerate(names):
        x = 36 + 169 * j
        svg.append(f'<path d="M{x} 103h28" stroke="{COLORS[j]}" stroke-width="3"/>'
                   f'<text x="{x+35}" y="108">{escape(LABELS[name])}</text>')
    for pos, (key, series) in enumerate(panels.items()):
        start, end, phase, symbol, interval = key
        stage = "Desarrollo" if phase == "development" else "Validación interna"
        title = escape(f"{symbol}   ·   {interval}   ·   {stage}   ·   {start} a {end} excl.")
        svg.extend([f'<g transform="translate({20+710*(pos%2)} {130+265*(pos//2)})">',
                    '<rect width="690" height="250" rx="9" fill="white"/>',
                    f'<text x="20" y="30" font-size="16" font-weight="600">{title}</text>'])
        factor = 100 if index else 1
        low = min(min(s[index]) for s in series.values()) * factor
        high = max(max(s[index]) for s in series.values()) * factor
        if high == low:
            high += 1
        for i in range(5):
            y = 57 + i * 42
            value = high - (high - low) * i / 4
            svg.append(f'<path d="M85 {y}h585" stroke="#e1e8f0"/>'
                       f'<text x="75" y="{y+5}" text-anchor="end">{value:,.1f}</text>')
        for j, name in enumerate(names):
            values = series[name][index]
            points = " ".join(f"{85+585*i/(len(values)-1):.1f},{57+168*(high-factor*v)/(high-low):.2f}"
                              for i, v in enumerate(values))
            dash = ' stroke-dasharray="6 4"' if j < 2 else ""
            svg.append(f'<polyline fill="none" stroke="{COLORS[j]}" stroke-width="1.7"{dash} points="{points}">'
                       f'<title>{escape(LABELS[name])}</title></polyline>')
        svg.append('</g>')
    return "\n".join(svg + ["</g></svg>", ""])


def write_lab_reports(output, rows, curves, environment):
    flat = [_flatten(row) for row in rows]
    with (output / "comparison.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(flat[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(flat)
    encoded = json.dumps(rows, default=str, allow_nan=False)
    _write_json(output / "results.json", {"environment": environment, "experiments": json.loads(encoded)})
    for index, name in enumerate(("equity", "drawdown")):
        (output / f"{name}.svg").write_text(_chart(curves, index), encoding="utf-8", newline="\n")
    (output / "report.md").write_text(_report(rows, environment), encoding="utf-8", newline="\n")
