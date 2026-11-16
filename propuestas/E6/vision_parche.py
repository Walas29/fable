#!/usr/bin/env python3
"""E6 — Visión de Hermes: añade (o quita) auxiliary.vision en config.yaml con un modelo GRATIS que ve imágenes.  (FABLE, 16 nov 2026)

Hoy auxiliary.vision no existe y el automático no encuentra modelo con visión: vision_analyze y browser_vision quedan
desactivadas («check_vision_requirements returned False»). Modelo probado el 16 nov: nemotron-3.5-super-vl:free (3,5 s, acierta).
  python3 vision_parche.py estado|aplicar|quitar|comprobar <config.yaml>
Códigos: 0 hecho · 2 uso · 3 nada cambió (rechazo) · 4 fallo al escribir.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "B19"))
from b19_parche import cargar_estricto, escribir  # noqa: E402

VISION = {"provider": "openrouter", "model": "nvidia/nemotron-3.5-super-vl:free"}
SECCION, CLAVE = "auxiliary", "vision"
INI = "  # >>> E6 inicio: visión gratis (no editar a mano; quitar con vision.sh quitar)"
FIN = "  # <<< E6 fin"
BLOQUE = [INI, "  vision:", f'    provider: "{VISION["provider"]}"', f'    model: "{VISION["model"]}"', FIN]


def estado(t):
    l = t.splitlines(); i, f = l.count(INI), l.count(FIN)
    if i == f == 0: return "ausente"
    if i == f == 1 and l.index(INI) < l.index(FIN): return "puesto"
    return "dañado"


def aplicar(t):
    l = t.splitlines(keepends=True)
    pos = [n for n, x in enumerate(l) if x.rstrip("\r\n") == "auxiliary:"]
    if len(pos) != 1: raise ValueError(f"esperaba exactamente una línea «auxiliary:» y hay {len(pos)}")
    antes = cargar_estricto(t) or {}
    d = antes.get(SECCION) or {}
    if not isinstance(d, dict): raise ValueError("auxiliary no es un mapa")
    if CLAVE in d: raise ValueError("auxiliary ya tiene vision propio; no lo piso")
    nuevo = "".join(l[:pos[0] + 1]) + "".join(x + "\n" for x in BLOQUE) + "".join(l[pos[0] + 1:])
    despues = cargar_estricto(nuevo)
    esperado = dict(antes); esperado[SECCION] = {**d, CLAVE: VISION}
    if despues != esperado: raise ValueError("el resultado cambiaría algo más que auxiliary.vision")
    return nuevo


def quitar(t):
    l = t.splitlines(keepends=True); s = [x.rstrip("\r\n") for x in l]
    i, f = s.index(INI), s.index(FIN)
    nuevo = "".join(l[:i] + l[f + 1:])
    antes, despues = cargar_estricto(t), cargar_estricto(nuevo)
    esperado = dict(antes); esperado[SECCION] = {k: v for k, v in antes[SECCION].items() if k != CLAVE}
    if despues != esperado: raise ValueError("quitar cambiaría algo más que el bloque E6")
    return nuevo


def main(a):
    if len(a) != 3 or a[1] not in ("estado", "aplicar", "quitar", "comprobar"): print(__doc__); return 2
    ruta = a[2]
    if os.path.islink(ruta): print("PROBLEMA: el config es un enlace simbólico; no lo toco.", file=sys.stderr); return 3
    try: t = open(ruta, encoding="utf-8").read()
    except OSError as e: print(f"PROBLEMA: no puedo leer el config ({e.__class__.__name__}). Nada cambió.", file=sys.stderr); return 3
    e = estado(t)
    if a[1] == "estado": print(e); return 0
    try: y = cargar_estricto(t)
    except Exception as ex: print(f"PROBLEMA: config.yaml no es YAML válido ({ex}). Nada cambió.", file=sys.stderr); return 3
    if a[1] == "comprobar":
        d = (y or {}).get(SECCION) or {}
        ok = (e == "ausente") or (e == "puesto" and d.get(CLAVE) == VISION)
        print("válido" if ok else f"inconsistente (estado {e})"); return 0 if ok else 3
    if e == "dañado": print("PROBLEMA: las marcas de E6 están incompletas o repetidas. Nada cambió.", file=sys.stderr); return 3
    if (a[1] == "aplicar") == (e == "puesto"): print("Ya estaba así. Nada cambió."); return 0
    try: nuevo = aplicar(t) if a[1] == "aplicar" else quitar(t)
    except ValueError as ex: print(f"PROBLEMA: {ex}. Nada cambió.", file=sys.stderr); return 3
    try: escribir(ruta, nuevo)
    except OSError as ex: print(f"PROBLEMA al escribir ({ex.__class__.__name__}); el original sigue intacto.", file=sys.stderr); return 4
    if open(ruta, encoding="utf-8").read() != nuevo: print("PROBLEMA: lo escrito no coincide con lo previsto.", file=sys.stderr); return 4
    print("Visión E6:", estado(nuevo)); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
