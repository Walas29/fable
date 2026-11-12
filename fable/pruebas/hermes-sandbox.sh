#!/usr/bin/env bash
# hermes-sandbox.sh — sandbox de Hermes con bubblewrap, sin root, costo $0.  (v2, 12 nov 2026)
#
# GARANTÍAS (todas comprobadas por test_sandbox.sh con códigos de salida):
#   Sistema de archivos (lista blanca; nada más existe dentro):
#     /usr /etc            solo lectura (sistema)        /dev /proc   mínimos
#     /tmp                 tmpfs (RAM, se pierde)        /run         tmpfs vacío (sin dbus, keyring, X)
#     ~/.hermes/hermes-agent, ~/.hermes/tools   código y binarios de producción, SOLO LECTURA
#     <HERMES_HOME de prueba>                   lo ÚNICO escribible en disco
#     <HERMES_HOME de prueba>/installs          ← ~/.hermes/installs (runtime) SOLO LECTURA, con tmpfs
#                                                 sobre cada .leases (lo único que Hermes escribe ahí)
#     NO existen: ~/.hermes/{config.yaml,.env,vault,memories,skills,…}, ~/.openjarvis, ~/.ssh,
#                 ~/.config, ~/.local, ~/.claude, /mnt (SuperHermes), /media, /opt, /root, /snap.
#     La raíz y $HOME se remontan de solo lectura al final: ni siquiera en RAM se puede crear
#     nada fuera de /tmp y del home de prueba.
#   Red: namespace propio con SOLO loopback. Ni 127.0.0.1:8642 (gateway real), ni otros servicios
#     del host, ni internet. Con --ollama se tiende un relay por socket unix hacia 127.0.0.1:11434
#     del host (y nada más): Ollama sí, el resto no.
#   Escritorio: entorno limpio (--clearenv), sin DISPLAY/XAUTHORITY/DBUS; /tmp/.X11-unix no existe.
#   Procesos: PID namespace propio + --die-with-parent + scope de systemd: al salir no queda nada.
#   Instalaciones: HERMES_DISABLE_LAZY_INSTALLS=1 y runtime de solo lectura: no puede instalar.
#   Recursos: systemd-run --user --scope con MemoryMax=2G, MemoryHigh=1536M, CPUQuota=200%, TasksMax=256
#     (cgroup v2 delegado al usuario: comprobado). --sin-limites lo omite.
#
# CÓMO FUNCIONA LA RED: bwrap externo crea userns+netns como uid 0 con CAP_NET_ADMIN solo para
# `ip link set lo up`; luego exec de un bwrap interno (uid 1000, pid ns, montajes) que hereda esa
# red. Dentro no hay ninguna capacidad.
#
# USO:
#   bash hermes-sandbox.sh --demo                 vista desde dentro (no ejecuta hermes)
#   bash hermes-sandbox.sh [--ollama] --exec CMD…  ejecuta CMD dentro (sh, python3, pruebas)
#   bash hermes-sandbox.sh [--ollama] -- hermes …   NIVEL 2: exige FABLE_SANDBOX_OK=1 (OK de Walter)
#   bash hermes-sandbox.sh --info                  muestra el runtime resuelto y los montajes
set -euo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
PRUEBA="$AQUI/hermes-home"
PROD="$HOME/.hermes"
PY_TOOLS="$(ls -d "$PROD"/tools/python-3.*-linux-x64 2>/dev/null | sort | tail -1)"
NODE_TOOLS="$(ls -d "$PROD"/tools/node-*-linux-x64 2>/dev/null | sort | tail -1)"

die() { echo "PROBLEMA: $*" >&2; exit 3; }

# ---------------------------------------------------------------- runtime activo (sin adivinar)
resolver_runtime() {
  local claves n
  claves=$(ls -1 "$PROD/installs" 2>/dev/null || true)
  n=$(printf '%s\n' "$claves" | grep -c . || true)
  [ "$n" -ge 1 ] || die "no hay ninguna instalación en $PROD/installs"
  if [ "$n" -gt 1 ]; then
    # Varias claves: la válida es la que tiene facts.json cuyo venv existe (y debe ser una sola).
    claves=$(for k in $claves; do
      [ -f "$PROD/installs/$k/facts.json" ] && python3 -I -c "
import json,sys,os;d=json.load(open('$PROD/installs/$k/facts.json'));v=d['packages']['venv']['environment']
sys.exit(0 if os.path.isdir(v) else 1)" && echo "$k"; done)
    [ "$(printf '%s\n' "$claves" | grep -c .)" -eq 1 ] || die "varias instalaciones candidatas: $claves"
  fi
  INSTALL_KEY="$claves"
  local base="$PROD/installs/$INSTALL_KEY"
  [ -f "$base/facts.json" ] || die "falta $base/facts.json"
  [ -f "$base/pm-runtime/selected.json" ] || die "falta $base/pm-runtime/selected.json"
  VENV="$(python3 -I -c "import json;print(json.load(open('$base/facts.json'))['packages']['venv']['environment'])")"
  ENV_GEN="$(basename "$(dirname "$VENV")")"
  RT_GEN="$(python3 -I -c "import json;print(json.load(open('$base/pm-runtime/selected.json'))['generation'].split('/')[-1])")"
  [ -d "$base/environments/$ENV_GEN/venv" ] || die "el venv activo no existe: $base/environments/$ENV_GEN/venv"
  [ -d "$base/pm-runtime/generations/$RT_GEN" ] || die "la generación de runtime no existe: $RT_GEN"
  [ -f "$base/environments/$ENV_GEN/venv/pyvenv.cfg" ] || die "falta pyvenv.cfg del venv activo"
  grep -q "^home = $PY_TOOLS/bin" "$base/environments/$ENV_GEN/venv/pyvenv.cfg" \
    || die "pyvenv.cfg no apunta al Python empaquetado ($PY_TOOLS)"
  # .leases en las DOS vistas del runtime: la del home de prueba y la ruta real (facts.json y el
  # venv graban rutas absolutas bajo ~/.hermes/installs; sin esa vista Hermes creería que falta el venv).
  mapfile -t LEASES < <(find "$base" -type d -name .leases; find "$base" -type d -name .leases | sed "s#^$PROD/installs#$PRUEBA/installs#")
  [ "${#LEASES[@]}" -ge 1 ] || die "no se encontró ningún directorio .leases"
}

# ---------------------------------------------------------------- comprobaciones de origen
comprobar_origenes() {
  for d in /usr /etc "$PROD/hermes-agent" "$PROD/tools" "$PROD/installs" "$PY_TOOLS" "$NODE_TOOLS" "$PRUEBA"; do
    [ -d "$d" ] || die "no existe el origen de montaje $d"
  done
  [ -L "$PROD/hermes-agent" ] && die "$PROD/hermes-agent es un enlace simbólico: no se monta"
  [ -L "$PRUEBA" ] && die "$PRUEBA es un enlace simbólico: no se usa"
  [ -f "$PRUEBA/config.yaml" ] || die "falta $PRUEBA/config.yaml"
  [ -f "$PRUEBA/.env" ] || die "falta $PRUEBA/.env (ver README: valores de prueba, sin claves reales)"
  grep -qE '^API_SERVER_PORT=8643' "$PRUEBA/.env" || die "$PRUEBA/.env debe fijar API_SERVER_PORT=8643"
  ! grep -qE '(sk-or-|sk-ant-|gsk_|AIza)' "$PRUEBA/.env" || die "$PRUEBA/.env contiene un patrón de clave real"
  mkdir -p "$PRUEBA"/{locks,xdg-config,xdg-state,xdg-cache,xdg-data,runtime,installs}
}

# ---------------------------------------------------------------- argumentos del bwrap interno
construir_args() {
  INNER=(
    --unshare-user --unshare-pid --unshare-ipc --unshare-uts --unshare-cgroup-try
    --uid "$(id -u)" --gid "$(id -g)"
    --die-with-parent --new-session
    # lista blanca del sistema
    --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin
    --ro-bind /etc /etc
    --dev /dev --proc /proc
    --tmpfs /tmp --tmpfs /run
    # $HOME es un tmpfs propio (así se puede remontar de solo lectura al final)
    --tmpfs "$HOME"
    # código y binarios de producción, solo lectura, en sus rutas reales (el venv las tiene grabadas)
    --ro-bind "$PROD/hermes-agent" "$PROD/hermes-agent"
    --ro-bind "$PROD/tools" "$PROD/tools"
    # lo único escribible en disco
    --bind "$PRUEBA" "$PRUEBA"
    # runtime de producción (venv + facts; sin secretos) en las dos rutas donde Hermes lo busca, solo lectura
    --ro-bind "$PROD/installs" "$PRUEBA/installs"
    --ro-bind "$PROD/installs" "$PROD/installs"
    # el relay (solo lectura) dentro del home de prueba: el resto de fable/ no es visible
    --ro-bind "$AQUI/relay-ollama.py" "$PRUEBA/runtime/relay-ollama.py"
  )
  for l in "${LEASES[@]}"; do INNER+=(--tmpfs "$l"); done
  INNER+=(
    # la raíz (tmpfs de bwrap) y $HOME quedan de solo lectura: nada nuevo ni en RAM fuera de /tmp y el home de prueba
    --remount-ro "$HOME"
    --remount-ro /
    --clearenv
    --setenv HOME "$HOME" --setenv USER "$USER" --setenv LOGNAME "$USER" --setenv LANG "${LANG:-es_CO.UTF-8}"
    --setenv PATH "$PROD/hermes-agent/.hermes/bin:$PY_TOOLS/bin:$NODE_TOOLS/bin:/usr/bin:/bin"
    --setenv HERMES_HOME "$PRUEBA"
    --setenv HERMES_GATEWAY_LOCK_DIR "$PRUEBA/locks"
    --setenv HERMES_DISABLE_LAZY_INSTALLS 1
    --setenv HERMES_SKIP_UPDATE_CHECK 1
    --setenv XDG_CONFIG_HOME "$PRUEBA/xdg-config" --setenv XDG_STATE_HOME "$PRUEBA/xdg-state"
    --setenv XDG_CACHE_HOME "$PRUEBA/xdg-cache"   --setenv XDG_DATA_HOME "$PRUEBA/xdg-data"
    --setenv XDG_RUNTIME_DIR "$PRUEBA/runtime"    --setenv TMPDIR /tmp
    --setenv FABLE_SANDBOX 1
  )
  # Capa externa: `unshare -Urn` crea userns (uid 1000→0) + netns y conserva CAP_NET_ADMIN solo
  # para `ip link set lo up`; --kill-child mata todo si el padre muere. No monta nada.
  # (bwrap anidado con --uid 0 fallaba al mapear el uid interno; unshare -Ur sí lo permite: probado.)
  OUTER=(unshare -Urn --kill-child)
}

ejecutar() {   # ejecutar [--ollama] CMD…
  local ollama=0; [ "${1:-}" = "--ollama" ] && { ollama=1; shift; }
  resolver_runtime; comprobar_origenes; construir_args
  local sock="$PRUEBA/runtime/ollama.sock" relay_pid="" rc=0
  if [ "$ollama" = 1 ]; then
    python3 -I "$AQUI/relay-ollama.py" host --sock "$sock" >/dev/null 2>&1 & relay_pid=$!
    for _ in 1 2 3 4 5 6 7 8 9 10; do [ -S "$sock" ] && break; sleep 0.1; done
    [ -S "$sock" ] || { kill "$relay_pid" 2>/dev/null; die "el relay de Ollama no arrancó"; }
  fi
  local inner_cmd
  if [ "$ollama" = 1 ]; then
    inner_cmd="python3 -I '$PRUEBA/runtime/relay-ollama.py' sandbox --sock '$sock' >/dev/null 2>&1 & exec \"\$@\""
  else
    inner_cmd='exec "$@"'
  fi
  local lim=()
  if [ "${SANDBOX_SIN_LIMITES:-0}" != 1 ] && command -v systemd-run >/dev/null; then
    lim=(systemd-run --user --scope --quiet -p MemoryMax=2G -p MemoryHigh=1536M -p CPUQuota=200% -p TasksMax=256 --)
  fi
  set +e
  "${lim[@]}" "${OUTER[@]}" /bin/sh -c 'ip link set lo up && exec bwrap "$@"' sh \
      "${INNER[@]}" -- /bin/sh -c "$inner_cmd" sh "$@"
  rc=$?
  set -e
  if [ -n "$relay_pid" ]; then kill "$relay_pid" 2>/dev/null; wait "$relay_pid" 2>/dev/null || true; rm -f "$sock"; fi
  return "$rc"
}

case "${1:-}" in
  --info)
    resolver_runtime; comprobar_origenes
    echo "INSTALL_KEY=$INSTALL_KEY"; echo "ENV_GEN=$ENV_GEN"; echo "RT_GEN=$RT_GEN"; echo "VENV=$VENV"
    echo "PY_TOOLS=$PY_TOOLS"; echo "NODE_TOOLS=$NODE_TOOLS"; echo "LEASES (tmpfs):"; printf '  %s\n' "${LEASES[@]}" ;;
  --demo)
    resolver_runtime; comprobar_origenes
    ejecutar /bin/sh -c '
      echo "== Vista desde DENTRO =="
      echo "raíz: $(ls / | tr "\n" " ")"
      echo "HOME: $(ls -A "$HOME" | tr "\n" " ")   ~/.hermes: $(ls -A "$HOME/.hermes" | tr "\n" " ")"
      for p in "$HOME/.hermes/config.yaml" "$HOME/.hermes/.env" "$HOME/.hermes/vault" "$HOME/.openjarvis" /mnt/Datos /mnt /media "$HOME/.ssh" "$HOME/.config" /run/user; do printf "%-32s %s\n" "$p" "$([ -e "$p" ] && echo EXISTE || echo no existe)"; done
      printf "escribir ~/.hermes/tools: %s\n" "$(touch "$HOME/.hermes/tools/x" 2>/dev/null && echo PERMITIDO || echo denegado)"
      printf "crear ~/.hermes/nuevo:     %s\n" "$(mkdir "$HOME/.hermes/nuevo" 2>/dev/null && echo PERMITIDO || echo denegado)"
      printf "crear /nuevo:              %s\n" "$(mkdir /nuevo 2>/dev/null && echo PERMITIDO || echo denegado)"
      printf "escribir HERMES_HOME:      %s\n" "$(touch "$HERMES_HOME/.x" 2>/dev/null && rm -f "$HERMES_HOME/.x" && echo ok || echo denegado)"
      printf "red: %s   DISPLAY=%s   uid=%s   pids visibles=%s\n" "$(tail -n +3 /proc/net/dev | cut -d: -f1 | tr -d " " | tr "\n" " ")" "${DISPLAY:-<vacío>}" "$(id -u)" "$(ls /proc | grep -c "^[0-9]")"
      printf "cgroup: %s\n" "$(cut -d: -f3 /proc/self/cgroup)"
      printf "python del venv: %s\n" "$('"$VENV"'/bin/python -c "import sys;print(sys.version.split()[0])" 2>&1)"
      printf "venv por la ruta de prueba: %s\n" "$('"$PRUEBA/installs/$INSTALL_KEY/environments/$ENV_GEN"'/venv/bin/python -c "import httpx,aiohttp,cryptography,edge_tts;print(\"deps del venv importables\")" 2>&1)"
    ' ;;
  --exec) shift; ejecutar "$@" ;;
  --ollama)
    shift
    case "${1:-}" in
      --exec) shift; ejecutar --ollama "$@" ;;
      --) shift; [ "${FABLE_SANDBOX_OK:-}" = 1 ] || die "NIVEL 2: ejecutar '$*' dentro requiere FABLE_SANDBOX_OK=1 (OK de Walter)"; ejecutar --ollama "$@" ;;
      *) die "tras --ollama use --exec CMD o -- CMD" ;;
    esac ;;
  --)
    shift; [ "${FABLE_SANDBOX_OK:-}" = 1 ] || die "NIVEL 2: ejecutar '$*' dentro requiere FABLE_SANDBOX_OK=1 (OK de Walter)"
    ejecutar "$@" ;;
  *) sed -n '2,30p' "$0"; exit 1 ;;
esac
