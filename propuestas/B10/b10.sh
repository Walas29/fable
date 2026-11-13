#!/usr/bin/env bash
# B10 — instalar el config-validator v2.1 (FABLE) en Hermes.  (FABLE, 13 nov 2026)
#
# Qué cambia: sustituye validate.py (v1, 30 oct) y SKILL.md de ~/.hermes/skills/config-validator/
# y añade lista-blanca.json. NO toca config.yaml: el hook ya existe y apunta al mismo comando,
# así que la aprobación del hook (shell-hooks-allowlist.json, clave evento+comando) sigue valiendo.
# No hace falta reiniciar el gateway: el hook lanza el script en cada sesión nueva.
#
# Por qué: la v1 acepta cualquier modelo por ser "custom", no mira stt/tts/delegation/cron, imprime
# texto plano (Hermes lo descarta) y falló el 12 nov por `import yaml`. La v2 usa PyYAML o, si no
# está, hermes_yaml (probado con el Python del sistema y con el de Hermes).
#
# Subcomandos: --analizar (defecto, solo lectura) | --aplicar (exige FABLE_B10_OK=1)
#              | --verificar | --revertir <respaldo.tar.gz>
# CV_DESTINO permite probar sobre una copia. Respaldo: ~/.claude/backups/ y ~/fable/respaldos/B10/.
set -uo pipefail

ORIGEN="$(cd "$(dirname "$0")/../config-validator" && pwd)"
DEST="${CV_DESTINO:-$HOME/.hermes/skills/config-validator}"
FECHA="$(date +%Y%m%d-%H%M%S)"
BAK1="${B10_BAK_DIR:-$HOME/.claude/backups}/config-validator.$FECHA.pre-B10.tar.gz"
if [ -n "${B10_BAK_DIR:-}" ]; then BAK2_DIR="$B10_BAK_DIR/copia"; else BAK2_DIR="$HOME/fable/respaldos/B10"; fi
BAK2="$BAK2_DIR/config-validator.$FECHA.pre-B10.tar.gz"
ARCHIVOS=(validate.py lista-blanca.json SKILL.md)
# Intérpretes con los que Hermes puede lanzar el hook (#!/usr/bin/env python3 según el PATH del momento)
PY_SISTEMA=/usr/bin/python3
PY_BASE="$(ls "$HOME"/.hermes/tools/python-*/bin/python3 2>/dev/null | head -1)"   # lección B11: también puede lanzarlo este
PY_HERMES="$(ls -d "$HOME"/.hermes/installs/*/environments/*/venv/bin/python3 2>/dev/null | head -1)"

version() { grep -q 'config-validator v2' "$1" 2>/dev/null && echo v2 || echo v1; }

analizar() {
  echo "== B10 · Análisis — $(date '+%Y-%m-%d %H:%M') =="
  echo "Destino: $DEST"
  for f in "${ARCHIVOS[@]}"; do
    if [ -f "$DEST/$f" ]; then
      if cmp -s "$ORIGEN/$f" "$DEST/$f"; then echo "  $f: igual a la propuesta"; else echo "  $f: DISTINTO (se sustituye)"; fi
    else echo "  $f: no existe (se añade)"; fi
  done
  echo "Versión instalada: $(version "$DEST/validate.py")"
  echo "Hook en config.yaml: $(grep -c 'skills/config-validator/validate.py' "${HERMES_CONFIG:-$HOME/.hermes/config.yaml}" 2>/dev/null) línea(s)"
  echo "Prueba en seco de la propuesta con la config real (sin log ni buzón):"
  for py in "$PY_SISTEMA" "$PY_HERMES" "$PY_BASE"; do
    [ -x "$py" ] || continue
    (cd / && "$py" "$ORIGEN/validate.py" --sin-log --sin-buzon >/dev/null 2>&1); echo "  $py -> código $?"
  done
}

verificar() {
  echo "--- Verificación B10 ---"
  local ok=0 rc
  for f in "${ARCHIVOS[@]}"; do
    if cmp -s "$ORIGEN/$f" "$DEST/$f"; then echo "OK  $f instalado"; else echo "MAL $f distinto o ausente"; ok=1; fi
  done
  [ "$(stat -c %a "$DEST/validate.py" 2>/dev/null)" = 700 ] && echo "OK  validate.py 700" || { echo "MAL permisos de validate.py"; ok=1; }
  for py in "$PY_SISTEMA" "$PY_HERMES" "$PY_BASE"; do
    [ -x "$py" ] || continue
    # Ejecutable instalado, con la config real, sin escribir log ni buzón
    (cd / && CV_LISTA_BLANCA="$DEST/lista-blanca.json" "$py" -B "$DEST/validate.py" --sin-log --sin-buzon >/dev/null 2>&1); rc=$?
    if [ "$rc" -le 1 ]; then echo "OK  $py -> código $rc (0 = sin fallos, 1 = fallos de política)"
    else echo "MAL $py -> código $rc (error de entorno)"; ok=1; fi
  done
  [ "$ok" -eq 0 ] && echo "OK B10" || echo "ATENCIÓN B10: revisar"
  return "$ok"
}

aplicar() {
  [ "${FABLE_B10_OK:-}" = 1 ] || { echo "NIVEL 3: aplicar B10 requiere FABLE_B10_OK=1 (autorización de Walter)." >&2; exit 2; }
  [ -d "$DEST" ] || { echo "PROBLEMA: no existe $DEST" >&2; exit 3; }
  # La propuesta debe pasar sus pruebas antes de tocar nada
  ( cd "$ORIGEN" && python3 test_validate.py >/dev/null 2>&1 ) || { echo "PROBLEMA: test_validate.py falla; no se instala." >&2; exit 3; }
  mkdir -p "$(dirname "$BAK1")" "$(dirname "$BAK2")"
  tar -czf "$BAK1" -C "$(dirname "$DEST")" "$(basename "$DEST")" && cp -p "$BAK1" "$BAK2" \
    || { echo "PROBLEMA: no se pudo respaldar" >&2; exit 3; }
  echo "Respaldo: $BAK1  y  $BAK2"
  for f in "${ARCHIVOS[@]}"; do
    cp "$ORIGEN/$f" "$DEST/$f.nuevo.$$" && mv -f "$DEST/$f.nuevo.$$" "$DEST/$f" \
      || { echo "PROBLEMA copiando $f; restaura con --revertir $BAK1" >&2; exit 4; }
  done
  chmod 700 "$DEST/validate.py"; chmod 600 "$DEST/lista-blanca.json" "$DEST/SKILL.md"
  echo "Instalado. Sin reinicio: la próxima sesión de Hermes ya usa la v2."
  verificar
}

revertir() {
  local bak="${1:-}"; [ -f "$bak" ] || { echo "Uso: $0 --revertir <respaldo.tar.gz>" >&2; exit 2; }
  # Quitar lo que B10 añadió y no estaba en el respaldo; luego restaurar el directorio tal cual
  local base; base="$(basename "$DEST")"
  for f in "${ARCHIVOS[@]}"; do
    tar -tzf "$bak" | grep -qx "$base/$f" || rm -f "$DEST/$f"
  done
  tar -xzpf "$bak" -C "$(dirname "$DEST")" && echo "Restaurado $DEST desde $bak"
}

case "${1:---analizar}" in
  --analizar|"") analizar ;;
  --aplicar)     aplicar ;;
  --verificar)   verificar ;;
  --revertir)    shift; revertir "${1:-}" ;;
  *) sed -n '2,15p' "$0"; exit 1 ;;
esac
