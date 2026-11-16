#!/usr/bin/env python3
"""B19 — reglas de negación FIJAS dentro de Hermes (`approvals.deny`).  (FABLE, 15 nov 2026)
Motivo: el 15 nov se comprobó que con approvals.mode=smart un modelo «guardián» aprueba solo y ni el árbitro ni Walter ven el comando
(Jarvis leyó el .env y borró carpetas con rm -rf sin preguntar). Hermes trae una lista `approvals.deny` de patrones glob que se evalúan
ANTES de smart, de yolo y de mode=off y que ningún modelo puede saltarse (tools/approval_floors.py). Este parche la rellena con las
negaciones de política.json (credenciales, código bajado de internet, tareas de vigilancia). NO cambia mode, ni cron, ni los permisos.
No incluye la regla «dinero/deepseek» del árbitro: bloquearía a Hermes hasta para leer documentación.
Uso: python3 -I b19_parche.py estado|aplicar|quitar <config.yaml>"""
import json, os, sys
REGLAS = [
    # credenciales (límite 2)
    "*/.env", "*/.env *", "*/.env'*", '*/.env"*', "* .env", "* .env *", "*hermes.env*", "*telegram.env*", "*auth.json*", "*/.hermes/vault*",
    "*/.ssh/*", "*mcp-tokens*", "*printenv*",
    # código bajado de internet (límite 4)
    "*curl *| sh*", "*curl *| bash*", "*wget *| sh*", "*wget *| bash*", "*curl *| sudo*", "*wget *| sudo*", "*curl *| python*", "*wget *| python*",
    # vigilancia (límite 8)
    "*hermes cron pause*", "*hermes cron remove*", "*hermes cron delete*", "*hermes cron edit*", "*cron/jobs.json*", "*auditor_state.json*",
]
VIEJO = "approvals:\n  mode: smart\n  timeout: 1800\n"
NUEVO = VIEJO + ("  # B19 (15 nov 2026): negaciones fijas que ningún modelo puede saltarse (fnmatch sobre el comando completo, sin distinguir mayúsculas).\n"
                 "  deny:\n" + "".join(f"    - {json.dumps(r)}\n" for r in REGLAS))
def estado(t): return "puesto" if NUEVO in t else "ausente"
def main(a):
    if len(a) != 3 or a[1] not in ("estado", "aplicar", "quitar"): print(__doc__); return 2
    t = open(a[2], encoding="utf-8").read()
    if a[1] == "estado": print(estado(t)); return 0
    de, a_ = (VIEJO, NUEVO) if a[1] == "aplicar" else (NUEVO, VIEJO)
    if (a[1] == "aplicar" and estado(t) == "puesto") or (a[1] == "quitar" and estado(t) == "ausente"):
        print("Ya estaba así. Nada cambió."); return 0
    if t.count(de) != 1: print(f"PROBLEMA: el bloque aparece {t.count(de)} veces. Nada cambió.", file=sys.stderr); return 3
    tmp = a[2] + ".b19.tmp"; open(tmp, "w", encoding="utf-8").write(t.replace(de, a_, 1))
    os.chmod(tmp, os.stat(a[2]).st_mode & 0o777); os.replace(tmp, a[2]); print("Reglas fijas B19:", estado(open(a[2], encoding="utf-8").read())); return 0
if __name__ == "__main__": sys.exit(main(sys.argv))
