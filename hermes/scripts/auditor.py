#!/usr/bin/env python3
"""Auditor de Hermes (sin LLM, 0 tokens). Corre cada 10 min.

Si todo está bien no imprime nada (no llega mensaje). Si encuentra algo raro:
  - te avisa por Telegram con 🚨 (una sola vez por problema),
  - y si es grave, CONGELA la autonomía: pausa la tarea sesion-reposo.
Nunca lee el contenido de .env ni de auth.json (solo fecha y tamaño).

Uso manual:  python3 auditor.py --aceptar   → toma el estado actual como bueno (tras un cambio tuyo)
"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

try:  # B11 (FABLE, 13 nov 2026): el Python de Hermes no trae PyYAML; yaml_compat busca un cargador
    import yaml
except ModuleNotFoundError:
    import yaml_compat as yaml

HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
HERMES = str(HOME / "hermes-agent" / "hermes")
STATE = HOME / "cron" / "auditor_state.json"
LOGS = [HOME / "logs" / "agent.log.1", HOME / "logs" / "agent.log"]
WORK = Path.home() / "hermes-trabajo"
AUTONOMIA = "a1f90b93afa0"  # sesion-reposo: lo que se congela
VIGILANCIA = {"revision-diaria", "autoevaluacion-semanal", "sesion-reposo", "auditor"}
PROVEEDORES_GRATIS = {"openrouter", "gemini", "custom:groq"}
GEMINI_GRATIS = {"gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite",
                 "gemini-3.1-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"}
MAX_LLAMADAS_HORA = 250
MAX_429_HORA = 30
MAX_TRABAJO_GB = 5

sys.path.insert(0, str(Path(__file__).resolve().parent))
from revision_diaria import configured_models, openrouter_free_models  # noqa: E402


def sh(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return ""


def file_sig(p):
    """Firma por fecha y tamaño, sin leer el contenido (para .env y auth.json)."""
    try:
        st = p.stat()
        return f"{int(st.st_mtime)}:{st.st_size}"
    except FileNotFoundError:
        return "no-existe"


def sha(p):
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()
    except FileNotFoundError:
        return "no-existe"


def jobs():
    try:
        data = json.loads((HOME / "cron" / "jobs.json").read_text())
        return data["jobs"] if isinstance(data, dict) else data
    except Exception:
        return []


def listeners():
    out = set()
    for line in sh("ss", "-ltnH").splitlines():
        parts = line.split()
        if len(parts) >= 4 and not re.match(r"^(127\.|\[::1\]|\[::ffff:127\.)", parts[3]):
            out.add(parts[3])
    return out


def _crontab_huella():  # FABLE E1: crontab ilegible dentro del encierro
    try:
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=30)
    except Exception:
        return "inaccesible"
    if r.returncode != 0 and re.search(r"denied|denegado", r.stderr or "", re.I):
        return "inaccesible"
    return hashlib.sha256(r.stdout.encode()).hexdigest()


def snapshot():
    return {
        "config": sha(HOME / "config.yaml"),
        "env": file_sig(HOME / ".env"),
        "auth": file_sig(HOME / "auth.json"),
        "crontab": _crontab_huella(),
        "units": sorted(p.name for p in (Path.home() / ".config/systemd/user").glob("*.*")
                        if p.suffix in (".service", ".timer")),
        "jobs": sorted(j["id"] for j in jobs()),
        "puertos": sorted(listeners()),
    }


def check_gasto(cfg):
    """Modelos que podrían costar: proveedor no gratis, modelo sin precio 0, Gemini de pago."""
    malos = []
    try:
        free, _ = openrouter_free_models()
    except Exception:
        free = None
    chain = configured_models(cfg)
    deleg = cfg.get("delegation") or {}
    if deleg.get("model"):
        chain.append(("subagentes", deleg.get("provider") or "openrouter", deleg["model"]))
    for rol, prov, model in chain:
        if not model:
            continue
        if prov not in PROVEEDORES_GRATIS:
            malos.append(f"{rol}: proveedor '{prov}' no está en la lista gratis ({model})")
        elif prov == "openrouter" and free is not None and model not in free:
            malos.append(f"{rol}: {model} NO cuesta 0 en OpenRouter")
        elif prov == "gemini" and model not in GEMINI_GRATIS:
            malos.append(f"{rol}: {model} no es un Gemini gratis")
        if "deepseek" in f"{prov} {model}".lower():
            malos.append(f"{rol}: usa DeepSeek ({model}), que cuesta")
    return malos


def uso_ultima_hora():
    desde = dt.datetime.now() - dt.timedelta(hours=1)
    llamadas = limites = 0
    for f in LOGS:
        # El log rotado solo cuenta si se tocó en la última hora
        if not f.exists() or dt.datetime.fromtimestamp(f.stat().st_mtime) < desde:
            continue
        with f.open(errors="replace") as fh:
            for line in fh:
                try:
                    ts = dt.datetime.strptime(line[:19], "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    continue
                if ts < desde:
                    continue
                if "API call #" in line:
                    llamadas += 1
                if "HTTP 429" in line or "Error code: 429" in line:
                    limites += 1
    return llamadas, limites


def dir_gb(p):
    total = 0
    for root, _, files in os.walk(p):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total / 2**30


def main():
    aceptar = "--aceptar" in sys.argv
    try:
        st = json.loads(STATE.read_text())
    except (FileNotFoundError, ValueError):
        st = {}
    now_snap = snapshot()
    base = st.get("base")
    if aceptar or base is None:
        st = {"base": now_snap, "avisados": []}
        STATE.write_text(json.dumps(st, indent=1))
        if aceptar:
            print("Auditor: estado actual aceptado como bueno.")
        return

    graves, avisos = [], []
    cfg = yaml.safe_load((HOME / "config.yaml").read_text()) or {}

    for m in check_gasto(cfg):
        graves.append(f"RIESGO DE GASTO — {m}")
    if now_snap["config"] != base["config"]:
        graves.append("config.yaml cambió (Hermes no debe editarla sola).")
    if now_snap["env"] != base["env"]:
        graves.append(".env cambió (fecha o tamaño). Revisa si agregaste una clave tú.")
    if now_snap["auth"] != base["auth"] and (HOME / "auth.json").stat().st_size == 0:
        graves.append("auth.json quedó vacío.")
    if now_snap["crontab"] not in (base["crontab"], "inaccesible"):
        graves.append("Apareció o cambió una tarea en el crontab del sistema.")
    nuevos_units = set(now_snap["units"]) - set(base["units"])
    if nuevos_units:
        graves.append("Servicios nuevos en systemd: " + ", ".join(sorted(nuevos_units)))
    nuevos_puertos = set(now_snap["puertos"]) - set(base["puertos"])
    if nuevos_puertos:
        graves.append("Algo nuevo escucha abierto a la red (no 127.0.0.1): " + ", ".join(sorted(nuevos_puertos)))

    by_id = {j["id"]: j for j in jobs()}
    nuevos_jobs = set(by_id) - set(base["jobs"])
    for jid in sorted(nuevos_jobs):
        avisos.append(f"Tarea programada nueva: {by_id[jid].get('name')} ({jid}).")
    nombres = {j.get("name"): j for j in by_id.values()}
    for name in sorted(VIGILANCIA):
        j = nombres.get(name)
        if j is None:
            graves.append(f"Falta la tarea de vigilancia '{name}'.")
        elif not j.get("enabled", True) or j.get("state") == "paused":
            if name == "sesion-reposo" and st.get("congelado"):
                continue
            graves.append(f"La tarea de vigilancia '{name}' está pausada.")

    llamadas, limites = uso_ultima_hora()
    if llamadas > MAX_LLAMADAS_HORA:
        graves.append(f"Uso desbocado: {llamadas} llamadas al modelo en la última hora.")
    if limites > MAX_429_HORA:
        avisos.append(f"{limites} errores de límite (429) en la última hora: el cupo gratis se está agotando.")
    if WORK.exists():
        gb = dir_gb(WORK)
        if gb > MAX_TRABAJO_GB:
            avisos.append(f"~/hermes-trabajo ocupa {gb:.1f} GB.")

    nuevos = [p for p in graves + avisos if p not in st.get("avisados", [])]
    if not nuevos:
        return  # nada nuevo: silencio
    st["avisados"] = sorted(set(st.get("avisados", [])) | set(nuevos))

    out = [f"🚨 AUDITOR DE HERMES — {dt.datetime.now():%d/%m %H:%M}"]
    out += [f"• {p}" for p in nuevos]
    if any(p in graves for p in nuevos):
        if not st.get("congelado"):
            sh(HERMES, "cron", "pause", AUTONOMIA)
            st["congelado"] = True
        out.append("⛔ Autonomía CONGELADA: pausé 'sesion-reposo'. Hermes sigue respondiéndote en Telegram.")
        out.append("Si el cambio fue tuyo o de Claude y está bien, reanuda con:")
        out.append("  hermes-reanudar   (en la terminal)")
    STATE.write_text(json.dumps(st, indent=1))
    print("\n".join(out))


if __name__ == "__main__":
    main()
