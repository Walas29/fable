#!/usr/bin/env python3
"""Vigilante de presencia: Hermes trabaja cuando el PC está quieto y se queda quieto cuando Walter lo usa.

Corre siempre como servicio (hermes-presencia.service) y revisa cada 3 segundos:
  - Walter toca teclado o mouse mientras Hermes trabaja → CONGELA la sesión (no usa CPU).
  - Walter lleva 1 min sin tocar nada → DESCONGELA y Hermes sigue donde iba.
  - Walter sigue usando el PC más de 5 min → DETIENE la sesión para liberar la RAM.
    Hermes retoma desde su AVANCE.md en la próxima sesión.
Solo toca la sesión de reposo; el auditor, la revisión diaria y Telegram siguen normales.
"""
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reposo_gate import HORAS_ENTRE, STATE, idle_seconds  # noqa: E402

PREFIJO = "hermes-worker-cron-a1f90b93afa0-"  # solo la sesión de reposo
ACTIVO_SI_IDLE_MENOR = 5      # segundos: menos que esto = Walter está usando el PC
REANUDAR_TRAS = 60            # segundos quieto para descongelar
DETENER_TRAS = 5 * 60         # segundos congelado con Walter activo para liberar la RAM
IGNORAR_PRIMEROS = 15         # segundos: el portero tarda ~2 s, no se congela
LOG = Path.home() / ".hermes" / "logs" / "presencia.log"


def log(msg):
    with LOG.open("a") as fh:
        fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def avisar(titulo, texto):
    subprocess.run(["notify-send", "-t", "4000", "-i", "hermes", titulo, texto],
                   capture_output=True, timeout=10)


def systemctl(*args):
    return subprocess.run(["systemctl", "--user", *args], capture_output=True,
                          text=True, timeout=20).stdout.strip()


def sesiones():
    """Scopes de la sesión de reposo que llevan más de IGNORAR_PRIMEROS s corriendo."""
    out = []
    for line in systemctl("list-units", "--type=scope", "--state=running",
                          "--no-legend", "--plain").splitlines():
        unit = line.split()[0] if line.split() else ""
        if not unit.startswith(PREFIJO):
            continue
        props = dict(l.split("=", 1) for l in systemctl(
            "show", unit, "-p", "FreezerState", "-p", "ActiveEnterTimestampMonotonic").splitlines() if "=" in l)
        edad = time.monotonic() - int(props.get("ActiveEnterTimestampMonotonic", "0")) / 1e6
        if edad >= IGNORAR_PRIMEROS:
            out.append((unit, props.get("FreezerState", "running")))
    return out


def devolver_turno():
    """Una sesión cortada no cuenta: permite otra apenas Walter vuelva a dejar el PC (15 min)."""
    try:
        st = json.loads(STATE.read_text())
        st["sesiones"] = max(0, st.get("sesiones", 1) - 1)
        st["ultima"] = (datetime.now() - timedelta(hours=HORAS_ENTRE) + timedelta(minutes=15)).isoformat(timespec="seconds")
        STATE.write_text(json.dumps(st))
    except (FileNotFoundError, ValueError):
        pass


def main():
    congelado_desde = {}
    log("vigilante iniciado")
    while True:
        try:
            idle = idle_seconds()
            activo = idle is not None and idle < ACTIVO_SI_IDLE_MENOR
            for unit, estado in sesiones():
                if activo and estado == "running":
                    systemctl("freeze", unit)
                    congelado_desde[unit] = time.monotonic()
                    log(f"congelado {unit}")
                    avisar("Hermes en pausa", "Estás usando el PC. Sigo cuando lo dejes 1 minuto.")
                elif estado == "frozen":
                    desde = congelado_desde.setdefault(unit, time.monotonic())
                    if idle is None or idle >= REANUDAR_TRAS:
                        systemctl("thaw", unit)
                        congelado_desde.pop(unit, None)
                        log(f"descongelado {unit}")
                    elif time.monotonic() - desde >= DETENER_TRAS:
                        systemctl("thaw", unit)
                        systemctl("stop", unit)
                        congelado_desde.pop(unit, None)
                        devolver_turno()
                        log(f"detenido para liberar RAM {unit}")
                        avisar("Hermes detuvo su sesión", "Liberé la memoria. Retomo cuando dejes el PC.")
        except Exception as e:  # el vigilante nunca debe caerse
            log(f"error: {type(e).__name__}: {e}")
        time.sleep(3)


if __name__ == "__main__":
    main()
