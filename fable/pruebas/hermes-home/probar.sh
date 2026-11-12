#!/usr/bin/env bash
# probar.sh — comprueba que el HERMES_HOME de prueba está aislado de ~/.hermes.
# Ejecuta `hermes status` con el entorno de prueba y verifica que ningún archivo de
# producción (~/.hermes, excluyendo estado que Hermes escribe solo) cambió durante la prueba.
set -u
AQUI="$(cd "$(dirname "$0")" && pwd)"
export HERMES_HOME="$AQUI"
export HERMES_GATEWAY_LOCK_DIR="$AQUI/locks"
export HERMES_SKIP_UPDATE_CHECK=1
mkdir -p "$AQUI/locks"
MARCA="$(mktemp)"; touch "$MARCA"
echo "== hermes status con HERMES_HOME=$HERMES_HOME =="
timeout 120 "$HOME/.local/bin/hermes" status 2>&1 | sed -E 's/(key|token)[^ ]*/\1=***/Ig' | grep -vE 'BrokenPipe|Traceback|File "|return None|Exception ignored' | head -20
echo
echo "== archivos de ~/.hermes modificados durante la prueba (sin estado automático) =="
CAMBIOS=$(find "$HOME/.hermes" -newer "$MARCA" -type f \
  -not -path '*/logs/*' -not -path '*/cache/*' -not -path '*/state/*' -not -path '*/sessions/*' \
  -not -path '*/runtime/*' -not -path '*/cron/*' -not -name 'gateway_state.json' -not -name 'auth.json' \
  -not -name 'models_dev_cache*' -not -name '*.lock' -not -name '*.db*' -not -name 'processes.json' \
  -not -name 'channel_directory.json' -not -name '.restart_pending.json' -not -path '*/mcp-tokens/*' \
  -not -path '*/skills/.usage*' -not -path '*/shared/*' 2>/dev/null)
if [ -z "$CAMBIOS" ]; then echo "ninguno → AISLADO ✓"; else echo "ATENCIÓN, cambiaron:"; echo "$CAMBIOS"; fi
echo
echo "== qué creó Hermes en el home de prueba =="
find "$AQUI" -newer "$MARCA" -not -name '*.pyc' | sed "s#$AQUI#.#" | head -20
rm -f "$MARCA"
