#!/usr/bin/env python3
"""B23 — Jarvis devuelve el sonido de los demás programas por NOMBRE, no solo por número de flujo.  (FABLE, 16 nov 2026)

Causa (16 nov): si un programa (Chrome) cerraba y reabría su flujo mientras Jarvis escuchaba, el número cambiaba,
Jarvis no lo devolvía y WirePlumber guardaba ese programa como silenciado para siempre.
Arreglo: al terminar, además de los números, quita el silencio a los flujos silenciados de los MISMOS programas
que Jarvis silenció (no toca lo que usted silenció antes, porque esos no los silenció Jarvis).
  python3 aplicar_audio.py estado|aplicar|quitar [ruta de jarvis_voz.py]
"""
import sys
from pathlib import Path

VIEJO = '''    try:
        yield
    finally:
        for i in silenciados:
            subprocess.run(["pactl", "set-sink-input-mute", str(i), "0"], timeout=5)
'''
NUEVO = '''    try:
        yield
    finally:
        for i in silenciados:
            subprocess.run(["pactl", "set-sink-input-mute", str(i), "0"], timeout=5)
        _devolver_por_nombre(nombres)  # B23
'''
VIEJO2 = '''    silenciados = []
    try:
        salida = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],'''
NUEVO2 = '''    silenciados, nombres = [], set()  # B23: también el nombre del programa
    try:
        salida = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],'''
VIEJO3 = '''                silenciados.append(s["index"])
'''
NUEVO3 = '''                silenciados.append(s["index"])
                if s["properties"].get("application.name"): nombres.add(s["properties"]["application.name"])
'''
FUNC = '''

def _devolver_por_nombre(nombres):
    """B23: si un programa reabrió su flujo mientras Jarvis escuchaba, el número cambió; se le devuelve por nombre."""
    if not nombres:
        return
    try:
        salida = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],
                                capture_output=True, text=True, timeout=5).stdout
        for s in json.loads(salida or "[]"):
            if s.get("mute") and s["properties"].get("application.name") in nombres:
                subprocess.run(["pactl", "set-sink-input-mute", str(s["index"]), "0"], timeout=5)
    except Exception as e:
        print(f"[Voz] no pude devolver el sonido por nombre: {e}")


def pitido():'''
CAMBIOS = [(VIEJO2, NUEVO2), (VIEJO3, NUEVO3), (VIEJO, NUEVO), ("\n\ndef pitido():", FUNC)]


def main():
    acc = sys.argv[1]; p = Path(sys.argv[2] if len(sys.argv) > 2 else Path.home() / ".openjarvis/jarvis_voz.py")
    s = p.read_text(encoding="utf-8"); puesto = "_devolver_por_nombre" in s
    if acc == "estado": print("puesto" if puesto else "ausente"); return 0
    if acc == "aplicar":
        if puesto: print("ya puesto"); return 0
        for a, b in CAMBIOS:
            if s.count(a) != 1: print(f"PROBLEMA: ancla no única/ausente: {a[:40]!r}"); return 3
            s = s.replace(a, b)
    elif acc == "quitar":
        if not puesto: print("ya quitado"); return 0
        for a, b in CAMBIOS:
            if s.count(b) != 1: print(f"PROBLEMA: no encuentro el cambio: {b[:40]!r}"); return 3
            s = s.replace(b, a)
    p.write_text(s, encoding="utf-8"); print("hecho"); return 0


if __name__ == "__main__":
    sys.exit(main())
