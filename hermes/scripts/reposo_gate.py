#!/usr/bin/env python3
"""Portero de la sesión de aprendizaje: despierta a Hermes solo si el equipo está en reposo.

Condiciones (todas):
  - Nadie toca teclado ni mouse hace 1 min o más (X11). Sin pantalla = en reposo.
  - Máximo 5 sesiones por día y al menos 1,5 h entre una y otra (cuida el cupo gratis).
  - RAM disponible de 800 MB o más.
Si no se cumplen, imprime {"wakeAgent": false} y la tarea no gasta ninguna llamada.
"""
import ctypes
import datetime as dt
import json
import os
from pathlib import Path

HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
STATE = HOME / "cron" / "reposo_state.json"
WORK = Path.home() / "hermes-trabajo"
IDLE_MIN = 1
MAX_POR_DIA = 5
HORAS_ENTRE = 1.5
RAM_MIN_MB = 800


class XssInfo(ctypes.Structure):
    _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                ("til_or_since", ctypes.c_ulong), ("idle", ctypes.c_ulong),
                ("eventMask", ctypes.c_ulong)]


def idle_seconds():
    """Segundos sin teclado ni mouse; None si no hay sesión gráfica."""
    os.environ.setdefault("DISPLAY", ":0")
    os.environ.setdefault("XAUTHORITY", str(Path.home() / ".Xauthority"))
    try:
        x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
        xss = ctypes.cdll.LoadLibrary("libXss.so.1")
    except OSError:
        return None
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x11.XDefaultRootWindow.restype = ctypes.c_ulong
    x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
    xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(XssInfo)
    xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XssInfo)]
    disp = x11.XOpenDisplay(os.environ["DISPLAY"].encode())
    if not disp:
        return None
    info = xss.XScreenSaverAllocInfo()
    xss.XScreenSaverQueryInfo(disp, x11.XDefaultRootWindow(disp), info)
    secs = info.contents.idle // 1000
    x11.XFree(info)
    x11.XCloseDisplay(disp)
    return secs


def ram_available_mb():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


def dormir(motivo):
    # La última línea {"wakeAgent": false} deja el tick en silencio, sin llamar al modelo
    print(f"(sin sesión: {motivo})")
    print(json.dumps({"wakeAgent": False}))


def main():
    now = dt.datetime.now()
    hoy = now.date().isoformat()
    try:
        st = json.loads(STATE.read_text())
    except (FileNotFoundError, ValueError):
        st = {}
    if st.get("fecha") != hoy:
        st = {"fecha": hoy, "sesiones": 0, "ultima": st.get("ultima")}

    idle = idle_seconds()
    if idle is not None and idle < IDLE_MIN * 60:
        return dormir(f"equipo en uso, {idle // 60} min sin actividad")
    if st["sesiones"] >= MAX_POR_DIA:
        return dormir(f"ya hubo {MAX_POR_DIA} sesiones hoy")
    if st.get("ultima"):
        horas = (now - dt.datetime.fromisoformat(st["ultima"])).total_seconds() / 3600
        if horas < HORAS_ENTRE:
            return dormir(f"la última sesión fue hace {horas:.1f} h")
    ram = ram_available_mb()
    if ram < RAM_MIN_MB:
        return dormir(f"RAM baja ({ram} MB)")

    st["sesiones"] += 1
    st["ultima"] = now.isoformat(timespec="seconds")
    STATE.write_text(json.dumps(st))
    for sub in ("habilidades", "proyectos", "informes"):
        (WORK / sub).mkdir(parents=True, exist_ok=True)
    nocturna = now.hour >= 22 or now.hour < 7
    print(f"SESIÓN DE REPOSO {st['sesiones']}/{MAX_POR_DIA} de hoy — {now:%d/%m/%Y %H:%M}")
    print(f"Equipo sin uso: {'sin pantalla' if idle is None else f'{idle // 60} min'} · RAM disponible {ram} MB")
    print(f"Horario nocturno (no notificar por Telegram): {'SÍ' if nocturna else 'NO'}")
    print(f"Carpeta de trabajo: {WORK}")
    informes = sorted((WORK / "informes").glob("*.md"))[-3:]
    if informes:
        print("Tus últimos informes (léelos para continuar donde quedaste):")
        print("\n".join(f"- {p}" for p in informes))


if __name__ == "__main__":
    main()
