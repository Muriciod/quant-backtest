"""Sólo texto y contratos. El acceso externo exige aislamiento y consentimiento verificables."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

from ..config import canonical
from . import indicators, rules, templates

PROFILES = dict(local=0, economy=5, balanced=12, deep=25, custom=25)
CLI_OPTIONS = ("--json", "--output-schema", "--output-last-message", "--ephemeral", "--ignore-user-config",
               "--sandbox", "--skip-git-repo-check")
BLOCK = ("shell_tool", "unified_exec", "browser_use", "browser_use_external", "in_app_browser",
         "plugins", "apps", "hooks", "computer_use", "code_mode_host", "multi_agent", "multi_agent_v2",
         "view_image", "tool_suggest", "sleep_tool", "skill_search", "remote_plugin", "image_generation",
         "skill_mcp_dependency_install")
SCHEMA = dict(type="object", additionalProperties=False, required=["review", "missing", "strategies"],
              properties=dict(review=dict(type="string"), missing=dict(type="array", items=dict(type="string")),
                              strategies=dict(type="array", items=dict(type="string"))))
LIMIT = 65536


def executable():
    if os.name != "nt":
        return shutil.which("codex")
    from ctypes import windll
    npm = Path(os.environ.get("APPDATA", ""))/"npm/node_modules/@openai/codex/node_modules/@openai"
    official = npm/"codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe"
    cwd = Path.cwd().resolve()
    candidates = (Path(p.strip('"'))/"codex.exe" for p in os.environ.get("PATH", "").split(os.pathsep))
    for path in (official, *candidates):
        if (not path.is_absolute() or path.anchor.startswith("\\\\") or ".." in path.parts
                or path.parent == cwd or windll.kernel32.GetDriveTypeW(path.anchor) != 3):
            continue
        try:
            # Comprobar cada directorio antes de atravesar una posible unión hacia la red.
            if any(p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT for p in reversed(path.parents)):
                continue
            info = path.lstat()
            if (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and path.resolve() == path):
                return str(path)
        except (OSError, RuntimeError, ValueError):
            continue
    return None


def invoke(args, folder, timeout=10, prompt=None, isolated=False):
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "HOME", "PATH",
        "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PROGRAMFILES"}}
    if isolated:
        env["CODEX_HOME"] = folder
    return subprocess.run(args, cwd=folder, env=env, timeout=timeout, input=prompt, capture_output=True,
                          encoding="utf8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def switches():
    return ["-c", 'web_search="disabled"', "-c", 'approval_policy="never"', "-c", "project_doc_max_bytes=0",
            "-c", 'forced_login_method="chatgpt"', "-c", 'sandbox_mode="read-only"',
            *[arg for flag in BLOCK for arg in ("--disable", flag)]]


def probe():
    binary = executable()
    info = dict(installed=bool(binary), binary=binary, version="", auth="sin verificar", flags={},
                isolated=False, ready=False, reason="No se encontró Codex CLI.", tools=[])
    if not binary:
        return info
    try:
        with tempfile.TemporaryDirectory() as folder:
            def inspect(*args, isolated=False):
                result = invoke([binary, *args], folder, isolated=isolated)
                return result.stdout+" "+result.stderr if result.returncode == 0 else ""
            version = inspect("--version").strip()
            info["version"] = version if re.fullmatch(r"codex-cli [\w.+-]+", version) else "desconocida"
            main = inspect("--help")
            script = inspect("exec", "--help")
            auth = inspect("login", "status").lower()
            info["auth"] = ("ChatGPT" if "logged in using chatgpt" in auth else
                            "incompatible" if auth else "sin sesión")
            info["flags"] = {k: k in script for k in CLI_OPTIONS}
            info["compatible"] = bool("exec" in main and "read-only" in script and all(info["flags"].values()))
            preview = inspect("debug", "prompt-input", *switches(), "Verificación local", isolated=True)
            info["tools"] = [k for k in ("exec_command", "apply_patch", "spawn_agent", "mcp_resources", "view_image")
                             if k in preview]
            # Una vista previa vacía o sin nombres conocidos tampoco acredita prohibición de herramientas.
            info["isolated"] = bool(preview.strip() == "[]" and not info["tools"] and re.search(r"(?m)^\s+--no-tools\s", script))
            info["ready"] = info["isolated"] and info["auth"] == "ChatGPT" and info["compatible"]
            info["reason"] = ("Requiere consentimiento para usar la suscripción." if info["ready"] else
                              "La CLI no acredita aislamiento sin herramientas. Se continúa localmente."
                              if not info["isolated"] else "Falta sesión ChatGPT o compatibilidad de la CLI.")
    except (OSError, subprocess.TimeoutExpired):
        info["reason"] = "No se pudo comprobar la CLI dentro del plazo."
    return info


def compress(rows, remaining, limit, idea=""):
    if any(r.get("phase") != "inner" for r in rows):
        raise ValueError("Solo se admiten resúmenes interiores.")
    if type(idea) is not str or len(idea) > 1600 or re.search(r"202[56]|sk-|@\w+\.|[A-Za-z]:[\\/]", idea):
        raise ValueError("Quitá fechas reservadas y datos personales del texto.")
    rows = [r | dict(control="regla y control"+(" · "+r["control"] if r["control"] else ""))
            if r.get("candidate") and r.get("is_control") else r for r in rows]
    ordered = sorted(rows, key=lambda r: r["score"], reverse=True)
    aggregate = dict(trials=len(rows), positive=sum(r["rate"] > 0 for r in rows),
                     reasons=Counter(x for r in rows for x in r["reasons"]), controls=sum(bool(r["control"]) for r in rows))
    sample = templates.make("flow_activity", "day", 15)
    packet = dict(task="Proponé hasta cinco hipótesis distintas y refutables de perpetuos. Revisá evidencia interior, "
                  "costos, incertidumbre, descartes y controles. Usá únicamente el JSON provisto, sin herramientas, "
                  "comandos, archivos, red ni subagentes. No ejecutes operaciones. Devolvé review, missing y strategies "
                  "como lista de cadenas JSON del contrato del ejemplo. Si falta información en una idea humana, "
                  "enumerala en missing y dejá strategies vacío. Separá hipótesis de hechos. Solo exploración.",
                  schema=SCHEMA, example=sample, indicators=sorted(indicators.UNITS), periods=indicators.PERIODS,
                  operators=sorted(rules._KEYS), ideas=idea, budget=remaining, summary=aggregate,
                  units="Fracciones de capital inicial. Poca muestra, posible sobreajuste. Solo validación interior.",
                  columns="id familia paso dirección modelo neto estrés DD cierres IC motivo control", samples=[])
    seen = set()
    for row in ordered[:4]+ordered[-3:]+[r for r in rows if r["control"]][-3:]+rows[-2:]:
        if row["ordinal"] in seen:
            continue
        seen.add(row["ordinal"])
        packet["samples"].append([row[k] for k in ("ordinal", "family", "step", "direction", "model", "rate",
             "stress", "drawdown", "count", "interval", "reasons", "control")])
        if len(canonical(packet).encode()) > limit:
            packet["samples"].pop()
    text = canonical(packet)
    if len(text.encode()) > limit or rows and not packet["samples"]:
        raise ValueError("Presupuesto de contexto insuficiente.")
    return text


def response(text):
    def unique(items):
        if len(items) != len(dict(items)):
            raise ValueError("Propiedad duplicada.")
        return dict(items)
    if type(text) is not str or len(text.encode()) > LIMIT:
        raise ValueError("Exceso de respuesta.")
    try:
        value = json.loads(text, object_pairs_hook=unique)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Respuesta JSON inválida.") from exc
    if (type(value) is not dict or set(value) != set(SCHEMA["required"])
            or type(value["missing"]) is not list or len(value["missing"]) > 20
            or type(value["strategies"]) is not list or len(value["strategies"]) > 5
            or any(type(s) is not str or len(s) > 2500 for s in [value["review"], *value["missing"]])
            or value["missing"] and value["strategies"]):
        raise ValueError("Propuesta de IA incompatible.")
    return value | dict(strategies=[rules.loads(s) | dict(origin="codex") for s in value["strategies"]])


def request(text, model, consent, timeout=90):
    if consent is not True:
        raise ValueError("Protección estricta activa.")
    if type(model) is not str or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}", model) or len(text.encode()) > LIMIT:
        raise ValueError("Modelo o contexto inválido.")
    info = probe()
    if not info["ready"]:
        raise ValueError(info["reason"])
    with tempfile.TemporaryDirectory() as folder:
        schema = Path(folder)/"contract.json"
        output = Path(folder)/"result.json"
        schema.write_text(canonical(SCHEMA), encoding="utf8")
        args = [info["binary"], "exec", "--no-tools", "--ignore-user-config", "--skip-git-repo-check",
                "--ephemeral", "--json", "--sandbox", "read-only", "--output-schema", str(schema),
                "--output-last-message", str(output), "--model", model, *switches(), "-"]
        result = invoke(args, folder, timeout, text)
        if result.returncode:
            reason = (result.stderr+" "+result.stdout).lower()
            if any(token in reason for token in ("quota", "usage_limit", "rate limit", "429", "credits")):
                raise ValueError("Cuota agotada.")
            raise ValueError("La CLI no completó la solicitud.")
        usage = {}
        for raw in result.stdout.splitlines():
            event = json.loads(raw)
            if (not isinstance(event, dict) or type(event.get("usage", {})) is not dict
                    or type(event.get("item", {})) is not dict):
                raise ValueError("Telemetría inválida.")
            if event.get("type") == "turn.completed":
                usage = {k: v for k, v in event.get("usage", {}).items() if k in
                         ("input_tokens", "cached_input_tokens", "output_tokens") and type(v) is int and v >= 0}
            if event.get("type") in ("item.started", "item.completed") and event.get("item", {}).get("type") not in (
                    "agent_message", "reasoning"):
                raise ValueError("Actividad de herramientas no admitida.")
        if output.is_symlink() or not output.is_file() or output.stat().st_size > LIMIT:
            raise ValueError("Salida ausente o excesiva.")
        return response(output.read_text("utf8")), usage
