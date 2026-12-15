"""Extiende el visor de 0.14.0 sin modificar el artefacto histórico."""
import argparse
import json
from pathlib import Path

import pandas as pd

from research.panel_0140 import pack
from research.preflight_0150 import midnight


def label(r,result):
    if not r["near"]:
        return "Sin proximidad"
    if not r["extreme"]:
        return "Sin desequilibrio"
    if not r["confirmed"]:
        return "Sin confirmación"
    return result["example"].capitalize() if result and "example" in result else "Sin valoración"


def case_data(r,outcome):
    result = outcome if outcome and outcome["status"]=="ok" else None
    return r|dict(signal=outcome is not None,result=result,label=label(r,result))


def build(pre,out,dest):
    records = json.loads((pre/"selection.json").read_bytes())
    controls = [r for r in records if r["role"]=="neutral" and r["confirmed"]]
    returns = pd.read_csv(out/"returns.csv")
    cases = []
    for r in records:
        if r["role"]!="pressure":
            continue
        match = returns[(returns.day==r["day"])&(returns.symbol==r["symbol"])&
                        (returns.side==r["side"])&(returns.minute==r["minute"])]
        outcome = None if match.empty else json.loads(match.iloc[0].to_json())
        cases.append(case_data(r,outcome))
    cases.sort(key=lambda r:(not r["signal"],not r["near"],not r["extreme"],r["day"],r["minute"]))
    bars = pd.read_csv(pre/"features.csv").rename(columns={"index":"minute"}).assign(width=5)
    quotes = pd.read_csv(out/"quotes.csv")
    quotes["post_spread_bp"] = 20000*(quotes.best_ask_price-quotes.best_bid_price)/(
        quotes.best_ask_price+quotes.best_bid_price)
    quotes["delay_ms"] = quotes.event_time-quotes.target
    bars = bars.merge(quotes[["target","symbol","post_spread_bp","delay_ms"]],
                      left_on=["time","symbol"],right_on=["target","symbol"],how="left")
    levels = pd.read_csv(pre/"levels.csv.gz").groupby(["symbol","day"])
    sessions = {}
    for key,frame in bars.groupby(["symbol","day"]):
        if len(frame)!=288 or frame.time.min()!=midnight(key[1])+300000:
            raise ValueError("visor desalineado")
        sessions["/".join(key)] = pack(frame,levels.get_group(key))
    base = Path("research/panel_0140.html").read_text(encoding="utf8")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    def segment(left,right):
        return base[base.index(left):base.index(right,base.index(left))]
    plot = segment("function changeFrame()","$('asset').onchange=")
    plot = plot.replace("w=+$('width').value;","w=5;").replace("pos-40","pos-22")
    plot = plot.replace("center();draw();","""
 if(!levels.size)$('count').textContent='Fuera de la ventana de detalle';
 center();draw();""")
    plot = plot.replace("line(focus,12", "markers(x,line,text);line(focus,12")
    plot = plot.replace("curve('post_spread_bp',axis('Spread posterior · pb',['post_spread_bp'],488,51),gold);",
                        "dots(x,axis('Spread observado · pb',['post_spread_bp'],488,51),v,el=>svg+=el);")
    sections = dict(STYLE=segment("<style>","</style>")+"</style>",
        GRID=segment('<div class="summary"','<footer>'), HELPERS=segment("const $=","const list="),
        PLOT=plot, BUTTONS=segment("$('cursor').oninput","loadSession();"))
    for name,code in sections.items():
        template = template.replace("__"+name+"__",code)
    data = json.dumps(dict(cases=cases,controls=controls,sessions=sessions),separators=(",",":"),allow_nan=False)
    with dest.open("x",encoding="utf8",newline="\n") as f:
        f.write(template.replace("__DATA__",data))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("pre","out","dest"):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    build(args.pre,args.out,args.dest)
