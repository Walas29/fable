#!/usr/bin/env bash
# respaldo-diario.sh — respaldo automático de FABLE (auditoría 16 nov 2026, paso 3). Lo lanza el crontab de Walter cada hora;
# solo trabaja si el último respaldo del disco D tiene más de 20 h (así funciona aunque el portátil esté apagado de noche).
#   1) pone al día la copia de producción (sincronizar-copias.sh: sin secretos) y la guarda en git si cambió;
#   2) copia FABLE al disco D (a-disco-d.sh) y verifica las huellas;
#   3) sube la rama a la copia privada de GitHub (Walas29/fable) con la llave ~/.ssh/fable_github, que solo sirve para ese
#      repositorio y que Hermes no ve (E1 oculta ~/.ssh). Si no hay red, el respaldo en D vale igual y queda PROBLEMA en el registro.
# Nunca borra respaldos viejos. Registro: ~/fable/respaldos/respaldo-diario.log (fuera de git).
set -uo pipefail
REPO="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; LOG="$REPO/respaldos/respaldo-diario.log"
D="${RD_DESTINO:-/mnt/Datos/SuperHermes/respaldos/fable}"; HORAS="${RD_HORAS:-20}"
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
exec 9>"$REPO/respaldos/.respaldo-diario.lock"; flock -n 9 || exit 0          # nunca dos a la vez
ultimo="$(ls -1d "$D"/20??-??-??_???? 2>/dev/null | sort | tail -1)"
# Si lo único que falló fue la subida a GitHub, se reintenta cada hora (sin repetir el respaldo en D).
if [ -z "${RD_FORZAR:-}" ] && tail -1 "$LOG" 2>/dev/null | grep -q "no pude subir a GitHub"; then
  cd "$REPO" || exit 3; rama="$(git symbolic-ref --short HEAD)"
  if timeout 120 git push -q origin "$rama" 2>/dev/null \
     && [ "$(git rev-parse HEAD)" = "$(timeout 60 git ls-remote origin "refs/heads/$rama" | cut -f1)" ]; then
    log "OK reintento: GitHub al día"
  fi
  exit 0
fi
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
case "$v" in TERMINADO*) ;; *) log "PROBLEMA verificando $(basename "$nuevo"): $v"; exit 3;; esac
gh="sin copia remota"
if [ -z "${RD_SIN_REMOTO:-}" ] && git remote get-url origin >/dev/null 2>&1; then
  rama="$(git symbolic-ref --short HEAD)"
  if timeout 120 git push -q origin "$rama" 2>/dev/null \
     && [ "$(git rev-parse HEAD)" = "$(timeout 60 git ls-remote origin "refs/heads/$rama" | cut -f1)" ]; then gh="GitHub al día"
  else log "PROBLEMA: respaldo en D correcto ($(basename "$nuevo")), pero no pude subir a GitHub (¿sin red?)"; exit 4; fi
fi
log "OK $(basename "$nuevo") · $(echo "$s" | tail -1 | grep -o '[0-9]* archivo(s)') sincronizados · $gh"
