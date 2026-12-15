"""Pruebas nativas solo sobre ventanas visibles del proceso que inició QA."""
import ctypes
from ctypes import wintypes as win
from pathlib import Path
import time

user = ctypes.windll.user32


def _owned(pid, parent=None):
    result = []

    @ctypes.WINFUNCTYPE(win.BOOL, win.HWND, win.LPARAM)
    def visit(handle, _):
        h = win.HWND(handle)
        owner = win.DWORD()
        user.GetWindowThreadProcessId(h, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(h):
            name = ctypes.create_unicode_buffer(128)
            user.GetClassNameW(h, name, 128)
            result.append((handle, name.value, user.GetDlgCtrlID(h)))
        return True

    if parent:
        user.EnumChildWindows(win.HWND(parent), visit, 0)
    else:
        user.EnumWindows(visit, 0)
    return result


def resize(p):
    handle = next(h for h, name, _ in _owned(p.host_pid) if name.startswith("WindowsForms"))
    window = win.HWND(handle)
    user.ShowWindow(window, 9)
    user.SetWindowPos(window, 0, 20, 20, 1060, 660, 0x14)
    p.wait_for_function("innerWidth < 1061 && innerHeight < 661")
    assert not user.IsZoomed(window)
    user.ShowWindow(window, 3)
    assert user.IsZoomed(window)
    p.wait_for_function("innerWidth > 1060")
    print("Ventana restaurada, redimensionada y maximizada", flush=True)


def select_folder(p, key, path=None):
    """Aceptar una ruta de prueba o cancelar. Nunca envía pulsaciones a otra aplicación."""
    selector = f"[data-do=chooseFolder][data-value={key}]"
    p.click(selector)
    start = time.monotonic()
    while time.monotonic()-start < 6:
        dialog = next((h for h, cls, _ in _owned(p.host_pid) if cls == "#32770"), None)
        if dialog:
            controls = _owned(p.host_pid, dialog)
            edits = [h for h, cls, i in controls if cls == "Edit" and i == 1152]
            buttons = [h for h, cls, i in controls if cls == "Button" and i == 1]
            if len(edits) == len(buttons) == 1:
                break
        time.sleep(.1)
    else:
        raise AssertionError("No abrió el selector de carpetas.")
    if path is None:
        user.PostMessageW(win.HWND(dialog), 0x10, 0, 0)
    else:
        assert Path(path).is_dir()
        user.SendMessageW(win.HWND(edits[0]), 0x000C, 0, ctypes.c_wchar_p(str(path)))
        time.sleep(.15)
        for _ in range(2):
            if buttons[0] not in {h for h, _, _ in _owned(p.host_pid, dialog)}:
                break
            user.PostMessageW(win.HWND(buttons[0]), 0x00F5, 0, 0)
            time.sleep(.75)
    p.wait_for_selector(selector + ":enabled", timeout=9000)
