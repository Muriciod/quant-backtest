"""Prueba de Observador con el transporte de QA bloqueado para red. Ejecutar solo desde fuentes."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from .agent import close, open_agent, request
from .review import go, inspect
from .window import launch, viewport


def verify(output):
    output.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="Observador QA ") as directory:
        with launch(directory, fixture=True) as p:
            viewport(p, 1366, 768)
            open_agent(p)
            p.select_option("#agentMode", "observer")
            p.click("#observerStart")
            p.click("[data-do=startLive]")
            p.wait_for_function("document.querySelector('#observerMessage')?.innerText.includes('Prueba sintética')")
            p.wait_for_function("document.querySelector('#qualityBTC')?.innerText==='Libro sincronizado'", timeout=4800)
            p.wait_for_function("!document.querySelector('#observeBTC')?.innerText.includes('—')", timeout=4300)
            assert "En vivo" in p.locator("#service").inner_text()
            assert "100,00" in p.locator("#observeBTC").inner_text()
            observed = request(p, "observe")["data"]
            sid = observed["session"]
            assert observed["rows"]["BTC"]["features"]["funding"]["value"] == .0001
            assert observed["rows"]["ETH"]["features"]["oi"]["value"] == 20
            assert observed["rows"]["LINK"]["quality"] == "unsupported"
            assert not p.locator("#agentAccount").count()
            assert request(p, "sessions")["data"] == []
            inspect(p, "observacion-sintetica", output)
            p.click("[data-do=agentFootprint][data-value=BTC]")
            assert "Compra agresora" in p.locator("dialog table").first.inner_text()
            assert "100,01" in p.locator("dialog table").first.inner_text()
            close(p)
            go(p, "live")
            assert request(p, "observe")["data"]["session"] == sid
            go(p, "agent")
            p.select_option("#agentMode", "observer")
            p.wait_for_function("document.querySelector('#qualityBTC')?.innerText==='Atrasado'")
            assert "100,00" not in p.locator("#observeBTC").inner_text()
            assert "Sin sincronía" in p.locator("#service").inner_text()
            assert "100,00" in p.locator("#observeETH").inner_text()
            inspect(p, "libro-atrasado", output)
            p.wait_for_function("document.querySelector('#qualityBTC')?.innerText==='Desincronizado'")
            assert "100,00" not in p.locator("#observeBTC").inner_text()
            inspect(p, "corte-de-libro", output)
            p.click("#observerStop")
            p.wait_for_function("document.querySelector('#observerState')?.innerText==='Finalizado'")
            assert request(p, "sessions")["data"] == []
            assert "100,00" not in p.locator("#observeETH").inner_text()
        assert len(list((Path(directory)/"QuantTerminal-demo").iterdir())) == 1
        assert not list(Path(directory).rglob("agent.sqlite3"))
    print("Un monitor, sin red, sin diario económico y con invalidación por activo.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    verify(parser.parse_args().output)
