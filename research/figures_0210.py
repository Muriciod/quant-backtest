"""Gráficos de CML-01 desde el resumen publicado, sin originales."""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd


def render(folder):
    data = pd.read_csv(folder/"evaluation_summary.csv", dtype={"period": str})
    rows = data.set_index(["symbol", "period"])
    symbols = data.symbol.unique()
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 840" width="1120" height="840">',
             '<title>CML-01 · Correlación, precisión y economía a una hora</title>',
             '<rect width="1120" height="840" fill="#eff4f6"/>',
             '<g font-family="Segoe UI,Arial,sans-serif" fill="#173345">']

    def label(x, y, value, size=16, weight=400, anchor="start", color="#173345"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}" fill="{color}">{escape(value)}</text>')

    def chart(index, title, unit, pair, digits=2):
        parts.append(f'<g transform="translate({24+index%2*544} {102+index//2*345})">'
                     '<rect width="528" height="330" rx="12" fill="white"/>')
        label(20, 34, title, 21, 650)
        label(20, 58, unit, 15, color="#536977")
        values = [[rows.at[(s, p), field] for s in symbols] for _, p, field in pair]
        low, high = min(0, *map(min, values)), max(0, *map(max, values))
        scale = 310/(high-low or 1)
        zero = 98-low*scale
        parts.append(f'<path d="M{zero:.2f} 100v218" stroke="#92a8b3"/>')
        for i, s in enumerate(symbols):
            label(20, 128+43*i, s.removesuffix("USDT").capitalize() if s == "panel"
                  else s.removesuffix("USDT"), 16, 650 if s == "panel" else 400)
        for j, (name, _, _) in enumerate(pair):
            color = ("#146381", "#ad4426")[j]
            label(98+j*195, 86, name, 15, 650, color=color)
            for i, v in enumerate(values[j]):
                y = 114+43*i+18*j
                end = zero+v*scale
                parts.append(f'<rect x="{min(zero,end):.2f}" y="{y-5}" width="{abs(v)*scale:.2f}" '
                             f'height="10" rx="2" fill="{color}"/>')
                label(504, y+5, f"{v:.{digits}f}".replace(".", ",").replace("-", "−"),
                      15, 600, "end", color)
        parts.append("</g>")

    label(24, 42, "CML-01   /   ¿Anticipó BTC el movimiento de la hora siguiente?", 28, 700)
    label(24, 75, "Perpetuos USDT   ·   Evaluación de 2024   ·   2.243 eventos comunes   ·   S1 y S2 indican semestres", 18)
    chart(0, "Correlación con BTC", "Pearson en los eventos seleccionados",
          [("Misma hora", "2024", "simultaneous"), ("Hora siguiente", "2024", "lagged")], 4)
    chart(1, "Mejora de precisión al incluir BTC", "MSE del control menos MSE ampliado, en pb²",
          [("S1", "S1", "gain"), ("S2", "S2", "gain")])
    chart(2, "Retorno neto por semestre", "Escenario base, en pb por evento",
          [("S1", "S1", "base"), ("S2", "S2", "base")])
    chart(3, "Costo de ejecución y resultado", "Retorno neto de 2024, en pb por evento",
          [("Base", "2024", "base"), ("Adverso", "2024", "stress")])
    label(24, 819, "Panel equiponderado por evento. El signo positivo de la mejora indica menor error. Resultados exploratorios.", 16)
    return "\n".join([*parts, "</g></svg>"]) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    svg = render(args.folder)
    with args.output.open("x", encoding="utf-8", newline="\n") as file:
        file.write(svg)
