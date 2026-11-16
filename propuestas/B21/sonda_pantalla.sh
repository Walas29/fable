#!/usr/bin/env bash
# E2: abre una pantalla Xephyr temporal, pone un reloj dentro y comprueba que cua-driver (computer_use) la ve y solo la ve a ella.
# Casa temporal para el driver (no toca el de Hermes). Cierra todo al terminar.
D="${CUA:-$HOME/.hermes/tools/cua-driver-0.21.0-linux-x64/cua-driver}"; N="${PANTALLA:-:7}"
T=$(mktemp -d -p "$HOME/hermes-trabajo" .e2-XXXX); XP=; CP=; SP=
fin(){ [ -n "$SP" ] && kill "$SP" 2>/dev/null; [ -n "$CP" ] && kill "$CP" 2>/dev/null; [ -n "$XP" ] && kill "$XP" 2>/dev/null; wait 2>/dev/null; rm -rf "$T"; }
trap fin EXIT
Xephyr "$N" -screen 1024x700 -nolisten tcp -br >"$T/x.log" 2>&1 & XP=$!; sleep 2
DISPLAY="$N" xclock >/dev/null 2>&1 & CP=$!; sleep 2
c(){ HOME="$T" DISPLAY="$N" XAUTHORITY= "$D" call "$@" 2>&1 | grep -v -i telemetry; }
HOME="$T" DISPLAY="$N" XAUTHORITY= "$D" serve >"$T/serve.log" 2>&1 & SP=$!; sleep 3
echo "--- ventanas en $N (esperado: solo xclock y el cursor del propio driver):"; c list_windows "{}" | grep "\"title\""
echo "--- tamaño:"; c get_screen_size '{}' | head -5
echo "--- captura:"; c get_desktop_state '{}' | head -c 400; echo
