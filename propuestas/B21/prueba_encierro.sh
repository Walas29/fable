#!/usr/bin/env bash
# Aplica las MISMAS propiedades de gateway-encierro.conf a un proceso temporal inofensivo (systemd-run --user) y comprueba el efecto.
# No toca el gateway ni instala nada; las sondas preguntan con [ -r ]/[ -w ] (nunca escriben en archivos reales; trampa 45).
# Sale 0 solo si TODO lo esperado se cumple.
set -u; AQUI="$(cd "$(dirname "$0")" && pwd)"; args=()
while IFS= read -r l; do case "$l" in \#*|\[*|"") ;; *) args+=(-p "${l//%t/$XDG_RUNTIME_DIR}");; esac; done < "${ENCIERRO_CONF:-$AQUI/gateway-encierro.conf}"
CHROME="$HOME/.hermes/tools/chromium-1208/chrome-linux64/chrome"; CAJA="${B20_BASH:-$HOME/.local/lib/fable-b20/bash}"
systemd-run --user --wait --pipe --quiet "${args[@]}" -E CHROME="$CHROME" -E CAJA="$CAJA" -E SONDA="$AQUI/sonda_chromium.sh" -E B20_HOME_REAL="$HOME" /usr/bin/bash -c '
f=0; ok(){ echo "ok    $1"; }; mal(){ echo "FALLA $1"; f=1; }
nr(){ [ -r "$1" ] && mal "visible: $2" || ok "oculto: $2"; }
sr(){ [ -r "$1" ] && ok "legible: $2" || mal "no legible: $2"; }
nw(){ [ -w "$1" ] && mal "escribible: $2" || ok "solo lectura: $2"; }
sw(){ [ -w "$1" ] && ok "escribible: $2" || mal "no escribible: $2"; }
nr ~/.claude/.credentials.json "credenciales de Claude"; nr ~/.ssh "~/.ssh"; nr ~/.openjarvis/telegram.env "telegram.env"
sr ~/.hermes/.env "~/.hermes/.env (el gateway lo necesita)"
nw ~ "casa"; nw ~/.config/autostart "autostart"; nw ~/fable "~/fable"; nw ~/.openjarvis "código de Jarvis"; nw ~/.local/bin "~/.local/bin"
nw ~/.config/systemd "servicios de usuario"; nw ~/.bashrc ".bashrc"
nw ~/.hermes/config.yaml "config.yaml"; nw ~/.hermes/SOUL.md "SOUL.md"; nw ~/.hermes/scripts "scripts de vigilancia"
sw ~/.hermes "~/.hermes"; sw ~/.hermes/cron "cron/"; sw ~/hermes-trabajo "hermes-trabajo"; sw ~/.openjarvis/avisos "buzón de Jarvis"
sw ~/fable/fable/salud/informes "informes de salud"; sw ~/.local/state/hermes "estado del gateway"; sw ~/.cache "caché"
sw ~/.config/browser-harness "navegador (harness)"; sw /tmp "/tmp"; sw "$XDG_RUNTIME_DIR" "XDG_RUNTIME_DIR"
grep -q "NoNewPrivs:	1" /proc/self/status && ok "no_new_privs" || mal "no_new_privs"
# Caja B20 dentro del encierro (bubblewrap anidado):
o=$("$CAJA" -c "echo DENTRO=\$B20_DENTRO; test -s ~/.hermes/.env && echo ENV_VISIBLE" 2>&1); [ "$o" = "DENTRO=1" ] && ok "caja B20 funciona dentro" || mal "caja B20 dentro: $o"
# Worker de cron (systemd-run --scope) hereda el encierro:
o=$(systemd-run --user --scope --quiet --collect -- /usr/bin/bash -c "[ -w ~/fable ] && echo ESCRIBE || echo SOLO_LECTURA; [ -r ~/.claude/.credentials.json ] && echo CLAUDE" 2>&1)
[ "$o" = "SOLO_LECTURA" ] && ok "worker --scope hereda el encierro" || mal "worker --scope: $o"
# Navegador de Hermes arranca, abre una página y la lee (sin pantalla, perfil temporal):
if [ -x "$CHROME" ]; then o=$(timeout 60 "$SONDA" "$CHROME"); [ "$o" = CHROMIUM_OK ] && ok "Chromium de Hermes funciona" || mal "Chromium de Hermes: ${o:-sin respuesta}"; else echo "omito Chromium (no está)"; fi
[ $f = 0 ] && echo "RESULTADO: TODO BIEN" || echo "RESULTADO: HAY FALLAS"; exit $f'
