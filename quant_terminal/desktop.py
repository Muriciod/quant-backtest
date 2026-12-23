"""Ventana Windows. Todo el documento se entrega en memoria, sin servidor web."""
from base64 import b64encode
import os
from pathlib import Path
from secrets import token_urlsafe
import sys
from threading import Thread


def page(root):
    ui = root / "quant_terminal" / "ui"

    def bundle(extension):
        return "\n".join(f.read_text(encoding="utf8") for f in sorted(ui.glob("*." + extension)))

    return ((ui / "index.html").read_text(encoding="utf8")
            .replace("@MARK@", (ui / "mark.svg").read_text(encoding="utf8"))
            .replace("@STYLES@", bundle("css")).replace("@CODE@", bundle("js"))
            .replace("@NONCE@", token_urlsafe(24)))


def navigation(sender, args, html=None):
    # NavigateToString anuncia el propio documento como una URL de datos en WebView2.
    uri = str(args.Uri)
    if uri == "about:blank":
        return
    if not html or uri != "data:text/html;charset=utf-8;base64," + b64encode(html.encode()).decode():
        args.Cancel = True


def _protect(window):
    browser = window.native.webview
    browser.NavigationStarting += lambda sender, args: navigation(sender, args, window.html)
    browser.AllowExternalDrop = False


def night_exit(app,payload,study="night"):
    if type(payload) is not dict or payload.keys()!={"id","mode"} or payload["mode"] not in ("continue","pause","cancel"):
        raise ValueError("Elegí cómo cerrar la investigación.")
    if study not in ("cal","multi","alpha","night"):
        raise ValueError("Investigación desconocida.")
    owner = getattr(app,study)
    active = owner.request("status",{})
    if not active.get("id") or active["id"]!=payload["id"]:
        raise ValueError("Cambió la campaña activa. Volvé a comprobar su estado.")
    if payload["mode"]!="continue":
        owner.request(payload["mode"],dict(id=active["id"]))
    return active["id"]


def closing_study(app,study):
    """Evitar cargar diarios finalizados enteros en el hilo de cierre de Windows."""
    from contextlib import closing
    import json
    import sqlite3
    from .discovery.journal import ids, _check_files
    from .discovery.status import INACTIVE

    root = app.discovery.root/("diagnosis" if study=="cal" else study)
    try:
        for sid in ids(root):
            path = root/(sid+".sqlite3")
            _check_files(path)
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=.2)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                last = db.execute("SELECT event FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            if not last or json.loads(last[0])["kind"] not in INACTIVE:
                break
        else:
            return None
    except (sqlite3.Error,ValueError,OSError,KeyError,TypeError,RecursionError):
        pass
    return app.call(study+"_status",{}).get("data",{}).get("id")


def run(terminal=None):
    from quant_terminal.service import Terminal
    import webview

    root = Path(__file__).resolve().parents[1]
    app_dir = Path(os.environ["LOCALAPPDATA"]) / "QuantTerminal"
    webview.settings["ALLOW_FILE_URLS"] = False
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False
    webview.settings["ALLOW_DOWNLOADS"] = False
    window = webview.create_window(
        "Quant Terminal", html=page(root), background_color="#101418",
        width=1280, height=760, min_size=(760, 480), maximized=True, text_select=True,
    )

    def choose(key):
        folders = window.create_file_dialog(webview.FileDialog.FOLDER, allow_multiple=False)
        return Path(folders[0]) if folders else None

    app = terminal or Terminal(root, app_dir / "preferences.json", choose=choose)
    approved = None
    exit_ready = None

    def request(action, payload):
        nonlocal approved
        if action=="night_minimize" and payload=={}:
            window.minimize()
            return dict(ok=True,data=True)
        if action in ("night_exit","alpha_exit","multi_exit","cal_exit"):
            try:
                approved = night_exit(app,payload,action.split("_")[0])
            except (ValueError,OSError):
                return dict(ok=False,error="Revisá la campaña activa antes de cerrar.")
            Thread(target=window.destroy,daemon=True).start()
            return dict(ok=True,data=True)
        return app.call(action, payload)

    def closing():
        nonlocal approved, exit_ready
        if exit_ready is not None:
            return exit_ready
        for study in ("cal","multi","alpha","night"):
            current = closing_study(app,study)
            if current and current!=approved:
                # FormClosing bloquea el hilo de WebView2. Mostrar las opciones al devolver el control.
                Thread(target=window.run_js,args=(f"nightCloseDialog('{study}')",),daemon=True).start()
                return False
        approved = None
        lab_active = getattr(app, "_lab", None) and app.lab.active
        if lab_active and not window.create_confirmation_dialog(
                "Guardar y cerrar Research Lab",
                "¿Querés guardar y salir? La búsqueda se pausará. Si hay un lote exterior o un informe en curso, "
                "la ventana esperará a que termine. Para continuar, cancelá el cierre y minimizá la ventana."):
            return False
        if app.discovery.active and not window.create_confirmation_dialog(
                "Pausar la investigación y salir",
                "¿Querés guardar los ensayos en curso y cerrar Quant Terminal? "
                "Podrás reanudar la investigación desde el historial de Discovery Lab."):
            return False
        if app.agent.active and not window.create_confirmation_dialog(
                "Detener el agente y salir",
                "¿Querés detener la demostración y cerrar Quant Terminal? Se cancelarán las entradas "
                "pendientes y se intentará cerrar cada posición virtual al último precio válido con "
                "costos. Las que no tengan liquidez quedarán congeladas en el diario."):
            return False
        if lab_active:
            # Devolver el control a WebView2 mientras se guarda un lote exterior o se verifica el ZIP.
            exit_ready = False
            def finish():
                nonlocal exit_ready
                try:
                    app.close()
                except Exception:
                    exit_ready = None
                    raise
                exit_ready = True
                window.destroy()
            Thread(target=finish, daemon=False).start()
            return False
        app.close()

    window.expose(request)
    window.events.before_show += _protect
    window.events.closing += closing
    try:
        webview.start(gui="edgechromium", debug=False, http_server=False, private_mode=True,
                      icon=str(root / "quant_terminal" / "icon.ico"))
    finally:
        app.close()


def main():
    import ctypes
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full") as k:
            if winreg.QueryValueEx(k, "Release")[0] < 394802:
                raise OSError
        for hive, prefix in ((winreg.HKEY_LOCAL_MACHINE, "WOW6432Node\\"), (winreg.HKEY_CURRENT_USER, "")):
            key = rf"SOFTWARE\{prefix}Microsoft\EdgeUpdate\Clients\{{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}}"
            try:
                with winreg.OpenKey(hive, key) as k:
                    if winreg.QueryValueEx(k, "pv")[0] not in ("", "0.0.0.0"):
                        break
            except OSError:
                continue
        else:
            raise OSError
    except OSError:
        ctypes.windll.user32.MessageBoxW(None, "Se necesita Microsoft Edge WebView2 Runtime y .NET Framework "
                                         "4.6.2 o posterior. Consultá la guía de instalación.",
                                         "Quant Terminal", 48)
        return 1
    try:
        run()
    except Exception as error:
        if not getattr(sys, "frozen", False):
            raise
        import traceback
        detail = type(error).__name__
        try:
            output = Path(os.environ["LOCALAPPDATA"]) / "QuantTerminal" / "inicio.log"
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(traceback.format_exc(), encoding="utf8")
            detail += r" · %LOCALAPPDATA%\QuantTerminal\inicio.log"
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, "No se pudo abrir la aplicación. Extraé la carpeta completa "
                                         "y comprobá los requisitos de la guía.\n\n" + detail, "Quant Terminal", 16)
        return 1
    return 0
