#!/usr/bin/env python3
"""B17 — respaldo independiente: añade Particle-1 (gratis, de OTRO fabricante) al FINAL de la cadena de respaldo de Hermes.
(FABLE, 15 nov 2026)  Motivo: Nemotron Ultra y Lightning salen los dos de NVIDIA; si NVIDIA falla, caen juntos.
Medido el 15 nov con el banco de agente: Particle-1 8/8 en 30,5 s; ventana 1 M; precio 0; disponibilidad 100 % (API pública).
Va al final para no alterar los bloques que usa motor.sh.  Uso: python3 -I b17_parche.py estado|aplicar|quitar <config.yaml>"""
import os, sys
VIEJO = """  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
"""
NUEVO = VIEJO + """  # B17 (15 nov 2026): respaldo de otro fabricante (Particle AI), por si NVIDIA falla entera. Gratis, ventana 1 M.
  - provider: openrouter
    model: particle-ai/particle-1:free
"""
def estado(t): return "puesto" if NUEVO in t else "ausente"
def main(a):
    if len(a) != 3 or a[1] not in ("estado", "aplicar", "quitar"): print(__doc__); return 2
    t = open(a[2], encoding="utf-8").read()
    if a[1] == "estado": print(estado(t)); return 0
    de, a_ = (VIEJO, NUEVO) if a[1] == "aplicar" else (NUEVO, VIEJO)
    if (a[1] == "aplicar" and estado(t) == "puesto") or (a[1] == "quitar" and estado(t) == "ausente"):
        print("Ya estaba así. Nada cambió."); return 0
    if t.count(de) != 1: print(f"PROBLEMA: el bloque aparece {t.count(de)} veces. Nada cambió.", file=sys.stderr); return 3
    tmp = a[2] + ".b17.tmp"; open(tmp, "w", encoding="utf-8").write(t.replace(de, a_, 1))
    os.chmod(tmp, os.stat(a[2]).st_mode & 0o777); os.replace(tmp, a[2]); print("Respaldo independiente:", estado(open(a[2], encoding="utf-8").read())); return 0
if __name__ == "__main__": sys.exit(main(sys.argv))
