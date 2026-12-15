"""Ejemplo SVG reproducible. Las marcas horizontales son precios de referencia."""
from html import escape


def chart(path, title, market, points, trade):
    bars = market.candles
    buy, sell = trade.entry, trade.exit
    start = bars[0].timestamp
    a = (buy.executed_at-start)//market.interval
    b = (sell.executed_at-start)//market.interval
    left, right = max(0, a-26), min(len(bars), b+7)
    step = 980/(right-left)
    low = min(buy.protection.stop, sell.fill.price, *(c.low for c in bars[left:right]))
    high = max(buy.target, buy.fill.price, *(c.high for c in bars[left:right]))
    context = [p.daily.value for p in points[left:right] if p.daily.value is not None]
    prior = points[a-2].structure if a >= 2 else points[a-1].structure
    if prior.low or prior.high:
        context.append(min((v for v in (prior.low, prior.high) if v),
                           key=lambda v: abs(v-buy.fill.price)))
    low, high = min([low, *context]), max([high, *context])
    pad = (high-low)/10
    low, high = low-pad, high+pad
    ink, gray, green, red, blue, gold = "#162a40", "#536678", "#087f68", "#cb424e", "#315bd4", "#a96609"

    def x(i):
        return 42+(i-left+.5)*step

    def y(price):
        return 508-366*float((price-low)/(high-low))

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1250" height="650" viewBox="0 0 1250 650">',
           '<rect width="1250" height="650" fill="#f8fafc"/>',
           '<g font-family="Segoe UI, sans-serif" font-size="14">']

    def label(u, v, text, color=ink, size=14, weight=400):
        svg.append(f'<text x="{u:.1f}" y="{v:.1f}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}">{escape(str(text))}</text>')

    def line(u, v, w, z, color, dash="none", width=1.4):
        svg.append(f'<path d="M{u:.1f} {v:.1f} L{w:.1f} {z:.1f}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    label(42, 38, f"{title}   /   15 min   ·   {buy.executed_at:%Y-%m-%d %H:%M} UTC", ink, 23, 650)
    label(1035, 40, f"{trade.r_multiple:+.3f} R", green if trade.net_pnl>0 else red, 25, 700)
    label(42, 72, "VWAP diario", blue, 15, 600)
    label(190, 72, "Pivotes activos 1H", gold, 15, 600)
    label(390, 72, f"Señal al cierre {buy.signal_at:%H:%M}    /    Entrada #{buy.id}    /    Salida #{sell.id}", gray)
    label(42, 109, "S", blue, 15, 700)
    label(63, 109, "Señal", gray)
    label(147, 109, "E   Entrada", green)
    label(265, 109, "X   Salida", red)
    label(405, 109, f"Evento 1H en señal · {points[a-1].structure.event or 'sin ruptura'}", gray)
    for k in range(6):
        price = low+(high-low)*k/5
        line(42, y(price), 1022, y(price), "#dce4ec", width=1)
        label(1036, y(price)+4, f"{price:,.3f}", gray, 13)
    line(x(a-1), 142, x(a-1), 508, blue, "3 4")
    for i in range(left, right):
        bar, p = bars[i], points[i]
        if (i-left) % max(1, (right-left+7)//8) == 0:
            label(x(i)-30, 533, f"{bar.timestamp:%d/%m %H:%M}", gray, 12)
        for price in (p.structure.high, p.structure.low):
            if price and low <= price <= high:
                line(x(i)-step/2, y(price), x(i)+step/2, y(price), gold, "4 3")
        color = green if bar.close >= bar.open else red
        line(x(i), y(bar.high), x(i), y(bar.low), color)
        line(x(i), y(bar.open), x(i), max(y(bar.open)+1, y(bar.close)) if bar.close <= bar.open
             else y(bar.close), color, width=min(13, step*.55))
        if i > left and bar.timestamp.date() == bars[i-1].timestamp.date():
            prev, cur = points[i-1].daily.value, p.daily.value
            if prev and cur and low <= min(prev, cur) and max(prev, cur) <= high:
                line(x(i-1), y(prev), x(i), y(cur), blue, width=2.4)
    for price, color, tag in ((buy.target, green, "TP"), (buy.protection.stop, red, "SL")):
        line(x(a)-step/2, y(price), 1022, y(price), color, "6 4", 2)
        label(1150, y(price)+(0 if tag == "TP" else 12), tag, color, 15, 700)
    for i, price, tag, color, offset in ((a-1, bars[a-1].high, "S", blue, -14),
                                         (a, buy.fill.price, "E", green, 0),
                                         (b, sell.fill.price, "X", red, 0)):
        u = x(i) + (10 if a == b and tag == "X" else -10 if a == b and tag == "E" else 0)
        v = y(price)+offset
        svg.append(f'<circle cx="{u:.1f}" cy="{v:.1f}" r="10" fill="{color}"/>')
        label(u-4, v+4, tag, "white", 12, 700)
    label(42, 575, f"Entrada  {buy.fill.price:,.4f}       Stop  {buy.protection.stop:,.4f}       "
          f"Objetivo  {buy.target:,.4f}       Salida  {sell.fill.price:,.4f}", ink, 17, 600)
    reason = "ambigua · stop primero" if sell.ambiguous else sell.reason
    when = "vela de" if sell.intrabar else "apertura de"
    label(42, 612, f"{reason}   /   {when} {sell.executed_at:%H:%M} UTC     ·     "
          f"1R = {buy.risk:,.2f} USDT     ·     Neto {trade.net_pnl:+,.2f} USDT", gray, 16)
    svg.append("</g></svg>")
    path.write_text("\n".join(svg)+"\n", encoding="utf-8", newline="\n")
