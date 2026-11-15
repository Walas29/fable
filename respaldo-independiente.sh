#!/usr/bin/env bash
# respaldo-independiente.sh — añade (o quita) el respaldo gratuito de otro fabricante.  (FABLE, 15 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/respaldo-independiente.sh           añade Particle-1 al final de la cadena de respaldo (pide SI)
#   bash ~/fable/respaldo-independiente.sh quitar    lo quita
# Actualiza la lista blanca del validador, cambia 1 bloque de ~/.hermes/config.yaml con respaldo, acepta en el auditor y reinicia el gateway.
set -uo pipefail
P="$HOME/fable/propuestas"; CFG="${RI_CONFIG:-$HOME/.hermes/config.yaml}"; BAKDIR="${RI_BAK_DIR:-$HOME/.claude/backups}"; PRUEBA="${RI_PRUEBA:-}"
ACC="aplicar"; [ "${1:-}" = quitar ] && ACC="quitar"
echo "Estado: $(/usr/bin/python3 -I "$P/B17/b17_parche.py" estado "$CFG") · acción: $ACC"
if [ -z "$PRUEBA" ]; then
  a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
  [ "${a:-1}" = 0 ] || { echo "Hermes está trabajando ($a agente/s). Intente luego."; exit 3; }
  systemctl --user list-units --type=scope --state=running --no-legend --plain 2>/dev/null | grep -q 'hermes-worker-cron-a1f90b93afa0' && { echo "Hay una sesión de reposo en curso. Intente luego."; exit 3; }
  read -r -p "Escriba SI para continuar: " r; [ "$r" = "SI" ] || { echo "Cancelado."; exit 0; }
  cmp -s "$P/config-validator/lista-blanca.json" "$HOME/.hermes/skills/config-validator/lista-blanca.json" || { FABLE_B10_OK=1 bash "$P/B10/b10.sh" --aplicar || { echo "PROBLEMA con el validador; nada cambió."; exit 4; }; }
fi
bak="$BAKDIR/config.yaml.$(date +%Y%m%d-%H%M%S).pre-B17"; mkdir -p "$BAKDIR" && cp -p "$CFG" "$bak" || exit 3
/usr/bin/python3 -I "$P/B17/b17_parche.py" "$ACC" "$CFG" || exit 4
v="$(HERMES_CONFIG="$CFG" CV_BUZON= CV_LOG=/dev/null CV_ESTADO= /usr/bin/python3 -I "$P/config-validator/validate.py" --sin-buzon --sin-log 2>&1 >/dev/null)"
if echo "$v" | grep -q '  - FALLO'; then echo "$v" | grep '  - FALLO' | cut -c1-140; cp -p "$bak" "$CFG"; echo "El validador encontró fallos: config restaurado."; exit 4; fi
echo "Respaldo: $bak"
if [ -z "$PRUEBA" ]; then
  /usr/bin/python3 "$P/comun/aceptar_config.py"; systemctl --user restart hermes-gateway
  for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8642/health)" = 200 ] && { echo "Gateway arriba (/health 200)"; break; }; done
fi
echo "TERMINADO."
