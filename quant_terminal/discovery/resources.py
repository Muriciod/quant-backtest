"""Límites compartidos por la ventana y el coordinador. Unidades de disco y RAM en MiB."""
import shutil

import psutil

MIB = 2**20
RESERVE = 512
PROFILES = {"saving": 1, "balanced": 2, "intensive": 4, "custom": 2}


def hardware(root):
    ram = psutil.virtual_memory()
    logical = psutil.cpu_count() or 1
    physical = psutil.cpu_count(logical=False) or max(1, logical//2)
    drive = next(p for p in (root, *root.parents) if p.exists())
    return dict(logical=logical, physical=physical, ram=ram.total//MIB, available=ram.available//MIB,
                free=shutil.disk_usage(drive).free//MIB)


def capacity(hw):
    return max(1, min(8, hw["physical"], hw["logical"]//2))


def preset(profile, hw):
    usable = min(hw["ram"]//2, hw["available"]-RESERVE)
    count = min(PROFILES[profile], capacity(hw), max(1, usable//512))
    return dict(profile=profile, workers=count, threads=1, seconds=1800,
                ram=min(1024*count, max(512, usable)), storage=256)


def budget(values, hw, historical=False):
    if type(values) is not dict or type(values.get("profile", "")) is not str:
        raise ValueError("Perfil inválido.")
    profile = values.get("profile", "balanced")
    if profile not in PROFILES:
        raise ValueError("Perfil desconocido.")
    defaults = preset(profile, hw)
    allowed = defaults.keys() if profile == "custom" else {"profile", "seconds", "storage"}
    if values.keys() - allowed or any(type(v) is not int for k, v in values.items() if k != "profile"):
        raise ValueError("Parámetros de recursos no permitidos.")
    b = defaults | values
    if (b["workers"] < 1 or not 1 <= b["threads"] <= 4 or b["workers"]*b["threads"] > capacity(hw)
            or not 10 <= b["seconds"] <= (1800 if historical else 7200)
            or not 8 <= b["storage"] <= (256 if historical else 1024)
            or not b["workers"]*512 <= b["ram"] <= min(16384, hw["ram"]//2)):
        raise ValueError("Revisá los límites de procesos, hilos, duración, memoria y almacenamiento.")
    check_available(b, hw)
    return b


def check_available(b, hw):
    if b["ram"]+RESERVE > hw["available"] or b["storage"]+RESERVE > hw["free"]:
        raise ValueError("Falta memoria o espacio en disco para mantener la reserva de seguridad.")
