#!/usr/bin/env bash
# B11 — reparar los cron de vigilancia de Hermes rotos por `import yaml`.  (FABLE, 13 nov 2026)
#
# Hecho comprobado: desde el 12 nov 12:40 `auditor` y `revision-diaria` fallan en CADA ejecución con
# "ModuleNotFoundError: No module named 'yaml'"; `autoevaluacion-semanal` (resumen_semanal.py) fallará
# en la próxima. Causa (correlación exacta de fechas + mapa de rutas del 12 nov 13:14): la prueba A6 de
# FABLE (12 nov 12:34:46-56) hizo que Hermes re-materializara su Python empaquetado en ~/.hermes/tools/
# (la copia anterior quedó como `.previous-…` y luego se borró). Esa copia anterior tenía PyYAML
# instalado a mano; la nueva, no. Ninguna venv de Hermes trae PyYAML.
#
# Arreglo (v2, 13 nov 07:50): en los 3 scripts, `import yaml` -> PyYAML y, si falta, `yaml_compat` (se instala
# junto a ellos): PyYAML -> hermes_yaml -> /usr/bin/python3 (python3-yaml del sistema) vía JSON.
# La v1 usaba hermes_yaml directo y FALLÓ en producción: Hermes lanza los cron con su Python BASE
# (sin hermes_yaml ni ruamel), no con la venv como supuse al probar.
# No instala nada (instalar PyYAML en el Python de Hermes se perdería en la próxima re-materialización).
# Además restaura `congelado: true` en auditor_state.json si sesion-reposo sigue pausada (lo borró el
# `--aceptar` de B9; sin esto, el auditor revivido dispara una alarma falsa). --sin-congelado lo omite.
#
# Subcomandos: --analizar | --aplicar (FABLE_B11_OK=1) [--sin-congelado] | --verificar | --revertir <tar.gz>
# B11_SCRIPTS / B11_STATE / B10_BAK_DIR-style B11_BAK_DIR permiten probar sobre copias.
set -uo pipefail

SCRIPTS="${B11_SCRIPTS:-$HOME/.hermes/scripts}"
STATE="${B11_STATE:-$HOME/.hermes/cron/auditor_state.json}"
JOBS="${B11_JOBS:-$HOME/.hermes/cron/jobs.json}"
REPO="$HOME/.hermes/hermes-agent"
FECHA="$(date +%Y%m%d-%H%M%S)"
BAK1="${B11_BAK_DIR:-$HOME/.claude/backups}/scripts-hermes.$FECHA.pre-B11.tar.gz"
if [ -n "${B11_BAK_DIR:-}" ]; then BAK2_DIR="$B11_BAK_DIR/copia"; else BAK2_DIR="$HOME/fable/respaldos/B11"; fi
BAK2="$BAK2_DIR/scripts-hermes.$FECHA.pre-B11.tar.gz"
ARCHIVOS=(auditor.py revision_diaria.py resumen_semanal.py)
PY_HERMES="$(cd "$REPO" 2>/dev/null && "$HOME"/.hermes/tools/python-3.14.7+20260901-linux-x64/bin/python3 -I -c \
  'import sys;sys.path.insert(0,".");from pathlib import Path;from pm.environments import project_python;print(project_python(Path(".").resolve()))' 2>/dev/null)"

VIEJO='import yaml'
NUEVO='try:  # B11 (FABLE, 13 nov 2026): el Python de Hermes no trae PyYAML; yaml_compat busca un cargador
    import yaml
except ModuleNotFoundError:
    import yaml_compat as yaml'
AQUI="$(cd "$(dirname "$0")" && pwd)"
PY_BASE="$(ls "$HOME"/.hermes/tools/python-*/bin/python3 2>/dev/null | head -1)"   # con este lanza Hermes los cron (comprobado 13 nov)

cuenta() { python3 -I - "$1" "$VIEJO" <<'PY'
import sys
lineas = open(sys.argv[1], encoding="utf-8").read().splitlines()
print(sum(1 for l in lineas if l == sys.argv[2]))
PY
}

analizar() {
  echo "== B11 · Análisis — $(date '+%Y-%m-%d %H:%M') =="
  echo "Scripts: $SCRIPTS   ·   Python de los cron: ${PY_HERMES:-NO RESUELTO}"
  for f in "${ARCHIVOS[@]}"; do
    if grep -q 'B11 (FABLE' "$SCRIPTS/$f" 2>/dev/null; then echo "  $f: ya reparado"
    else echo "  $f: líneas 'import yaml' exactas = $(cuenta "$SCRIPTS/$f")"; fi
  done
  echo "PyYAML en el Python de los cron: $("$PY_HERMES" -I -c 'import yaml;print("sí")' 2>/dev/null || echo no)"
  python3 -I - "$JOBS" <<'PY'
import json, sys
j = json.load(open(sys.argv[1])); jobs = j["jobs"] if isinstance(j, dict) else j
for x in jobs:
    if x.get("name") in ("auditor", "revision-diaria", "autoevaluacion-semanal"):
        e = "yaml" if "No module named 'yaml'" in (x.get("last_error") or "") else (x.get("last_status") or "")
        print(f"  cron {x['name']}: último={x.get('last_status')} ({e}) {str(x.get('last_run_at'))[:16]}")
PY
}

verificar() {
  echo "--- Verificación B11 ---"
  local ok=0
  for f in "${ARCHIVOS[@]}"; do
    if grep -q 'B11 (FABLE' "$SCRIPTS/$f" && [ "$(cuenta "$SCRIPTS/$f")" = 0 ]; then echo "OK  $f con el import compatible"; else echo "MAL $f"; ok=1; fi
    # Compila con el Python real de los cron (sin escribir .pyc en producción)
    if "$PY_HERMES" -I -c "import sys;compile(open(sys.argv[1]).read(),sys.argv[1],'exec')" "$SCRIPTS/$f"; then echo "OK  $f compila en el Python de Hermes"; else echo "MAL $f no compila"; ok=1; fi
  done
  cmp -s "$AQUI/yaml_compat.py" "$SCRIPTS/yaml_compat.py" && echo "OK  yaml_compat.py instalado" || { echo "MAL yaml_compat.py"; ok=1; }
  # El import real, lanzado como lo lanza Hermes (intérprete + script en el directorio de scripts), con los 3 Python posibles
  local py
  for py in "$PY_BASE" "$PY_HERMES" /usr/bin/python3; do
    [ -x "$py" ] || continue
    if (cd / && "$py" -c "
import sys; sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
exec(sys.argv[3])
cfg = yaml.safe_load(open(sys.argv[1]).read()) or {}
assert isinstance(cfg, dict) and 'model' in cfg and 'fallback_providers' in cfg
" "${HERMES_CONFIG:-$HOME/.hermes/config.yaml}" "$SCRIPTS" "$NUEVO" 2>/dev/null); then echo "OK  carga config.yaml con $py"; else echo "MAL no carga con $py"; ok=1; fi
  done
  [ "$ok" -eq 0 ] && echo "OK B11 (confirmación final: el próximo cron 'auditor', cada 10 min, queda last_status=ok)" || echo "ATENCIÓN B11: revisar"
  return "$ok"
}

aplicar() {
  [ "${FABLE_B11_OK:-}" = 1 ] || { echo "NIVEL 3: aplicar B11 requiere FABLE_B11_OK=1 (autorización de Walter)." >&2; exit 2; }
  [ -x "$PY_HERMES" ] || { echo "PROBLEMA: no resuelvo el Python de los cron de Hermes" >&2; exit 3; }
  for f in "${ARCHIVOS[@]}"; do
    [ "$(cuenta "$SCRIPTS/$f")" = 1 ] || { echo "PROBLEMA: $f no tiene exactamente una línea 'import yaml'; revisar a mano." >&2; exit 3; }
  done
  mkdir -p "$(dirname "$BAK1")" "$BAK2_DIR"
  local extra=(); [ -f "$STATE" ] && extra=(-C "$(dirname "$STATE")" "$(basename "$STATE")")
  tar -czf "$BAK1" -C "$SCRIPTS" "${ARCHIVOS[@]}" "${extra[@]}" && cp -p "$BAK1" "$BAK2" || { echo "PROBLEMA: respaldo" >&2; exit 3; }
  echo "Respaldo: $BAK1  y  $BAK2"
  [ -e "$SCRIPTS/yaml_compat.py" ] && ! cmp -s "$AQUI/yaml_compat.py" "$SCRIPTS/yaml_compat.py" && { echo "PROBLEMA: ya existe un yaml_compat.py distinto" >&2; exit 3; }
  cp "$AQUI/yaml_compat.py" "$SCRIPTS/yaml_compat.py" && chmod 600 "$SCRIPTS/yaml_compat.py" || { echo "PROBLEMA copiando yaml_compat.py" >&2; exit 4; }
  for f in "${ARCHIVOS[@]}"; do
    python3 -I - "$SCRIPTS/$f" "$VIEJO" "$NUEVO" <<'PY' || { echo "PROBLEMA en $f; revierte con --revertir $BAK1" >&2; exit 4; }
import os, sys
ruta, viejo, nuevo = sys.argv[1:4]
lineas = open(ruta, encoding="utf-8").read().split("\n")
i = lineas.index(viejo)
lineas[i:i + 1] = nuevo.split("\n")
tmp = ruta + ".b11tmp"
open(tmp, "w", encoding="utf-8").write("\n".join(lineas))
os.chmod(tmp, os.stat(ruta).st_mode & 0o7777)
os.replace(tmp, ruta)
PY
  done
  if [ "${SIN_CONGELADO:-0}" != 1 ] && [ -f "$STATE" ]; then
    python3 -I - "$STATE" "$JOBS" <<'PY'
import json, os, sys
st_p, jobs_p = sys.argv[1:3]
j = json.load(open(jobs_p)); jobs = j["jobs"] if isinstance(j, dict) else j
rep = [x for x in jobs if x.get("name") == "sesion-reposo"]
pausada = bool(rep) and (not rep[0].get("enabled", True) or rep[0].get("state") == "paused")
st = json.load(open(st_p))
if pausada and not st.get("congelado"):
    st["congelado"] = True
    tmp = st_p + ".b11tmp"; open(tmp, "w").write(json.dumps(st, indent=1)); os.replace(tmp, st_p)
    print("auditor_state: congelado=true restaurado (sesion-reposo sigue pausada; reanudarla es C3)")
else:
    print(f"auditor_state: sin cambio (pausada={pausada}, congelado={st.get('congelado')})")
PY
  fi
  verificar
}

revertir() {
  local bak="${1:-}"; [ -f "$bak" ] || { echo "Uso: $0 --revertir <respaldo.tar.gz>" >&2; exit 2; }
  tar -xzpf "$bak" -C "$SCRIPTS" "${ARCHIVOS[@]}" && echo "Scripts restaurados desde $bak"
  if [ -f "$SCRIPTS/yaml_compat.py" ]; then mkdir -p "$(dirname "$BAK1")"; mv "$SCRIPTS/yaml_compat.py" "$(dirname "$BAK1")/yaml_compat.py.$FECHA.retirado-B11" && echo "yaml_compat.py movido a respaldos (no borrado)"; fi
  if tar -tzf "$bak" | grep -qx "$(basename "$STATE")"; then
    tar -xzpf "$bak" -C "$(dirname "$STATE")" "$(basename "$STATE")" && echo "auditor_state restaurado"
  fi
}

[ "${2:-}" = "--sin-congelado" ] && SIN_CONGELADO=1
case "${1:---analizar}" in
  --analizar|"") analizar ;;
  --aplicar)     aplicar ;;
  --verificar)   verificar ;;
  --revertir)    shift; revertir "${1:-}" ;;
  *) sed -n '2,19p' "$0"; exit 1 ;;
esac
