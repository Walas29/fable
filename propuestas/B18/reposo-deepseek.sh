#!/usr/bin/env bash
# B18 — Corrige una frase falsa en las instrucciones de la tarea «sesion-reposo».
# Cambia «Nunca DeepSeek.» (Walter nunca lo prohibió) por una regla real: DeepSeek es de pago y
# está autorizado SOLO para Jarvis; la sesión de reposo sigue siendo de costo cero.
# Uso: bash reposo-deepseek.sh [--ensayo | --deshacer]
set -euo pipefail
ID=a1f90b93afa0
JOBS=~/.hermes/cron/jobs.json
BAK=~/.claude/backups
VIEJO='Nunca DeepSeek.'
NUEVO='DeepSeek es de pago y Walter lo autorizó solo para las órdenes de Jarvis: en esta sesión no lo uses.'

prompt_actual() { python3 -c "
import json,sys;d=json.load(open('$JOBS'));d=d['jobs'] if isinstance(d,dict) else d
print(next(j['prompt'] for j in d if j['id']=='$ID'),end='')"; }

if [[ "${1:-}" == "--deshacer" ]]; then
  ult=$(ls -t "$BAK"/reposo-prompt.* 2>/dev/null | head -1) || true
  [[ -z "$ult" ]] && { echo "NO: no hay respaldo del prompt"; exit 1; }
  read -rp "Restaurar el prompt desde $ult? Escribe SI: " r; [[ "$r" == "SI" ]] || exit 2
  hermes cron edit "$ID" --prompt "$(cat "$ult")" >/dev/null
  echo "TERMINADO: prompt restaurado"; exit 0
fi

actual=$(prompt_actual)
n=$(grep -o -F "$VIEJO" <<<"$actual" | wc -l)
if grep -q -F "$NUEVO" <<<"$actual"; then echo "Ya está corregido. Nada que hacer."; exit 0; fi
[[ "$n" -ne 1 ]] && { echo "PROBLEMA: esperaba la frase exactamente 1 vez y aparece $n. No toco nada."; exit 3; }
nuevo=${actual/"$VIEJO"/"$NUEVO"}

echo "Cambio en la tarea sesion-reposo ($ID):"
echo "  ANTES:   $VIEJO"
echo "  DESPUÉS: $NUEVO"
echo "  Nada más cambia (horario, modelo gratis y los otros 7 límites quedan igual)."
[[ "${1:-}" == "--ensayo" ]] && { echo "(ensayo: no se cambió nada)"; exit 0; }

read -rp "¿Aplicar? Escribe SI: " r; [[ "$r" == "SI" ]] || { echo "Cancelado."; exit 2; }
f="$BAK/reposo-prompt.$(date +%Y%m%d-%H%M%S)"; printf '%s' "$actual" > "$f"; chmod 600 "$f"
cp -p "$JOBS" "$BAK/jobs.json.$(date +%Y%m%d-%H%M%S)"
hermes cron edit "$ID" --prompt "$nuevo" >/dev/null

despues=$(prompt_actual)
if [[ "$despues" == "$nuevo" ]]; then
  echo "TERMINADO: prompt corregido y verificado. Respaldo: $f"
  echo "Deshacer: bash ~/fable/propuestas/B18/reposo-deepseek.sh --deshacer"
else
  echo "PROBLEMA: el prompt guardado no coincide. Restaura con --deshacer."; exit 4
fi
