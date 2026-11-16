#!/usr/bin/env python3
"""E5 — Subagentes económicos: añade (o quita) delegation.model/provider/fallback_providers en config.yaml de Hermes.  (FABLE, 16 nov 2026)

El director (model.default = DeepSeek) NO cambia. Solo los hijos que crea delegate_task pasan a modelos gratis, con
DeepSeek como último respaldo para que una tarea delegada nunca se quede sin modelo.
  python3 subagentes_parche.py estado|aplicar|quitar|comprobar <config.yaml>
Códigos: 0 hecho · 2 uso · 3 nada cambió (rechazo) · 4 fallo al escribir.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "B19"))
from b19_parche import cargar_estricto, escribir  # noqa: E402

HIJOS = {"model": "nvidia/nemotron-3.5-lightning:free", "provider": "openrouter",
         "fallback_providers": [{"provider": "openrouter", "model": "nvidia/nemotron-3-ultra-550b-a55b:free"},
                                {"provider": "deepseek", "model": "deepseek-flash"}]}
INI = "  # >>> E5 inicio: subagentes económicos (no editar a mano; quitar con subagentes.sh deepseek)"
FIN = "  # <<< E5 fin"
BLOQUE = [INI, f'  model: "{HIJOS["model"]}"', f'  provider: "{HIJOS["provider"]}"', "  fallback_providers:"] + \
         [f'    - {{provider: {f["provider"]}, model: "{f["model"]}"}}' for f in HIJOS["fallback_providers"]] + [FIN]


def estado(t):
    l = t.splitlines(); i, f = l.count(INI), l.count(FIN)
    if i == f == 0: return "ausente"
    if i == f == 1 and l.index(INI) < l.index(FIN): return "puesto"
    return "dañado"


def aplicar(t):
    l = t.splitlines(keepends=True)
    pos = [n for n, x in enumerate(l) if x.rstrip("\r\n") == "delegation:"]
    if len(pos) != 1: raise ValueError(f"esperaba exactamente una línea «delegation:» y hay {len(pos)}")
    antes = cargar_estricto(t) or {}
    d = antes.get("delegation") or {}
    if not isinstance(d, dict): raise ValueError("delegation no es un mapa")
    propio = [k for k in HIJOS if k in d]
    if propio: raise ValueError(f"delegation ya tiene {', '.join(propio)} propio(s); no lo piso")
    nuevo = "".join(l[:pos[0] + 1]) + "".join(x + "\n" for x in BLOQUE) + "".join(l[pos[0] + 1:])
    despues = cargar_estricto(nuevo)
    esperado = dict(antes); esperado["delegation"] = {**d, **HIJOS}
    if despues != esperado: raise ValueError("el resultado cambiaría algo más que delegation.model/provider/fallback_providers")
    return nuevo


def quitar(t):
    l = t.splitlines(keepends=True); s = [x.rstrip("\r\n") for x in l]
    i, f = s.index(INI), s.index(FIN)
    nuevo = "".join(l[:i] + l[f + 1:])
    antes, despues = cargar_estricto(t), cargar_estricto(nuevo)
    esperado = dict(antes); esperado["delegation"] = {k: v for k, v in antes["delegation"].items() if k not in HIJOS}
    if despues != esperado: raise ValueError("quitar cambiaría algo más que el bloque E5")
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
        d = (y or {}).get("delegation") or {}
        ok = (e == "ausente") or (e == "puesto" and all(d.get(k) == v for k, v in HIJOS.items()))
        print("válido" if ok else f"inconsistente (estado {e})"); return 0 if ok else 3
    if e == "dañado": print("PROBLEMA: las marcas de E5 están incompletas o repetidas. Nada cambió.", file=sys.stderr); return 3
    if (a[1] == "aplicar") == (e == "puesto"): print("Ya estaba así. Nada cambió."); return 0
    try: nuevo = aplicar(t) if a[1] == "aplicar" else quitar(t)
    except ValueError as ex: print(f"PROBLEMA: {ex}. Nada cambió.", file=sys.stderr); return 3
    try: escribir(ruta, nuevo)
    except OSError as ex: print(f"PROBLEMA al escribir ({ex.__class__.__name__}); el original sigue intacto.", file=sys.stderr); return 4
    if open(ruta, encoding="utf-8").read() != nuevo: print("PROBLEMA: lo escrito no coincide con lo previsto.", file=sys.stderr); return 4
    print("Subagentes económicos E5:", estado(nuevo)); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
