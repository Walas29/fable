#!/usr/bin/env bash
# B6 — retirar el Jarvis viejo (~/jarvis_voz.py, 1 nov, sin Hermes).  (FABLE, 13 nov 2026)  NO APLICADO.
# Mueve, no borra. El venv ~/.openjarvis/.venv NO se toca: lo usa el comando oficial `jarvis`
# (~/.local/bin/jarvis -> jarvis-wrapper.sh) y ocupa 390 MB, no 1 GB como estimé el 12 nov.
# Subcomandos: --analizar | --aplicar (FABLE_B6_OK=1) | --revertir
set -uo pipefail
VIEJO="${B6_VIEJO:-$HOME/jarvis_voz.py}"
DEST="${B6_BAK_DIR:-$HOME/.claude/backups}/jarvis-duplicados"
analizar() {
  [ -f "$VIEJO" ] && echo "Existe $VIEJO ($(stat -c '%y' "$VIEJO" | cut -c1-10))" || echo "Ya no existe $VIEJO"
  echo "Referencias al archivo viejo en arranques (debe salir vacío):"
  grep -rlE "(^|[ \"'=])(~|\\\$HOME|$HOME)/jarvis_voz\.py" ~/.config/autostart ~/.config/systemd ~/.local/bin ~/jarvis.sh ~/.openjarvis/jarvis.sh 2>/dev/null
  crontab -l 2>/dev/null | grep -F "$VIEJO"
  pgrep -af "python[^ ]* $VIEJO" || echo "  ningún proceso lo está usando"
}
aplicar() {
  [ "${FABLE_B6_OK:-}" = 1 ] || { echo "NIVEL 3: requiere FABLE_B6_OK=1" >&2; exit 2; }
  [ -f "$VIEJO" ] || { echo "Nada que mover"; exit 0; }
  pgrep -f "python[^ ]* $VIEJO" >/dev/null && { echo "PROBLEMA: está en ejecución" >&2; exit 3; }
  mkdir -p "$DEST" && mv -n "$VIEJO" "$DEST/" && echo "Movido a $DEST/"
}
revertir() { mv -n "$DEST/$(basename "$VIEJO")" "$VIEJO" && echo "Devuelto a $VIEJO"; }
case "${1:---analizar}" in --analizar) analizar;; --aplicar) aplicar;; --revertir) revertir;; *) sed -n 2,5p "$0"; exit 1;; esac
