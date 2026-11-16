#!/usr/bin/env python3
"""Vigila que Chrome no quede silenciado a nivel de sistema (incidente del 16 nov 2026).  FABLE.

Causa del incidente: Jarvis silencia los demás audios mientras escucha y los devolvía por número de flujo; si Chrome
reabría su flujo en ese rato, quedaba silenciado y WirePlumber lo recordaba así. La causa se corrigió en Jarvis (B23);
esto es la red de seguridad: mira los flujos de Chrome; si alguno sigue silenciado tras ESPERA_S (más que una escucha de
Jarvis, máx. ~32 s), le quita el silencio SOLO a ese flujo. No toca PipeWire, ni otros programas, ni el volumen.
  python3 audio_navegador.py            revisa y recupera
  python3 audio_navegador.py --solo-ver revisa sin tocar nada
"""
import json, subprocess, sys, time

NAVEGADOR = "Google Chrome"   # el Chrome de Walter; el Chromium de Hermes (pantalla :5) no se toca
ESPERA_S = 40


def _run(cmd, **k):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=5, **k)


def silenciados(run=_run) -> list[int]:
    r = run(["pactl", "-f", "json", "list", "sink-inputs"])
    if getattr(r, "returncode", 0) != 0:
        raise RuntimeError(f"pactl no responde ({(getattr(r, 'stderr', '') or '').strip()[:80]})")
    salida = r.stdout
    return [s["index"] for s in json.loads(salida or "[]")
            if s.get("mute") and s.get("properties", {}).get("application.name") == NAVEGADOR]


def revisar(recuperar=True, run=_run, dormir=time.sleep, espera=ESPERA_S) -> dict:
    """{'estado': 'ok'|'recuperado'|'silenciado'|'error', 'flujos': [...], 'detalle': str}"""
    try:
        primero = silenciados(run)
        if not primero:
            return {"estado": "ok", "flujos": [], "detalle": ""}
        dormir(espera)                                   # puede ser Jarvis escuchando: se espera a que termine
        pegados = [i for i in silenciados(run) if i in primero]
        if not pegados:
            return {"estado": "ok", "flujos": [], "detalle": "estaba silenciado un momento (Jarvis escuchando)"}
        if not recuperar:
            return {"estado": "silenciado", "flujos": pegados, "detalle": ""}
        for i in pegados:
            run(["pactl", "set-sink-input-mute", str(i), "0"])
        quedan = [i for i in silenciados(run) if i in pegados]
        return {"estado": "silenciado" if quedan else "recuperado", "flujos": pegados, "detalle": ""}
    except Exception as e:  # sin pactl / sin sesión de audio: se informa, no se rompe nada
        return {"estado": "error", "flujos": [], "detalle": f"{e.__class__.__name__}: {e}"}


if __name__ == "__main__":
    r = revisar(recuperar="--solo-ver" not in sys.argv)
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r["estado"] in ("ok", "recuperado") else 1)
