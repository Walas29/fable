#!/usr/bin/env bash
# B14 — Jarvis deja de esperar sin límite a un Hermes mudo, y pone el árbitro de FABLE delante de los
# permisos.  (FABLE, 14 nov 2026)
# Sustituye DOS archivos de Jarvis: ~/.openjarvis/hermes_runs.py y ~/.openjarvis/jarvis_voz.py.
# Solo se aplica si los instalados son idénticos a la copia auditada (~/fable/jarvis). Jarvis carga su
# código al arrancar: el cambio entra cuando Walter cierra la ventana de Jarvis y la vuelve a abrir.
# Subcomandos: --analizar (defecto) | --aplicar (FABLE_B14_OK=1) | --verificar | --revertir <respaldo.tar.gz>
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
BASE="$(cd "$AQUI/../../jarvis" && pwd)"
DEST="${B14_DESTINO:-$HOME/.openjarvis}"
PY="${B14_PY:-$HOME/.openjarvis/src/.venv/bin/python}"
BAK="${B14_BAK_DIR:-$HOME/.claude/backups}/jarvis.$(date +%Y%m%d-%H%M%S).pre-B14.tar.gz"
ARCH=(hermes_runs.py jarvis_voz.py)
estado() {  # nuevo | original | distinto
  local n=0 o=0; for f in "${ARCH[@]}"; do cmp -s "$DEST/$f" "$AQUI/$f" && n=$((n+1)); cmp -s "$DEST/$f" "$BASE/$f" && o=$((o+1)); done
  [ $n -eq ${#ARCH[@]} ] && echo nuevo && return; [ $o -eq ${#ARCH[@]} ] && echo original && return; echo distinto
}
analizar() { echo "== B14 · $(date '+%Y-%m-%d %H:%M') · destino $DEST =="; case "$(estado)" in
  nuevo) echo "Estado: B14 instalado.";; original) echo "Estado: original auditado (B14 se puede aplicar).";;
  *) echo "Estado: los archivos NO coinciden con la copia auditada: no aplicar sin revisar.";; esac
  pgrep -f "jarvis_voz.py" >/dev/null && echo "Jarvis está en marcha: el cambio entra al reabrirlo." || echo "Jarvis no está en marcha."; }
verificar() {
  [ "$(estado)" = nuevo ] || { echo "MAL no está instalado B14"; return 1; }
  "$PY" -m py_compile "$DEST/hermes_runs.py" "$DEST/jarvis_voz.py" && echo "OK  compila con el Python de Jarvis" || return 1
  [ -f "$HOME/fable/fable/arbitro/arbitro.py" ] && echo "OK  árbitro disponible" || echo "AVISO: sin árbitro; Jarvis preguntará como siempre"
  echo "OK B14"
}
aplicar() {
  [ "${FABLE_B14_OK:-}" = 1 ] || { echo "NIVEL 3: requiere FABLE_B14_OK=1 (autorización de Walter)." >&2; exit 2; }
  [ "$(estado)" = original ] || { echo "PROBLEMA: lo instalado no es el original auditado ($(estado))." >&2; exit 3; }
  ( cd "$AQUI" && "$PY" -B test_b14.py >/dev/null 2>&1 ) || { echo "PROBLEMA: test_b14.py falla; no se instala." >&2; exit 3; }
  mkdir -p "$(dirname "$BAK")" && tar -czf "$BAK" -C "$DEST" "${ARCH[@]}" || { echo "PROBLEMA: no se pudo respaldar" >&2; exit 3; }
  for f in "${ARCH[@]}"; do cp "$AQUI/$f" "$DEST/$f.b14.$$" && chmod --reference="$DEST/$f" "$DEST/$f.b14.$$" && mv -f "$DEST/$f.b14.$$" "$DEST/$f" || { echo "PROBLEMA con $f; revertir: $0 --revertir $BAK" >&2; exit 4; }; done
  echo "Respaldo: $BAK"; verificar
  echo "Para que entre en uso: cierre la ventana de JARVIS y ábrala de nuevo (bash ~/.openjarvis/jarvis.sh)."
}
revertir() { [ -f "${1:-}" ] || { echo "Uso: $0 --revertir <respaldo.tar.gz>" >&2; exit 2; }; tar -xzpf "$1" -C "$DEST" && echo "Restaurado $DEST desde $1 (reabrir Jarvis)"; }
case "${1:---analizar}" in --analizar) analizar;; --aplicar) aplicar;; --verificar) verificar;; --revertir) shift; revertir "${1:-}";; *) sed -n 2,7p "$0"; exit 1;; esac
