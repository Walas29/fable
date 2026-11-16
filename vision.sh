#!/usr/bin/env bash
# vision.sh — E6: Hermes recupera la visión (vision_analyze, browser_vision) con un modelo GRATIS.  (FABLE, 16 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/vision.sh activar   añade auxiliary.vision = nvidia/nemotron-3.5-super-vl:free (pide SI)
#   bash ~/fable/vision.sh quitar    vuelve a como está hoy: sin visión (pide SI)
# Probado 16 nov: el modelo describió bien una imagen en 3,5 s; con el cambio check_vision_requirements pasa de False a True.
# Privacidad: las imágenes que Hermes mire (su pantalla propia :5, capturas, fotos que usted le pase) van a Nvidia vía OpenRouter.
# Garantías: no informa éxito si algún paso falla; si el gateway no vuelve, restaura el respaldo, reinicia y sale con PROBLEMA.
set -uo pipefail
P="$HOME/fable/propuestas"; CFG="${E6_CONFIG:-$HOME/.hermes/config.yaml}"; BAKDIR="${E6_BAK_DIR:-$HOME/.claude/backups}"; PRUEBA="${E6_PRUEBA:-}"
PY=/usr/bin/python3; PARCHE="$P/E6/vision_parche.py"; SALUD="${E6_SALUD_URL:-http://127.0.0.1:8642/health}"
case "${1:-}" in activar) ACC=aplicar;; quitar) ACC=quitar;; *) echo "Uso: bash ~/fable/vision.sh activar|quitar"; exit 2;; esac
problema() { echo "PROBLEMA: $*"; exit "${CODIGO:-5}"; }

[ -L "$CFG" ] && { CODIGO=3 problema "el config es un enlace simbólico; no lo toco."; }
[ -f "$CFG" ] && [ -r "$CFG" ] || { CODIGO=3 problema "no encuentro o no puedo leer $CFG. Nada cambió."; }
est="$($PY -I "$PARCHE" estado "$CFG")" || { CODIGO=3 problema "no pude leer el estado. Nada cambió."; }
echo "Estado: $est · acción: $ACC"
$PY -I "$PARCHE" comprobar "$CFG" >/dev/null || { CODIGO=3 problema "el config actual no es válido o está inconsistente. Nada cambió."; }
if { [ "$ACC" = aplicar ] && [ "$est" = puesto ]; } || { [ "$ACC" = quitar ] && [ "$est" = ausente ]; }; then echo "Ya estaba así. Nada cambió."; exit 0; fi

if [ -z "$PRUEBA" ]; then
  a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
  [ "${a:-1}" = 0 ] || { CODIGO=3 problema "Hermes está trabajando (${a:-?} agente/s). Intente luego. Nada cambió."; }
  # Una tarea en curso = un worker de cron con algún proceso que NO sea el navegador sobrante (browser_harness/Chromium queda vivo al terminar).
  cron_trabajando() { local u cg p; for u in $(systemctl --user list-units --type=scope --state=running --no-legend --plain 2>/dev/null | awk '/hermes-worker-cron-/{print $1}'); do
      cg="$(systemctl --user show "$u" -p ControlGroup --value)"; for p in $(cat "/sys/fs/cgroup$cg/cgroup.procs" 2>/dev/null); do
        tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null | grep -qE 'browser_harness|chrome' || return 0; done; done; return 1; }
  cron_trabajando && { CODIGO=3 problema "hay una tarea programada en curso. Intente luego. Nada cambió."; }
  read -r -p "Escriba SI para continuar: " r; [ "$r" = "SI" ] || { echo "Cancelado. Nada cambió."; exit 0; }
fi

bak="$BAKDIR/config.yaml.$(date +%Y%m%d-%H%M%S).pre-E6-$ACC"
mkdir -p "$BAKDIR" && cp -p "$CFG" "$bak" && cmp -s "$CFG" "$bak" || { CODIGO=3 problema "no pude hacer un respaldo verificado. Nada cambió."; }
chmod 600 "$bak"
restaurar() { cp -p "$bak" "$CFG" && cmp -s "$bak" "$CFG" && echo "Config restaurado desde $bak" || echo "¡ATENCIÓN! no pude restaurar: copie a mano $bak sobre $CFG"; }

$PY -I "$PARCHE" "$ACC" "$CFG" || { restaurar; CODIGO=4 problema "el parche falló."; }
$PY -I "$PARCHE" comprobar "$CFG" >/dev/null || { restaurar; CODIGO=4 problema "el resultado no pasa la comprobación."; }
v="$(HERMES_CONFIG="$CFG" CV_BUZON= CV_LOG=/dev/null CV_ESTADO= $PY -I "$P/config-validator/validate.py" --sin-buzon --sin-log 2>&1 >/dev/null)"; rc=$?
if [ $rc -ne 0 ] || echo "$v" | grep -q '  - FALLO'; then
  echo "$v" | grep -E '  - FALLO|Error|Traceback' | head -5 | cut -c1-140; restaurar; CODIGO=4 problema "el validador no lo aceptó (código $rc)."
fi
echo "Respaldo: $bak"

salud() { for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "$SALUD")" = 200 ] && return 0; done; return 1; }
if [ -z "$PRUEBA" ]; then
  $PY "$P/comun/aceptar_config.py" || { restaurar; CODIGO=4 problema "el auditor no aceptó el cambio; config restaurado (gateway sin reiniciar)."; }
  if systemctl --user restart hermes-gateway && salud; then
    echo "Gateway arriba (/health 200)"
  else
    echo "El gateway no volvió con el cambio. Deshago..."; restaurar
    $PY "$P/comun/aceptar_config.py" >/dev/null 2>&1
    if systemctl --user restart hermes-gateway && salud; then CODIGO=5 problema "el gateway no arrancó con el cambio; volví al config anterior y el gateway funciona."
    else CODIGO=6 problema "el gateway no arranca ni con el config anterior. Revise: systemctl --user status hermes-gateway"; fi
  fi
fi
if [ "$ACC" = aplicar ]; then
  echo "TERMINADO: visión activada. Prueba: pídale a Jarvis «abre wikipedia.org y dime qué imagen ves en la portada»."
else
  echo "TERMINADO: visión quitada; Hermes vuelve a no ver imágenes."
fi
