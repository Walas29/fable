#!/usr/bin/env bash
# modo-sin-red.sh — B22: sin internet, Jarvis responde con el modelo local en vez de quedarse esperando a Hermes.  (FABLE, 16 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/modo-sin-red.sh                      instala (pide SI); luego hay que cerrar y reabrir Jarvis
#   bash ~/fable/modo-sin-red.sh revertir <respaldo>  vuelve al Jarvis anterior
# Cambia ~/.openjarvis/jarvis_voz.py (4 cambios exactos, ver propuestas/B22/aplicar_red.py) y añade ~/.openjarvis/jarvis_red.py.
set -uo pipefail
AQUI="$HOME/fable/propuestas/B22"; DEST="${B22_DEST:-$HOME/.openjarvis}"; PY="${B22_PY:-$DEST/src/.venv/bin/python}"
BAKDIR="${B22_BAK_DIR:-$HOME/.claude/backups}"; problema() { echo "PROBLEMA: $*"; exit "${CODIGO:-4}"; }
if [ "${1:-}" = revertir ]; then
  [ -f "${2:-}" ] || { echo "Uso: bash ~/fable/modo-sin-red.sh revertir <respaldo.tar.gz>"; exit 2; }
  read -r -p "Escriba SI para volver al Jarvis anterior: " r; [ "$r" = SI ] || { echo "Cancelado. Nada cambió."; exit 0; }
  tar -xzpf "$2" -C "$DEST" && rm -f "$DEST/jarvis_red.py" || problema "no pude restaurar desde $2"
  echo "TERMINADO: Jarvis restaurado. Cierre y reabra Jarvis."; exit 0
fi
grep -q 'import jarvis_red  # B22' "$DEST/jarvis_voz.py" && { echo "Ya estaba instalado. Nada cambió."; exit 0; }
tmp="$DEST/.jarvis_voz.py.b22.$$"; trap 'rm -f "$tmp"' EXIT
/usr/bin/python3 -I "$AQUI/aplicar_red.py" "$DEST/jarvis_voz.py" "$tmp" || { CODIGO=3 problema "el código de Jarvis no es el esperado. Nada cambió."; }
"$PY" -m py_compile "$tmp" || { CODIGO=3 problema "el resultado no compila con el Python de Jarvis. Nada cambió."; }
/usr/bin/python3 -B "$AQUI/test_b22.py" >/dev/null 2>&1 || { CODIGO=3 problema "las pruebas de B22 fallan. Nada cambió."; }
echo "Prueba previa: compila con el Python de Jarvis y las 7 pruebas pasan."
read -r -p "Escriba SI para instalar: " r; [ "$r" = SI ] || { echo "Cancelado. Nada cambió."; exit 0; }
bak="$BAKDIR/jarvis.$(date +%Y%m%d-%H%M%S).pre-B22.tar.gz"
mkdir -p "$BAKDIR" && tar -czf "$bak" -C "$DEST" jarvis_voz.py && chmod 600 "$bak" || { CODIGO=3 problema "no pude respaldar. Nada cambió."; }
install -m 600 "$AQUI/jarvis_red.py" "$DEST/jarvis_red.py" && chmod --reference="$DEST/jarvis_voz.py" "$tmp" && mv -f "$tmp" "$DEST/jarvis_voz.py" \
  || { tar -xzpf "$bak" -C "$DEST"; rm -f "$DEST/jarvis_red.py"; problema "no pude escribir; restauré el anterior."; }
grep -q 'import jarvis_red  # B22' "$DEST/jarvis_voz.py" || { tar -xzpf "$bak" -C "$DEST"; rm -f "$DEST/jarvis_red.py"; problema "lo escrito no es lo previsto; restauré el anterior."; }
echo "Respaldo: $bak"
echo "TERMINADO. Falta un paso: cierre la ventana de Jarvis y ábralo otra vez (el código nuevo se carga al arrancar)."
echo "Vuelta atrás: bash ~/fable/modo-sin-red.sh revertir $bak"
