#!/usr/bin/env python3
"""Mata los procesos huérfanos que deja el navegador de Hermes.  (v2, propuesta B5 de FABLE)

Cambios respecto a la v1 (~/.hermes/scripts/limpiar_navegadores.py, 4 nov 2026):
  * Se conserva intacta la regla 1 (Chromium cuyo `--user-data-dir` ya no existe).
  * Regla 2 NUEVA: `browser_harness.daemon` (proceso Python del harness) con más de
    HARNESS_MAX_SEG segundos de vida mientras `gateway_state.json` dice `active_agents: 0`.
    El 12 nov 2026 había dos de ellos (2 h 52 min y 1 h 40 min) con cero agentes activos,
    fuera del alcance de la regla 1. Un daemon así no sirve a nadie: Hermes lo vuelve a
    lanzar cuando lo necesita (costo: segundos de arranque), así que matarlo es seguro.
  * `--dry-run` imprime lo que haría sin matar nada.  `--json` para integrarlo con FABLE.

Hipótesis a confirmar antes de instalar (Nivel 3): que Hermes no mantiene el daemon
caliente a propósito entre sesiones. Si lo hace, subir HARNESS_MAX_SEG o quitar la regla 2.

Uso manual:  python3 limpiar_navegadores.py [--dry-run] [--json]
"""
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

BINARIO = "/.hermes/tools/chromium-1208/chrome-linux64/chrome"
PERFIL = re.compile(r"--user-data-dir=(\S+)")
HARNESS = "browser_harness.daemon"
HARNESS_MAX_SEG = int(os.environ.get("B5_HARNESS_MAX_SEG", "1800"))  # 30 min sin agentes activos
HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))


def procesos():
    """[(pid, args, rss_kb, etimes)] de los procesos de este usuario."""
    salida = subprocess.run(
        ["ps", "-u", str(os.getuid()), "-o", "pid=,rss=,etimes=,args="],
        capture_output=True, text=True, timeout=30).stdout
    out = []
    for linea in salida.splitlines():
        partes = linea.strip().split(None, 3)
        if len(partes) < 4:
            continue
        pid, rss, et, args = partes
        if str(os.getpid()) == pid:
            continue
        out.append((int(pid), args, int(rss), int(et)))
    return out


def agentes_activos():
    try:
        return int(json.loads((HERMES_HOME / "gateway_state.json").read_text()).get("active_agents", 0))
    except Exception:  # noqa: BLE001
        return None  # desconocido: la regla 2 no se aplica


def candidatos():
    """[(pid, rss_kb, motivo)]"""
    activos = agentes_activos()
    res = []
    for pid, args, rss, et in procesos():
        ejecutable = args.split(None, 1)[0]
        # Regla 1 (v1, intacta): Chromium de Hermes con perfil borrado.
        if ejecutable.endswith(BINARIO.split("/")[-1]) and BINARIO in ejecutable:
            m = PERFIL.search(args)
            if m and not os.path.isdir(m.group(1)):
                res.append((pid, rss, f"Chromium con perfil inexistente {m.group(1)}"))
            continue
        # Regla 2 (nueva): daemon del harness viejo sin agentes activos.
        if HARNESS in args and "python" in ejecutable and activos == 0 and et > HARNESS_MAX_SEG:
            res.append((pid, rss, f"{HARNESS} con {et // 60} min de vida y 0 agentes activos"))
    return res


def pid_gateway():
    try:
        return int(json.loads((HERMES_HOME / "gateway_state.json").read_text()).get("pid"))
    except Exception:  # noqa: BLE001
        return None


def grupo_protegido(pgid):
    """True si matar el grupo entero se llevaría por delante al gateway o a este script."""
    protegidos = {os.getpgid(0)}
    gw = pid_gateway()
    if gw:
        try:
            protegidos.add(os.getpgid(gw))
        except OSError:
            pass
    return pgid in protegidos


def matar(pid):
    try:
        pgid = os.getpgid(pid)
        if grupo_protegido(pgid):  # comparte grupo con el gateway: solo ese proceso
            os.kill(pid, signal.SIGTERM)
        else:
            os.killpg(pgid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass


def main():
    ensayo = "--dry-run" in sys.argv
    lista = candidatos()
    if not ensayo:
        for pid, _, _ in lista:
            matar(pid)
    if "--json" in sys.argv:
        print(json.dumps({"ensayo": ensayo, "procesos": [{"pid": p, "mb": r // 1024, "motivo": m} for p, r, m in lista]},
                         ensure_ascii=False))
        return
    if not lista:
        return  # silencio: nada que contar
    verbo = "Se matarían" if ensayo else "Maté"
    print(f"🧹 {verbo} {len(lista)} proceso(s) huérfano(s) del navegador de Hermes, "
          f"~{sum(r for _, r, _ in lista) // 1024} MB recuperados.")
    for pid, rss, motivo in lista:
        print(f"  • pid {pid} ({rss // 1024} MB) — {motivo}")


if __name__ == "__main__":
    main()
