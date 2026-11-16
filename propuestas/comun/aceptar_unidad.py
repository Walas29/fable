#!/usr/bin/env python3
"""Acepta UN servicio de usuario nuevo en el estado del vigilante de Hermes (auditor.py), sin tocar nada más.

Por qué: auditor.py trata todo .service nuevo en ~/.config/systemd/user como GRAVE y congela la autonomía. Un servicio que
instala FABLE con autorización de Walter (E2: hermes-pantalla.service) no debe disparar esa alarma. Solo añade el nombre a
base.units; `congelado`, `avisados` y el resto quedan igual (misma lección que aceptar_config.py).
Uso: python3 aceptar_unidad.py <nombre.service>      Códigos: 0 hecho/ya estaba · 2 estado ausente o nombre inválido
"""
import json, os, re, sys
from pathlib import Path

H = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
STATE = Path(os.environ.get("AUDITOR_STATE", H / "cron" / "auditor_state.json"))


def main(a) -> int:
    if len(a) != 2 or not re.fullmatch(r"[A-Za-z0-9_.@-]+\.(service|timer)", a[1]):
        print(__doc__); return 2
    try:
        st = json.loads(STATE.read_text()); base = st["base"]; units = base["units"]
    except (OSError, ValueError, KeyError, TypeError):
        print(f"aceptar_unidad: no hay estado válido en {STATE}", file=sys.stderr); return 2
    if a[1] in units:
        print(f"aceptar_unidad: {a[1]} ya estaba aceptado"); return 0
    base["units"] = sorted(units + [a[1]])
    tmp = STATE.with_suffix(".fabletmp"); tmp.write_text(json.dumps(st, indent=1)); os.replace(tmp, STATE)
    print(f"aceptar_unidad: {a[1]} aceptado; congelado={st.get('congelado')} y avisados ({len(st.get('avisados', []))}) intactos")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
