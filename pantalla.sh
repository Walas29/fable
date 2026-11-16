#!/usr/bin/env bash
# pantalla.sh — E2: decide en qué pantalla trabaja Hermes (computer_use y navegador).  (FABLE, 16 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/pantalla.sh propia       Hermes trabaja en su propia ventana (Xephyr :5); no ve ni toca tu escritorio (pide SI)
#   bash ~/fable/pantalla.sh escritorio   vuelve a como estaba: Hermes en tu escritorio real :0 (pide SI)
#   bash ~/fable/pantalla.sh              solo dice cuál está puesta
# Qué cambia: ~/.config/systemd/user/hermes-pantalla.service (nuevo) y el drop-in zz-pantalla-propia.conf del gateway.
# NO toca config.yaml, .env, la caja B20 ni el encierro. Si el gateway no vuelve, deshace, reinicia y sale con PROBLEMA.
set -uo pipefail
AQUI="$HOME/fable/propuestas/B21"; UDIR="${PANTALLA_UNIT_DIR:-$HOME/.config/systemd/user}"; DIR="$UDIR/hermes-gateway.service.d"
SRV="$UDIR/hermes-pantalla.service"; DROP="$DIR/zz-pantalla-propia.conf"; N=:5; SOCK="${PANTALLA_SOCK:-/tmp/.X11-unix/X5}"
SALUD="${PANTALLA_SALUD_URL:-http://127.0.0.1:8642/health}"
problema() { echo "PROBLEMA: $*"; exit "${CODIGO:-5}"; }
salud() { for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "$SALUD")" = 200 ] && return 0; done; return 1; }
reiniciar() { systemctl --user daemon-reload && systemctl --user restart hermes-gateway && salud; }
environ() { local p; p="$(systemctl --user show hermes-gateway -p MainPID --value)"; tr '\0' '\n' < "${PANTALLA_ENVIRON_FILE:-/proc/$p/environ}" 2>/dev/null; }
actual() { [ -f "$DROP" ] && echo propia || echo escritorio; }
ACC="${1:-}"; echo "Pantalla de Hermes ahora: $(actual)"
case "$ACC" in propia|escritorio) ;; "") exit 0;; *) echo "Uso: bash ~/fable/pantalla.sh propia|escritorio"; exit 2;; esac
[ "$(actual)" = "$ACC" ] && { echo "Ya estaba en «$ACC». Nada cambió."; exit 0; }

if [ "$ACC" = propia ]; then
  [ -x "${PANTALLA_XEPHYR:-/usr/bin/Xephyr}" ] || { CODIGO=3 problema "falta Xephyr. Nada cambió."; }
  [ -e "$SOCK" ] && ! systemctl --user is-active -q hermes-pantalla && { CODIGO=3 problema "la pantalla $N ya la usa otro programa. Nada cambió."; }
fi
a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
[ "${a:-1}" = 0 ] || { CODIGO=3 problema "Hermes está trabajando (${a:-?} agente/s). Intente luego. Nada cambió."; }
read -r -p "Escriba SI para continuar (reinicia el gateway; Jarvis queda unos segundos sin Hermes): " r; [ "$r" = "SI" ] || { echo "Cancelado. Nada cambió."; exit 0; }

if [ "$ACC" = escritorio ]; then
  mv "$DROP" "$DROP.retirado.$(date +%Y%m%d-%H%M%S)" || { CODIGO=4 problema "no pude retirar $DROP."; }
  reiniciar || { CODIGO=6 problema "volví al escritorio pero el gateway no vuelve. Revise: systemctl --user status hermes-gateway"; }
  systemctl --user stop hermes-pantalla 2>/dev/null
  echo "TERMINADO: Hermes vuelve a trabajar en tu escritorio real (:0)."; exit 0
fi

# El vigilante de Hermes congela la autonomía ante un servicio nuevo: se acepta ANTES de crearlo (si no, sale sin tocar nada).
aceptar() { if [ -n "${PANTALLA_ACEPTAR:-}" ]; then "$PANTALLA_ACEPTAR" "$@"; else /usr/bin/python3 -I "$HOME/fable/propuestas/comun/aceptar_unidad.py" "$@"; fi; }
aceptar hermes-pantalla.service \
  || { CODIGO=3 problema "no pude registrar el servicio en el vigilante de Hermes. Nada cambió."; }
mkdir -p "$DIR" && install -m 644 "$AQUI/hermes-pantalla.service" "$SRV" && systemctl --user daemon-reload \
  && systemctl --user start hermes-pantalla || { CODIGO=4 problema "no pude arrancar la pantalla propia. Revise: systemctl --user status hermes-pantalla"; }
for _ in $(seq 1 10); do [ -e "$SOCK" ] && break; sleep 1; done
[ -e "$SOCK" ] || { systemctl --user stop hermes-pantalla; CODIGO=4 problema "la pantalla propia no abrió. El gateway no se tocó."; }
echo "Pantalla propia abierta (ventana «Hermes — pantalla propia»)."
tmp="$DROP.tmp.$$"; cp "$AQUI/zz-pantalla-propia.conf" "$tmp" && mv "$tmp" "$DROP" || { rm -f "$tmp"; CODIGO=4 problema "no pude escribir $DROP."; }
deshacer() { mv "$DROP" "$DROP.fallido.$(date +%Y%m%d-%H%M%S)"; if reiniciar; then systemctl --user stop hermes-pantalla; CODIGO=5 problema "$1; volví al escritorio y el gateway funciona como antes."; else CODIGO=6 problema "$1; deshice el cambio pero el gateway no vuelve. Revise: systemctl --user status hermes-gateway"; fi; }
reiniciar || deshacer "el gateway no arrancó con la pantalla propia"
environ | grep -qx "DISPLAY=$N" || deshacer "el gateway arrancó sin DISPLAY=$N"
echo "Gateway arriba (/health 200) usando la pantalla propia $N."
echo "TERMINADO. Comprueba: pídele a Jarvis «abre el navegador en wikipedia.org y dime el título». Debe abrirse DENTRO de la ventana «Hermes — pantalla propia», no en tu escritorio."
echo "Vuelta atrás: bash ~/fable/pantalla.sh escritorio"
