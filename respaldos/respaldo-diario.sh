#!/usr/bin/env bash
# respaldo-diario.sh — respaldo automático de FABLE (auditoría 16 nov 2026, paso 3). Lo lanza el crontab de Walter cada hora;
# solo trabaja si el último respaldo del disco D tiene más de 20 h (así funciona aunque el portátil esté apagado de noche).
#   1) pone al día la copia de producción (sincronizar-copias.sh: sin secretos) y la guarda en git si cambió;
#   2) copia FABLE al disco D (a-disco-d.sh) y verifica las huellas.
# Nunca borra respaldos viejos. Registro: ~/fable/respaldos/respaldo-diario.log (fuera de git).
set -uo pipefail
REPO="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; LOG="$REPO/respaldos/respaldo-diario.log"
D="${RD_DESTINO:-/mnt/Datos/SuperHermes/respaldos/fable}"; HORAS="${RD_HORAS:-20}"
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
exec 9>"$REPO/respaldos/.respaldo-diario.lock"; flock -n 9 || exit 0          # nunca dos a la vez
ultimo="$(ls -1d "$D"/20??-??-??_???? 2>/dev/null | sort | tail -1)"
if [ -n "$ultimo" ] && [ -z "${RD_FORZAR:-}" ]; then
  edad=$(( ($(date +%s) - $(stat -c %Y "$ultimo")) / 3600 )); [ "$edad" -lt "$HORAS" ] && exit 0
fi
mountpoint -q /mnt/Datos 2>/dev/null || [ -n "${RD_DESTINO:-}" ] || { log "PROBLEMA: el disco D no está montado"; exit 3; }
s="$(bash "$REPO/respaldos/sincronizar-copias.sh" 2>&1)"; rc=$?
[ $rc = 0 ] || { log "PROBLEMA sincronizando: $(echo "$s" | tail -1)"; exit 3; }
cd "$REPO" || exit 3
if [ -n "$(git status --porcelain)" ]; then
  git add -A && git commit -qm "Respaldo automático: copia de producción al día ($(date '+%F %H:%M'))" \
    || { log "PROBLEMA: git commit falló"; exit 3; }
fi
o="$(bash "$REPO/respaldos/a-disco-d.sh" 2>&1)"; rc=$?
nuevo="$(ls -1d "$D"/20??-??-??_???? 2>/dev/null | sort | tail -1)"
[ $rc = 0 ] || { log "PROBLEMA en a-disco-d (código $rc): $(echo "$o" | grep -m1 PROBLEMA)"; exit 3; }
v="$(bash "$REPO/respaldos/a-disco-d.sh" --verificar "$(basename "$nuevo")" 2>&1 | tail -1)"
case "$v" in TERMINADO*) log "OK $(basename "$nuevo") · $(echo "$s" | tail -1 | grep -o '[0-9]* archivo(s)') sincronizados";;
  *) log "PROBLEMA verificando $(basename "$nuevo"): $v"; exit 3;; esac
