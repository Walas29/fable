#!/usr/bin/env bash
# Aplica las MISMAS propiedades de gateway-encierro.conf a un proceso temporal inofensivo (systemd-run --user) y comprueba el efecto.
# No toca el gateway ni instala nada; las sondas no muestran contenidos.
set -u; AQUI="$(cd "$(dirname "$0")" && pwd)"; args=()
while IFS= read -r l; do case "$l" in \#*|\[*|"") ;; *) args+=(-p "$l");; esac; done < "$AQUI/gateway-encierro.conf"
systemd-run --user --wait --pipe --quiet "${args[@]}" /usr/bin/bash -c '
r(){ [ -r "$1" ] && echo "LEGIBLE   $2" || echo "oculto    $2"; }
w(){ if touch "$1/.b21-sonda" 2>/dev/null; then rm -f "$1/.b21-sonda"; echo "ESCRIBE   $2"; else echo "no-escribe $2"; fi; }
r ~/.claude/.credentials.json "~/.claude (credenciales de Claude)"; r ~/.openjarvis/telegram.env "telegram.env"; r ~/.hermes/.env.bak-20261012203134 ".env.bak"
r ~/.hermes/.env "~/.hermes/.env (el gateway lo NECESITA)"
w ~ "casa"; w ~/.config/autostart "autostart"; w ~/fable "~/fable"; w ~/.openjarvis "código de Jarvis"; w ~/.local/bin "~/.local/bin"
w ~/.hermes "~/.hermes (necesario)"; w ~/hermes-trabajo "hermes-trabajo (necesario)"; w ~/.openjarvis/avisos "buzón de Jarvis (necesario)"
w ~/fable/fable/salud/informes "informes de salud (necesario)"
[ -w ~/.hermes/config.yaml ] && echo "ESCRIBE   config.yaml" || echo "no-escribe config.yaml"   # solo pregunta; nunca escribe en el real
w ~/.hermes/scripts "scripts de vigilancia"; grep -q "NoNewPrivs:	1" /proc/self/status && echo "no_new_privs activo"'
