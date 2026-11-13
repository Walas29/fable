#!/usr/bin/env bash
# B7 — chequeo de salud de FABLE cada hora como cron `no_agent` de Hermes, con aviso a Jarvis.  (FABLE, 13 nov 2026)
#
# Instala ~/.hermes/scripts/salud_fable_jarvis.py (lee ~/fable/fable/salud/chequeo.py, SOLO LECTURA)
# y crea el trabajo:  hermes cron add "0 * * * *" --name salud-fable --script salud_fable_jarvis.py --no-agent --deliver local
# Sin modelo (no_agent): costo cero, no consume cupo de ningún proveedor.
# Antirrepetición: avisa a Jarvis solo con hallazgos NUEVOS, CRÍTICO cada 6 h y "volvió a OK" una vez.
# Efecto esperado del auditor: un aviso (leve) "Tarea programada nueva: salud-fable". No congela nada.
#
# Subcomandos: --analizar | --aplicar (FABLE_B7_OK=1) | --verificar | --revertir
# B7_SCRIPTS / B7_HERMES / B7_JOBS permiten probar con copias y un `hermes` simulado.
set -uo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
SCRIPTS="${B7_SCRIPTS:-$HOME/.hermes/scripts}"
HERMES_BIN="${B7_HERMES:-$HOME/.local/bin/hermes}"
JOBS="${B7_JOBS:-$HOME/.hermes/cron/jobs.json}"
NOMBRE=salud-fable
SCRIPT=salud_fable_jarvis.py
HORARIO="0 * * * *"
FECHA="$(date +%Y%m%d-%H%M%S)"
BAKDIR="${B7_BAK_DIR:-$HOME/.claude/backups}"

id_trabajo() { python3 -I - "$JOBS" "$NOMBRE" <<'PY'
import json, sys
try:
    j = json.load(open(sys.argv[1])); jobs = j["jobs"] if isinstance(j, dict) else j
except (OSError, ValueError):
    jobs = []
print(" ".join(x["id"] for x in jobs if x.get("name") == sys.argv[2]))
PY
}

analizar() {
  echo "== B7 · Análisis — $(date '+%Y-%m-%d %H:%M') =="
  if [ -f "$SCRIPTS/$SCRIPT" ]; then
    cmp -s "$AQUI/$SCRIPT" "$SCRIPTS/$SCRIPT" && echo "Script: instalado (igual)" || echo "Script: EXISTE Y ES DISTINTO"
  else echo "Script: no instalado"; fi
  local id; id="$(id_trabajo)"; echo "Trabajo '$NOMBRE': ${id:-no existe}"
  echo "Comando que se ejecutará: $HERMES_BIN cron add \"$HORARIO\" --name $NOMBRE --script $SCRIPT --no-agent --deliver local"
  ( cd "$AQUI" && python3 test_salud_b7.py >/dev/null 2>&1 ) && echo "Pruebas B7: OK" || echo "Pruebas B7: FALLAN"
}

verificar() {
  echo "--- Verificación B7 ---"
  local ok=0 id tmp
  cmp -s "$AQUI/$SCRIPT" "$SCRIPTS/$SCRIPT" && echo "OK  script instalado" || { echo "MAL script"; ok=1; }
  id="$(id_trabajo)"
  if [ -n "$id" ] && [ "$(echo "$id" | wc -w)" = 1 ]; then echo "OK  trabajo $NOMBRE ($id)"; else echo "MAL trabajo '$NOMBRE': '${id}'"; ok=1; fi
  # Ejecución real del script instalado, con buzón y estado temporales (no avisa a Jarvis)
  tmp="$(mktemp -d)"
  if FABLE_B7_BUZON="$tmp/buzon" FABLE_B7_ESTADO="$tmp/estado.json" FABLE_B7_INFORMES="$tmp/inf" python3 -I "$SCRIPTS/$SCRIPT" >"$tmp/out" 2>&1; then
    echo "OK  ejecución en seco: $(cat "$tmp/out")"
  else echo "MAL ejecución en seco: $(tail -1 "$tmp/out")"; ok=1; fi
  rm -r -- "$tmp"
  [ "$ok" -eq 0 ] && echo "OK B7 (primer aviso real: al cumplirse la próxima hora en punto)" || echo "ATENCIÓN B7: revisar"
  return "$ok"
}

aplicar() {
  [ "${FABLE_B7_OK:-}" = 1 ] || { echo "NIVEL 3: aplicar B7 requiere FABLE_B7_OK=1 (autorización de Walter)." >&2; exit 2; }
  [ -x "$HERMES_BIN" ] || { echo "PROBLEMA: no encuentro $HERMES_BIN" >&2; exit 3; }
  [ -z "$(id_trabajo)" ] || { echo "PROBLEMA: ya existe un trabajo '$NOMBRE'; nada que hacer (usa --verificar)." >&2; exit 3; }
  ( cd "$AQUI" && python3 test_salud_b7.py >/dev/null 2>&1 ) || { echo "PROBLEMA: las pruebas de B7 fallan; no se instala." >&2; exit 3; }
  if [ -f "$SCRIPTS/$SCRIPT" ] && ! cmp -s "$AQUI/$SCRIPT" "$SCRIPTS/$SCRIPT"; then
    mkdir -p "$BAKDIR"; cp -p "$SCRIPTS/$SCRIPT" "$BAKDIR/$SCRIPT.$FECHA.pre-B7"; echo "Respaldo del script previo: $BAKDIR/$SCRIPT.$FECHA.pre-B7"
  fi
  cp "$AQUI/$SCRIPT" "$SCRIPTS/$SCRIPT.b7tmp" && chmod 700 "$SCRIPTS/$SCRIPT.b7tmp" && mv -f "$SCRIPTS/$SCRIPT.b7tmp" "$SCRIPTS/$SCRIPT" \
    || { echo "PROBLEMA copiando el script" >&2; exit 4; }
  "$HERMES_BIN" cron add "$HORARIO" --name "$NOMBRE" --script "$SCRIPT" --no-agent --deliver local \
    || { echo "PROBLEMA: 'hermes cron add' falló; el script quedó copiado (inofensivo sin trabajo). Revertir: $0 --revertir" >&2; exit 4; }
  verificar
}

revertir() {
  local id; id="$(id_trabajo)"
  for i in $id; do "$HERMES_BIN" cron remove "$i" && echo "Trabajo $i eliminado"; done
  if [ -f "$SCRIPTS/$SCRIPT" ]; then
    mkdir -p "$BAKDIR"; mv "$SCRIPTS/$SCRIPT" "$BAKDIR/$SCRIPT.$FECHA.retirado-B7" && echo "Script movido a $BAKDIR (no borrado)"
  fi
  local prev; prev="$(ls -t "$BAKDIR/$SCRIPT".*.pre-B7 2>/dev/null | head -1)"
  [ -n "$prev" ] && echo "Había un script previo respaldado: $prev (restáuralo a mano si lo quieres)"
  return 0
}

case "${1:---analizar}" in
  --analizar|"") analizar ;;
  --aplicar)     aplicar ;;
  --verificar)   verificar ;;
  --revertir)    revertir ;;
  *) sed -n '2,13p' "$0"; exit 1 ;;
esac
