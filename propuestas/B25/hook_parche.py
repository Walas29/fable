#!/usr/bin/env python3
"""B25 — quita la línea `matcher: "config-validator"` del hook on_session_start (Hermes la ignora y avisa ~430 veces al día).
El hook sigue igual: mismo comando, mismo timeout, corre en cada sesión.  (FABLE, 16 nov 2026, auditoría paso 4)
  python3 hook_parche.py estado|aplicar|quitar <config.yaml>
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "B19"))
from b19_parche import cargar_estricto, escribir  # noqa: E402

CON = '''  on_session_start:
    - matcher: "config-validator"
      command: "~/.hermes/skills/config-validator/validate.py"
'''
SIN = '''  on_session_start:
    - command: "~/.hermes/skills/config-validator/validate.py"
'''


def main(a):
    acc, ruta = a[1], a[2]
    t = open(ruta, encoding="utf-8").read()
    est = "puesto" if t.count(SIN) == 1 and CON not in t else ("ausente" if t.count(CON) == 1 else "desconocido")
    if acc == "estado": print(est); return 0
    if est == "desconocido": print("PROBLEMA: el bloque del hook no es el esperado. Nada cambió."); return 3
    if (acc == "aplicar") == (est == "puesto"): print("Ya estaba así. Nada cambió."); return 0
    nuevo = t.replace(CON, SIN) if acc == "aplicar" else t.replace(SIN, CON)
    antes, despues = cargar_estricto(t), cargar_estricto(nuevo)
    h0, h1 = antes["hooks"]["on_session_start"][0], despues["hooks"]["on_session_start"][0]
    esperado = {k: v for k, v in h0.items() if k != "matcher"} if acc == "aplicar" else {**h0, "matcher": "config-validator"}
    resto_igual = {k: v for k, v in antes.items() if k != "hooks"} == {k: v for k, v in despues.items() if k != "hooks"}
    if h1 != esperado or not resto_igual: print("PROBLEMA: el cambio tocaría algo más. Nada cambió."); return 3
    escribir(ruta, nuevo); print("B25:", "puesto" if acc == "aplicar" else "ausente"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
