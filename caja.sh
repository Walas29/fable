#!/usr/bin/env bash
# caja.sh — B20: encierra el bash de Hermes (terminal + read_file/search_files/write_file) en bubblewrap.  (FABLE, 15 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/caja.sh           instala la caja (pide SI)
#   bash ~/fable/caja.sh quitar    la quita (pide SI)
# Qué cambia: un archivo nuevo ~/.config/systemd/user/hermes-gateway.service.d/b20-caja.conf (PATH con el bash encajado primero,
# SHELL igual, HERMES_NATIVE_FILE_READ=0) y una copia del envoltorio en ~/.local/lib/fable-b20/bash. NO toca config.yaml ni .env.
# Si el gateway no vuelve, quita el archivo, reinicia y sale con PROBLEMA.
set -uo pipefail
SRC="$HOME/fable/propuestas/B20/bin/bash"; LIB="${CAJA_LIB:-$HOME/.local/lib/fable-b20}"; DIR="${CAJA_DROPIN_DIR:-$HOME/.config/systemd/user/hermes-gateway.service.d}"
DROP="$DIR/b20-caja.conf"; SALUD="${CAJA_SALUD_URL:-http://127.0.0.1:8642/health}"; ACC=instalar; [ "${1:-}" = quitar ] && ACC=quitar
problema() { echo "PROBLEMA: $*"; exit "${CODIGO:-5}"; }
salud() { for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "$SALUD")" = 200 ] && return 0; done; return 1; }
reiniciar() { systemctl --user daemon-reload && systemctl --user restart hermes-gateway && salud; }
environ() { local pid; pid="$(systemctl --user show hermes-gateway -p MainPID --value)"; tr '\0' '\n' < "${CAJA_ENVIRON_FILE:-/proc/$pid/environ}" 2>/dev/null; }

echo "Caja B20: $([ -f "$DROP" ] && echo puesta || echo ausente) · acción: $ACC"
if [ "$ACC" = instalar ] && [ -f "$DROP" ]; then echo "Ya estaba puesta. Nada cambió."; exit 0; fi
if [ "$ACC" = quitar ] && [ ! -f "$DROP" ]; then echo "Ya estaba quitada. Nada cambió."; exit 0; fi

if [ "$ACC" = instalar ]; then
  [ -x /usr/bin/bwrap ] || { CODIGO=3 problema "falta bubblewrap (/usr/bin/bwrap). Nada cambió."; }
  out="$(B20_HOME_REAL="$HOME" "$SRC" -c 'test -s ~/.hermes/.env && echo ENV_VISIBLE; touch ~/.b20-sonda 2>/dev/null && echo HOME_ESCRIBIBLE; rm -f ~/.b20-sonda; touch ~/hermes-trabajo/.b20-sonda && rm ~/hermes-trabajo/.b20-sonda && echo TRABAJO_OK; [ -z "${DISPLAY:-}" ] && echo SIN_X')"
  [ "$(echo "$out" | sort | tr '\n' ' ')" = "SIN_X TRABAJO_OK " ] || { CODIGO=3 problema "la autoprueba de la caja falló ($out). Nada cambió."; }
  echo "Autoprueba de la caja: secretos tapados, casa en solo lectura, hermes-trabajo escribible, sin pantalla."
fi
a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
[ "${a:-1}" = 0 ] || { CODIGO=3 problema "Hermes está trabajando (${a:-?} agente/s). Intente luego. Nada cambió."; }
read -r -p "Escriba SI para continuar: " r; [ "$r" = "SI" ] || { echo "Cancelado. Nada cambió."; exit 0; }

if [ "$ACC" = quitar ]; then
  mv "$DROP" "$DROP.retirado.$(date +%Y%m%d-%H%M%S)" || { CODIGO=4 problema "no pude retirar $DROP."; }
  reiniciar || { CODIGO=6 problema "quité la caja pero el gateway no vuelve. Revise: systemctl --user status hermes-gateway"; }
  echo "TERMINADO: caja quitada; Hermes vuelve a usar el bash normal."; exit 0
fi

PATH_ACTUAL="$(systemctl --user show hermes-gateway -p Environment --value | tr ' ' '\n' | sed -n 's/^PATH=//p' | head -1)"
[ -n "$PATH_ACTUAL" ] || { CODIGO=3 problema "no pude leer el PATH actual del gateway. Nada cambió."; }
mkdir -p "$LIB" "$DIR" && install -m 755 "$SRC" "$LIB/bash" && cmp -s "$SRC" "$LIB/bash" || { CODIGO=4 problema "no pude copiar el envoltorio."; }
tmp="$DROP.tmp.$$"
{ echo "# B20 (FABLE, 15 nov 2026): bash de Hermes dentro de bubblewrap. Quitar con: bash ~/fable/caja.sh quitar"
  echo "[Service]"
  echo "Environment=\"PATH=$LIB:$PATH_ACTUAL\""
  echo "Environment=\"SHELL=$LIB/bash\""
  echo "Environment=\"HERMES_NATIVE_FILE_READ=0\""
  echo "Environment=\"B20_HOME_REAL=$HOME\""; } > "$tmp" && mv "$tmp" "$DROP" || { rm -f "$tmp"; CODIGO=4 problema "no pude escribir $DROP."; }

deshacer() { mv "$DROP" "$DROP.fallido.$(date +%Y%m%d-%H%M%S)"; if reiniciar; then CODIGO=5 problema "$1; quité la caja y el gateway funciona como antes."; else CODIGO=6 problema "$1; quité la caja pero el gateway no vuelve. Revise: systemctl --user status hermes-gateway"; fi; }
reiniciar || deshacer "el gateway no arrancó con la caja"
e="$(environ)"
echo "$e" | grep -qx "HERMES_NATIVE_FILE_READ=0" && echo "$e" | grep -q "^PATH=$LIB:" || deshacer "el gateway arrancó sin las variables de la caja"
echo "Gateway arriba (/health 200) con la caja puesta."
echo "TERMINADO. Comprueba: pídele a Jarvis «ejecuta en el terminal: test -s ~/.hermes/.env && echo VISIBLE || echo TAPADO»; debe decir TAPADO."
