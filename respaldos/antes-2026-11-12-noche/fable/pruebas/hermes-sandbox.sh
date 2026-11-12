#!/usr/bin/env bash
# hermes-sandbox.sh — DISEÑO de aislamiento completo de Hermes con bubblewrap (bwrap 0.9, sin root).
#
# ESTADO: diseño verificado solo en modo --demo (no ejecuta `hermes`). Ejecutar `hermes` dentro
# del sandbox es Nivel 2 y requiere el OK de Walter. Ver docs/aislamiento-hermes.md.
#
# Qué garantiza el sandbox (namespaces de usuario, mount, pid, ipc, uts; red del host):
#   * Todo el sistema de archivos se ve de SOLO LECTURA (--ro-bind / /).
#   * $HOME es un tmpfs vacío: ~/.hermes de producción NO existe dentro, ni ~/.openjarvis,
#     ni ~/.local/state (locks del gateway), ni ~/.config, ni ~/.cache.
#   * Lo único de producción que se monta, y de solo lectura, es lo necesario para ejecutar:
#     el checkout (hermes-agent), los binarios empaquetados (tools) y el runtime ya instalado
#     (installs). Sus directorios de "leases" se cubren con tmpfs para que Hermes pueda
#     escribir ahí sin tocar el disco real.
#   * El HERMES_HOME de prueba (fable/pruebas/hermes-home) es lo ÚNICO escribible en disco.
#   * /tmp, XDG_*_HOME, TMPDIR y los locks del gateway apuntan dentro del sandbox o del home de prueba.
#   * HERMES_DISABLE_LAZY_INSTALLS=1: si falta una dependencia, Hermes falla en vez de instalar.
#   * Sin DISPLAY ni XAUTHORITY: el navegador y computer_use no pueden tocar el escritorio real.
#   * Red: se comparte la del host para alcanzar Ollama en 127.0.0.1:11434 (--unshare-net la
#     cortaría). El api_server de prueba usa el puerto 8643 (.env del home de prueba).
#   * --die-with-parent: al cerrar la terminal muere todo lo que haya dentro (sin huérfanos).
#
# Uso:
#   bash hermes-sandbox.sh --demo            # muestra la vista del sistema de archivos desde dentro
#   bash hermes-sandbox.sh --demo-offline    # igual, sin red (modo degradado)
#   bash hermes-sandbox.sh -- hermes status  # (Nivel 2, no ejecutar sin OK) comando dentro del sandbox
set -euo pipefail

PRUEBA="$(cd "$(dirname "$0")/hermes-home" && pwd)"
PROD="$HOME/.hermes"
INSTALL_ID="$(ls "$PROD/installs" | head -1)"      # p. ej. 5f1dacf39031e9ba
ENV_GEN="$(ls "$PROD/installs/$INSTALL_ID/environments" 2>/dev/null | head -1)"
RT_GEN="$(ls "$PROD/installs/$INSTALL_ID/pm-runtime/generations" 2>/dev/null | head -1)"

mkdir -p "$PRUEBA"/{locks,xdg-config,xdg-state,xdg-cache,xdg-data,runtime}

ARGS=(
  --ro-bind / /
  --dev /dev --proc /proc
  --tmpfs /tmp
  --tmpfs "$HOME"
  # Solo lectura: código y runtimes de producción, en sus rutas reales
  --ro-bind "$PROD/hermes-agent" "$PROD/hermes-agent"
  --ro-bind "$PROD/tools"        "$PROD/tools"
  --ro-bind "$PROD/installs"     "$PROD/installs"
  # Escribible en disco: SOLO el home de prueba
  --bind "$PRUEBA" "$PRUEBA"
  # Hermes busca el runtime (venv) en HERMES_HOME/installs: se monta el de producción AHÍ,
  # de solo lectura, para que no necesite instalar nada (hipótesis H1, ver docs/aislamiento-hermes.md)
  --ro-bind "$PROD/installs" "$PRUEBA/installs"
  # Hermes escribe "leases" junto al runtime: tmpfs encima para no tocar producción
  --tmpfs "$PRUEBA/installs/$INSTALL_ID/environments/$ENV_GEN/.leases"
  --tmpfs "$PRUEBA/installs/$INSTALL_ID/pm-runtime/generations/$RT_GEN/.leases"
  --unshare-user --unshare-pid --unshare-ipc --unshare-uts --unshare-cgroup-try
  --die-with-parent
  --clearenv
  --setenv HOME "$HOME"
  --setenv USER "$USER" --setenv LOGNAME "$USER" --setenv LANG "${LANG:-es_CO.UTF-8}"
  --setenv PATH "$PROD/tools/python-3.14.7+20260901-linux-x64/bin:$PROD/tools/node-26.7.0-linux-x64/bin:/usr/local/bin:/usr/bin:/bin"
  --setenv HERMES_HOME "$PRUEBA"
  --setenv HERMES_GATEWAY_LOCK_DIR "$PRUEBA/locks"
  --setenv HERMES_DISABLE_LAZY_INSTALLS 1
  --setenv HERMES_SKIP_UPDATE_CHECK 1
  --setenv XDG_CONFIG_HOME "$PRUEBA/xdg-config"
  --setenv XDG_STATE_HOME  "$PRUEBA/xdg-state"
  --setenv XDG_CACHE_HOME  "$PRUEBA/xdg-cache"
  --setenv XDG_DATA_HOME   "$PRUEBA/xdg-data"
  --setenv XDG_RUNTIME_DIR "$PRUEBA/runtime"
  --setenv TMPDIR /tmp
)

case "${1:-}" in
  --demo|--demo-offline)
    [ "$1" = "--demo-offline" ] && ARGS+=(--unshare-net)
    exec bwrap "${ARGS[@]}" -- /bin/sh -c '
      echo "== Vista desde DENTRO del sandbox =="
      echo "HOME ($HOME) contiene: $(ls -A "$HOME" | tr "\n" " ")"
      echo "~/.hermes contiene:     $(ls -A "$HOME/.hermes" 2>/dev/null | tr "\n" " ")"
      echo "~/.openjarvis existe?   $([ -e "$HOME/.openjarvis" ] && echo SI || echo no)"
      echo "~/.local/state existe?  $([ -e "$HOME/.local/state" ] && echo SI || echo no)"
      echo "config.yaml de produccion legible? $([ -r "$HOME/.hermes/config.yaml" ] && echo SI || echo no)"
      echo ".env de produccion legible?        $([ -r "$HOME/.hermes/.env" ] && echo SI || echo no)"
      echo "escribir en ~/.hermes/tools:       $(touch "$HOME/.hermes/tools/prueba" 2>&1 && echo PERMITIDO || echo denegado)"
      echo "escribir en ~/.hermes/installs:    $(touch "$HOME/.hermes/installs/prueba" 2>&1 && echo PERMITIDO || echo denegado)"
      echo "runtime visible en HERMES_HOME/installs? $([ -d "$HERMES_HOME/installs/'"$INSTALL_ID"'/environments/'"$ENV_GEN"'" ] && echo SI || echo no)"
      echo "escribir en HERMES_HOME/installs:  $(touch "$HERMES_HOME/installs/prueba" 2>&1 && echo PERMITIDO || echo denegado)"
      echo "escribir en leases (tmpfs):        $(touch "$HERMES_HOME/installs/'"$INSTALL_ID"'/environments/'"$ENV_GEN"'/.leases/x" 2>&1 && echo ok-en-RAM || echo denegado)"
      echo "escribir en HERMES_HOME de prueba: $(touch "$HERMES_HOME/.prueba" 2>&1 && rm -f "$HERMES_HOME/.prueba" && echo ok || echo denegado)"
      echo "/tmp vacio?  $(ls -A /tmp | wc -l) archivos   DISPLAY=${DISPLAY:-<vacio>}"
      echo "red (interfaces en /proc/net/dev): $(tail -n +3 /proc/net/dev | cut -d: -f1 | tr -d " " | tr "\n" " ")"
      echo "procesos visibles: $(ls /proc | grep -c "^[0-9]")"
      echo "python de Hermes: $(python3 -V 2>&1)"
      echo "variables HERMES_*: $(env | grep -o "^HERMES_[A-Z_]*" | tr "\n" " ")"
    '
    ;;
  --)
    shift
    echo "NIVEL 2: ejecutar '$*' dentro del sandbox requiere el OK de Walter." >&2
    echo "Si está autorizado, exporta FABLE_SANDBOX_OK=1 y repite." >&2
    [ "${FABLE_SANDBOX_OK:-}" = "1" ] || exit 2
    exec bwrap "${ARGS[@]}" -- "$@"
    ;;
  *)
    sed -n '2,32p' "$0"; exit 1 ;;
esac
