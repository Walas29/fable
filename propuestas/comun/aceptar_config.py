#!/usr/bin/env python3
"""Acepta SOLO el cambio de config.yaml en el estado del auditor de Hermes, sin tocar lo demás.

Por qué: `auditor.py --aceptar` reescribe el estado entero ({"base": ..., "avisados": []}) y BORRA la
marca `congelado` aunque `sesion-reposo` siga pausada; el auditor dispara luego una alarma falsa
(lección de B9, 13 nov 2026). Esto actualiza únicamente `base.config` con el sha256 actual de
config.yaml (el mismo cálculo que `auditor.py::sha`) y deja `avisados`, `congelado` y el resto igual.

Uso: python3 aceptar_config.py            (estado real)
     AUDITOR_STATE=... HERMES_CONFIG=... python3 aceptar_config.py   (pruebas)
Código: 0 hecho/ya estaba · 2 estado ausente o ilegible (no inventa uno; usar auditor.py --aceptar).
"""
import hashlib
import json
import os
import sys
from pathlib import Path

H = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
STATE = Path(os.environ.get("AUDITOR_STATE", H / "cron" / "auditor_state.json"))
CONFIG = Path(os.environ.get("HERMES_CONFIG", H / "config.yaml"))


def main() -> int:
    try:
        st = json.loads(STATE.read_text())
        base = st["base"]
    except (OSError, ValueError, KeyError, TypeError):
        print(f"aceptar_config: no hay estado válido en {STATE}; usa auditor.py --aceptar", file=sys.stderr)
        return 2
    nuevo = hashlib.sha256(CONFIG.read_bytes()).hexdigest()
    if base.get("config") == nuevo:
        print("aceptar_config: la huella de config.yaml ya estaba aceptada")
        return 0
    base["config"] = nuevo
    tmp = STATE.with_suffix(".fabletmp")
    tmp.write_text(json.dumps(st, indent=1))
    os.replace(tmp, STATE)
    print(f"aceptar_config: config.yaml aceptado; congelado={st.get('congelado')} y avisados ({len(st.get('avisados', []))}) intactos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
