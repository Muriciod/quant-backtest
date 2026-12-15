"""Visor de solo lectura para el último estado. No expone el directorio."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from research.pilot_0170 import panel
from research.live_book import WIDTHS


def handler(path):
    script = Path(__file__).with_name("live_panel.js").read_text(encoding="utf8")
    html = panel({s: [] for s in WIDTHS}, widths=WIDTHS, live_script=script)
    html = html.replace("Liquidez histórica","Liquidez en vivo").replace("0.17.0","0.20.0")
    html = html.replace("Tardis.dev","Binance · aggTrade").replace("desde medianoche","desde la sincronización del flujo")
    html = html.replace("1 jun 2024 &nbsp; · &nbsp; 00:00–00:10 UTC","Esperando captura")
    html = html.replace("00:00:01","").replace("00:10:00","").replace("Sesión completa","Ventana local")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.send_error(403)
            if self.path == "/":
                body, kind = html.encode(), "text/html"
            elif self.path == "/state" and path.is_file():
                body, kind = path.read_bytes(), "application/json"
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type",kind+"; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    return Handler


def serve(path):
    with ThreadingHTTPServer(("127.0.0.1",8765),handler(path)) as server:
        print("Panel local http://127.0.0.1:8765/ · Ctrl+C para cerrar")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
