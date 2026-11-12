#!/usr/bin/env python3
"""Router de motores de FABLE — prototipo (Constitución §8: independencia de modelos).

Elige el primer motor disponible de una cascada y le pasa la identidad de FABLE como
system prompt. Si un motor falla, no tiene clave, no está verificado, está desactivado,
agotó su cuota diaria o no hay internet, pasa al siguiente. El último escalón es siempre
Ollama local (modo degradado sin internet).

Solo biblioteca estándar (urllib, json): funciona con el python3 del sistema.
Las claves se leen de variables de entorno (clave_env en modelos.json); nunca se guardan.

Uso:
  python3 router.py --estado                  # qué motor respondería ahora y por qué
  python3 router.py --pregunta "¿Quién eres?" # consulta real (respeta verificado/activo/cuota)
  python3 router.py --pregunta "..." --solo ollama-local
  python3 router.py --sin-identidad ...       # no antepone identidad.md
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CONFIG = AQUI / "modelos.json"
IDENTIDAD = AQUI.parent / "memoria" / "identidad.md"
CORE = AQUI.parent / "memoria" / "core.md"
CUOTAS = AQUI / ".cuotas.json"  # contador diario por motor (ignorado por git)
TIMEOUT = 120


@dataclass
class Resultado:
    motor: str
    texto: str
    intentos: list[str]


# ------------------------------------------------------------------ cuotas
def _cuotas() -> dict:
    try:
        d = json.loads(CUOTAS.read_text())
        if d.get("dia") == date.today().isoformat():
            return d
    except Exception:  # noqa: BLE001
        pass
    return {"dia": date.today().isoformat(), "usos": {}}


def _usar_cuota(nombre: str) -> None:
    d = _cuotas()
    d["usos"][nombre] = d["usos"].get(nombre, 0) + 1
    CUOTAS.write_text(json.dumps(d))


# ------------------------------------------------------------------ disponibilidad
def hay_internet(timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection(("1.1.1.1", 443), timeout=timeout):
            return True
    except OSError:
        return False


def puerto_local(url: str, timeout: float = 1.0) -> bool:
    host = url.split("//", 1)[-1].split("/", 1)[0]
    h, _, p = host.partition(":")
    try:
        with socket.create_connection((h, int(p or 80)), timeout=timeout):
            return True
    except OSError:
        return False


def motivo_no_disponible(m: dict, internet: bool | None = None, sensible: bool = False) -> str | None:
    """None si el motor se puede usar; si no, el motivo (texto corto)."""
    if m.get("activo") is False:
        return "desactivado en modelos.json"
    if sensible and m.get("solo_no_sensible"):
        return "consulta sensible: este motor entrena con los datos"
    if not m.get("verificado"):
        return "no verificado (límites/privacidad sin confirmar en proveedores.md)"
    if m.get("requiere_internet"):
        if internet is None:
            internet = hay_internet()
        if not internet:
            return "sin internet"
    if m.get("clave_env") and not os.environ.get(m["clave_env"]):
        return f"falta la variable {m['clave_env']}"
    lim = m.get("limite_dia")
    if lim is not None and _cuotas()["usos"].get(m["nombre"], 0) >= lim:
        return f"cuota diaria agotada ({lim})"
    if m["tipo"] == "ollama" and not puerto_local(m["url"]):
        return "Ollama no responde en " + m["url"]
    if m["tipo"] == "cli" and not shutil.which(m["comando"][0]):
        return f"no está instalado '{m['comando'][0]}'"
    return None


# ------------------------------------------------------------------ llamadas
def _post_json(url: str, cuerpo: dict, cabeceras: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **cabeceras})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310
        return json.loads(r.read().decode())


def llamar(m: dict, system: str, pregunta: str) -> str:
    t = m["tipo"]
    if t == "ollama":
        r = _post_json(m["url"] + "/api/chat",
                       {"model": m["modelo"], "stream": False,
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": pregunta}]}, {})
        return r["message"]["content"]
    if t == "openai":
        r = _post_json(m["url"] + "/chat/completions",
                       {"model": m["modelo"],
                        "messages": [{"role": "system", "content": system}, {"role": "user", "content": pregunta}]},
                       {"Authorization": "Bearer " + os.environ[m["clave_env"]]})
        return r["choices"][0]["message"]["content"]
    if t == "gemini":
        r = _post_json(f"{m['url']}/models/{m['modelo']}:generateContent",
                       {"system_instruction": {"parts": [{"text": system}]},
                        "contents": [{"role": "user", "parts": [{"text": pregunta}]}]},
                       {"x-goog-api-key": os.environ[m["clave_env"]]})
        return r["candidates"][0]["content"]["parts"][0]["text"]
    if t == "cli":
        p = subprocess.run(m["comando"] + ["--system-prompt", system, pregunta],
                           capture_output=True, text=True, timeout=TIMEOUT)
        if p.returncode != 0:
            raise RuntimeError(p.stderr.strip()[:200])
        return p.stdout.strip()
    raise ValueError("tipo de motor desconocido: " + t)


# ------------------------------------------------------------------ router
def cargar_config(ruta: Path = CONFIG) -> tuple[list[dict], list[str]]:
    d = json.loads(ruta.read_text())
    motores = {m["nombre"]: m for m in d["motores"]}
    orden = [n for n in d["orden"] if n in motores]
    return [motores[n] for n in orden], orden


def identidad() -> str:
    partes = [p.read_text() for p in (IDENTIDAD, CORE) if p.exists()]
    return "\n\n".join(partes) or "Eres FABLE."


def responder(pregunta: str, *, system: str | None = None, solo: str | None = None,
              motores: list[dict] | None = None, llamador=llamar, sensible: bool = False) -> Resultado:
    """*sensible*: la consulta lleva datos personales, de negocio o credenciales → se saltan
    los motores marcados solo_no_sensible (p. ej. Gemini gratis, que entrena con los datos)."""
    motores = motores if motores is not None else cargar_config()[0]
    if solo:
        motores = [m for m in motores if m["nombre"] == solo]
    system = identidad() if system is None else system
    internet = hay_internet() if any(m.get("requiere_internet") for m in motores) else False
    intentos: list[str] = []
    for m in motores:
        motivo = motivo_no_disponible(m, internet, sensible)
        if motivo:
            intentos.append(f"{m['nombre']}: saltado ({motivo})")
            continue
        try:
            texto = llamador(m, system, pregunta)
            _usar_cuota(m["nombre"])
            intentos.append(f"{m['nombre']}: OK")
            return Resultado(m["nombre"], texto, intentos)
        except Exception as e:  # noqa: BLE001
            intentos.append(f"{m['nombre']}: falló ({e.__class__.__name__}: {str(e)[:120]})")
    raise RuntimeError("Ningún motor disponible:\n  " + "\n  ".join(intentos))


def estado() -> str:
    motores, _ = cargar_config()
    internet = hay_internet()
    lineas = [f"Internet: {'sí' if internet else 'no'} · cuotas de hoy: {_cuotas()['usos'] or '{}'}"]
    elegido = None
    for m in motores:
        motivo = motivo_no_disponible(m, internet)
        marca = "→ USARÍA" if (motivo is None and elegido is None) else ("  listo" if motivo is None else "  salta")
        if motivo is None and elegido is None:
            elegido = m["nombre"]
        lineas.append(f"{marca:9} {m['nombre']:16} {m.get('modelo', m.get('comando', ['?'])[0]):42} {motivo or ''}")
    return "\n".join(lineas)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--estado", action="store_true")
    ap.add_argument("--pregunta")
    ap.add_argument("--solo")
    ap.add_argument("--sin-identidad", action="store_true")
    ap.add_argument("--sensible", action="store_true", help="la consulta lleva datos personales/de negocio")
    a = ap.parse_args(argv)
    if a.estado or not a.pregunta:
        print(estado())
        return 0
    try:
        r = responder(a.pregunta, system="" if a.sin_identidad else None, solo=a.solo, sensible=a.sensible)
    except RuntimeError as e:
        print(f"PROBLEMA: {e}", file=sys.stderr)
        return 1
    print(f"[{r.motor}] " + " | ".join(r.intentos), file=sys.stderr)
    print(r.texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
