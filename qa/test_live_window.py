"""Integración visual offline. Ejecutar desde la raíz con python -m qa.test_live_window."""
from pathlib import Path
from tempfile import TemporaryDirectory

from research.live_store import verify
from .window import launch


def start(p):
    p.click("nav [data-go=live]")
    p.click("#preview")
    p.click("[data-do=startLive]")
    p.wait_for_function("document.querySelector('#liveStatus')?.innerText.includes('Prueba sintética')")
    p.wait_for_function("document.querySelector('#liveAssets')?.innerText.includes('Libro sincronizado')")
    assert "99,99" in p.locator("#liveAssets").inner_text()


def check():
    with TemporaryDirectory(prefix="quant-terminal-prueba-") as directory:
        with launch(directory, fixture=True) as p:
            start(p)
            p.wait_for_function("document.querySelector('#liveErrors')?.innerText.includes('Interrupción de prueba')")
            assert "Sin sincronización" in p.locator("#liveStatus").inner_text()
            assert "99,99" not in p.locator("#liveAssets section").first.inner_text()
            p.click("#stopDemo")
            p.wait_for_function("document.querySelector('#liveStatus')?.innerText.includes('Finalizado')")
            assert "99,99" not in p.locator("#liveAssets").inner_text()
            start(p)  # cerrar la ventana mientras se recibe una segunda secuencia de prueba
        sessions = list((Path(directory) / "QuantTerminal-demo").iterdir())
        assert len(sessions) == 2
        for session in sessions:
            result = verify(session)
            print(result["counts"]["end"], "cierres", result["unfinished"], "sin terminar")
            assert result["unfinished"] == result["sequence_errors"] == 0
            assert result["counts"]["end"] == 2
            assert not list(session.rglob("*.part"))
    print("Inicio, pérdida de sincronía, parada y cierre sin red verificados.")


if __name__ == "__main__":
    check()
