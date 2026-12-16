"""Solo QA desde fuentes. La aplicación portable no incluye este transporte sintético."""
import asyncio
from pathlib import Path

from quant_terminal.desktop import run
from quant_terminal.monitor import Monitor
from quant_terminal.service import Terminal
from research import live


def blocked(*args, **kwargs):
    raise AssertionError("La prueba visual del monitor prohíbe la red.")


async def local_get(self, symbol, kind):
    t = live.now()
    if kind == "time":
        return live.measurement(t-200, t, t-100, 200)
    if kind == "openInterest":
        return dict(symbol=symbol, time=t//1000, openInterest="20")
    raise AssertionError("Petición inesperada en el monitor de QA.")


async def stream(collector, asset, route):
    asset.online.add(route)
    if route == "market":
        for seq in range(340):
            stamp = live.now()//1000
            collector.consume(asset, route, dict(e="aggTrade", s=asset.symbol, E=stamp, a=seq,
                                                  p="100.01", q="0.25", m=seq % 3 == 0))
            collector.consume(asset, route, dict(e="markPriceUpdate", s=asset.symbol, E=stamp,
                                                  p="100.00", r=".0001"))
            await asyncio.sleep(.2)
        return
    event = dict(e="depthUpdate", s=asset.symbol, E=live.now()//1000, U=9, u=11,
                 pu=8, b=[["99.99", "3"]], a=[])
    collector.consume(asset, route, event)
    collector.consume(asset, route, dict(lastUpdateId=10, E=live.now()//1000,
                       bids=[["99.99", "1"], ["99", "1"]], asks=[["100.01", "1"], ["101", "1"]]), True)
    for seq in range(12, 340):
        await asyncio.sleep(.2)
        # La secuencia y la recepción continúan. Solo BTC arrastra 8 s de demora en origen.
        lag_ms = 8000 if asset.symbol == "BTCUSDT" and seq >= 38 else 0
        collector.consume(asset, route, event | dict(E=live.now()//1000-lag_ms, U=seq, u=seq, pu=seq-1))
        if seq == 60 and asset.symbol == "BTCUSDT":
            collector.disconnected(asset, route, ValueError("Interrupción de prueba"))
            asset.online.remove(route)
            asset.sync = live.Sync()
            await asyncio.Event().wait()


class Synthetic(Monitor):
    def status(self):
        state = super().status()
        state["message"] = "Prueba sintética sin red · " + state["message"]
        return state


if __name__ == "__main__":
    live.connect = live.urlopen = blocked
    live.Collector.stream = stream
    live.Rest.get = local_get
    app = Terminal(Path(__file__).resolve().parents[1], Path.cwd() / "qa.json", monitor=Synthetic())
    app.defaults["storage"] = Path.cwd()
    app.prefs = app.prefs | {"welcomed": True}
    run(app)
