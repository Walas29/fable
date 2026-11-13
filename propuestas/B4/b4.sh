#!/usr/bin/env bash
# B4 — una sola fuente para la clave del api_server (Jarvis lee API_SERVER_KEY de ~/.hermes/.env
# si su hermes.env no trae HERMES_API_KEY).  (FABLE, 13 nov 2026)  NO APLICADO.
# Solo sustituye ~/.openjarvis/hermes_cliente.py. No toca ningún .env: quitar HERMES_API_KEY de
# hermes.env es un paso aparte de Walter (mientras siga ahí, el comportamiento es idéntico al actual).
# Jarvis carga el módulo al arrancar: el cambio entra en el siguiente arranque de Jarvis.
# Subcomandos: --analizar | --aplicar (FABLE_B4_OK=1) | --verificar | --revertir <respaldo>
set -uo pipefail
ORIGEN="$(cd "$(dirname "$0")" && pwd)/hermes_cliente.py"
DEST="${B4_DESTINO:-$HOME/.openjarvis/hermes_cliente.py}"
BASE="$(cd "$(dirname "$0")/../../jarvis" && pwd)/hermes_cliente.py"   # copia fiel del original
PY="${B4_PY:-$HOME/.openjarvis/src/.venv/bin/python}"
BAK="${B4_BAK_DIR:-$HOME/.claude/backups}/hermes_cliente.py.$(date +%Y%m%d-%H%M%S).pre-B4"
analizar() {
  if cmp -s "$DEST" "$ORIGEN"; then echo "Instalado: B4"
  elif cmp -s "$DEST" "$BASE"; then echo "Instalado: original (B4 se puede aplicar)"
  else echo "Instalado: DISTINTO del original auditado -> no aplicar sin revisar"; return 1; fi
}
verificar() {
  cmp -s "$DEST" "$ORIGEN" || { echo "MAL no es la versión B4"; return 1; }
  "$PY" -m py_compile "$DEST" && echo "OK compila" || return 1
  ( cd "$(dirname "$0")" && "$PY" test_b4.py >/dev/null 2>&1 ) && echo "OK pruebas" || { echo "MAL pruebas"; return 1; }
}
aplicar() {
  [ "${FABLE_B4_OK:-}" = 1 ] || { echo "NIVEL 3: requiere FABLE_B4_OK=1" >&2; exit 2; }
  cmp -s "$DEST" "$BASE" || { echo "PROBLEMA: el instalado no es el original auditado" >&2; exit 3; }
  ( cd "$(dirname "$0")" && "$PY" test_b4.py >/dev/null 2>&1 ) || { echo "PROBLEMA: pruebas fallan" >&2; exit 3; }
  mkdir -p "$(dirname "$BAK")" && cp -p "$DEST" "$BAK" || exit 3
  cp "$ORIGEN" "$DEST.nuevo.$$" && chmod --reference="$BAK" "$DEST.nuevo.$$" && mv -f "$DEST.nuevo.$$" "$DEST" || exit 4
  echo "Respaldo: $BAK"; verificar
}
revertir() { [ -f "${1:-}" ] || { echo "Uso: $0 --revertir <respaldo>" >&2; exit 2; }; cp -p "$1" "$DEST" && echo "Restaurado"; }
case "${1:---analizar}" in --analizar) analizar;; --aplicar) aplicar;; --verificar) verificar;; --revertir) shift; revertir "${1:-}";; *) sed -n 2,7p "$0"; exit 1;; esac
