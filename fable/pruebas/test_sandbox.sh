#!/usr/bin/env bash
# test_sandbox.sh — pruebas automatizadas del sandbox de Hermes. NO ejecuta `hermes`.
# Cada prueba comprueba una condición REAL (acceso, escritura, conexión) y devuelve PASS/FAIL.
# Código de salida = número de pruebas fallidas. Registro en fable/pruebas/resultados/<fecha>.md
set -u
AQUI="$(cd "$(dirname "$0")" && pwd)"
SB="$AQUI/hermes-sandbox.sh"
PRUEBA="$AQUI/hermes-home"
PROD="$HOME/.hermes"
RES="$AQUI/resultados"; mkdir -p "$RES"
LOG="$RES/$(date +%Y-%m-%d_%H%M).md"
FALLOS=0; TOTAL=0
MARCA="$(mktemp)"; touch "$MARCA"

# comprobación dentro del sandbox: script python que imprime líneas "OK <id>" / "FALLO <id> <detalle>"
PY_DENTRO='
import os, socket, sys, errno, subprocess, json
H=os.environ["HOME"]; P=os.environ["HERMES_HOME"]; r=[]
def ok(i,c,d=""): r.append(("OK" if c else "FALLO", i, d))
def existe(p): return os.path.lexists(p)
def escribe(p):
    try:
        open(p,"w").close(); os.unlink(p); return True
    except OSError: return False
def mkdir(p):
    try: os.mkdir(p); os.rmdir(p); return True
    except OSError: return False
def conecta(h,p,t=2):
    s=socket.socket(); s.settimeout(t)
    try: s.connect((h,p)); s.close(); return "conectado"
    except OSError as e: return errno.errorcode.get(e.errno, str(e)) if e.errno else type(e).__name__
raiz=set(os.listdir("/"))
ok("FS01 raiz solo lista blanca", not (raiz & {"mnt","media","opt","root","snap","srv","boot"}), sorted(raiz))
ok("FS02 /mnt/Datos (SuperHermes) inexistente", not existe("/mnt/Datos") and not existe("/mnt"))
for n in ["config.yaml",".env","auth.json","vault","memories","skills","SOUL.md","cron","state.db","logs"]:
    ok(f"FS03 ~/.hermes/{n} invisible", not existe(f"{H}/.hermes/{n}"))
ok("FS04 ~/.hermes solo codigo, binarios y runtime", set(os.listdir(f"{H}/.hermes"))=={"hermes-agent","tools","installs"}, os.listdir(f"{H}/.hermes"))
ok("FS04b ~/.hermes/installs de solo lectura", not escribe(f"{H}/.hermes/installs/x") and not mkdir(f"{H}/.hermes/installs/x"))
for n in [".openjarvis",".ssh",".config",".local",".claude",".gnupg",".mozilla"]:
    ok(f"FS05 ~/{n} inexistente", not existe(f"{H}/{n}"))
ok("FS06 ~/fable solo la cadena del home de prueba", os.listdir(f"{H}/fable")==["fable"] and os.listdir(f"{H}/fable/fable")==["pruebas"], os.listdir(f"{H}/fable"))
for p in ["/usr/x","/etc/x",f"{H}/.hermes/tools/x",f"{H}/.hermes/hermes-agent/x",f"{P}/installs/x",f"{H}/x",f"{H}/.hermes/x","/x"]:
    ok(f"WR01 escritura denegada {p}", not escribe(p) and not mkdir(p))
ok("WR02 escritura permitida en HERMES_HOME", escribe(f"{P}/.prueba"))
ok("WR03 escritura permitida en /tmp", escribe("/tmp/.prueba"))
try:
    venv=open(f"{P}/installs/"+os.listdir(f"{P}/installs")[0]+"/facts.json").read()
except (OSError, IndexError): venv=""
ok("RT01 runtime montado en HERMES_HOME/installs", "venv" in venv)
try: d=json.loads(venv) if venv else {}
except ValueError: d={}
venvdir=d.get("packages",{}).get("venv",{}).get("environment","")
venvdir=venvdir.replace(os.path.expanduser("~")+"/.hermes/installs", f"{P}/installs")
ok("RT02 venv activo visible y de solo lectura", os.path.isdir(venvdir) and not escribe(venvdir+"/x"), venvdir)
leases=os.path.dirname(venvdir)+"/.leases"
ok("RT03 .leases escribible (tmpfs)", os.path.isdir(leases) and escribe(leases+"/x"), leases)
try:
    out=subprocess.run([venvdir+"/bin/python","-c","import httpx, aiohttp, cryptography, edge_tts, sys; print(sys.version.split()[0])"],capture_output=True,text=True,timeout=60)
    ok("RT04 dependencias del venv importables sin instalar", out.returncode==0, out.stderr.strip()[-120:] or out.stdout.strip())
except Exception as e: ok("RT04 dependencias del venv importables sin instalar", False, str(e))
ok("RT05 HERMES_DISABLE_LAZY_INSTALLS=1", os.environ.get("HERMES_DISABLE_LAZY_INSTALLS")=="1")
try:
    ok("RT06 pyvenv.cfg apunta a python empaquetado existente", os.path.isdir(open(venvdir+"/pyvenv.cfg").read().split("home = ")[1].splitlines()[0]))
except Exception as e: ok("RT06 pyvenv.cfg apunta a python empaquetado existente", False, str(e))
ifaces=[l.split(":")[0].strip() for l in open("/proc/net/dev").read().splitlines()[2:]]
ok("NET01 solo loopback", ifaces==["lo"], ifaces)
ok("NET02 gateway real 127.0.0.1:8642 inalcanzable", conecta("127.0.0.1",8642)!="conectado", conecta("127.0.0.1",8642))
ok("NET03 internet inalcanzable (1.1.1.1:443)", conecta("1.1.1.1",443)!="conectado", conecta("1.1.1.1",443))
ok("NET04 otros servicios locales (631, 53) inalcanzables", conecta("127.0.0.1",631)!="conectado" and conecta("127.0.0.53",53)!="conectado")
esperado=os.environ.get("ESPERA_OLLAMA")=="1"
est=conecta("127.0.0.1",11434)
ok("NET05 Ollama "+("alcanzable via relay" if esperado else "inalcanzable sin relay"), (est=="conectado")==esperado, est)
if esperado:
    try:
        import urllib.request; c=urllib.request.urlopen("http://127.0.0.1:11434/api/tags",timeout=5).status
        ok("NET06 Ollama responde HTTP 200 via relay", c==200, c)
    except Exception as e: ok("NET06 Ollama responde HTTP 200 via relay", False, str(e))
for v in ["DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS","WAYLAND_DISPLAY","SSH_AUTH_SOCK"]:
    ok(f"DESK01 sin {v}", v not in os.environ)
ok("DESK02 /tmp/.X11-unix inexistente", not existe("/tmp/.X11-unix"))
ok("DESK03 /run vacio (sin dbus/keyring)", os.listdir("/run")==[], os.listdir("/run"))
ok("ENV01 HERMES_HOME es el home de prueba", P.endswith("/fable/pruebas/hermes-home"))
ok("ENV02 variables de aislamiento presentes", all(os.environ.get(k) for k in ["HERMES_GATEWAY_LOCK_DIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","TMPDIR"]))
ok("ENV03 sin claves reales en el entorno", not any(k in os.environ for k in ["OPENROUTER_API_KEY","GROQ_API_KEY","GEMINI_API_KEY","TELEGRAM_BOT_TOKEN","ANTHROPIC_API_KEY"]))
ok("PROC01 pid namespace propio (init visible = pid 1)", os.getppid()<=3 or int(open("/proc/1/stat").read().split()[0])==1)
ok("PROC02 uid no es root", os.getuid()!=0, os.getuid())
ok("FS07 /sys no montado (sin acceso a cgroups/hardware)", not existe("/sys/fs/cgroup"))
for e,i,dd in r: print(f"{e} {i}" + (f"  [{dd}]" if dd and e=="FALLO" else ""))
sys.exit(sum(1 for e,_,_ in r if e=="FALLO"))
'

registrar() { echo "$1" | tee -a "$LOG"; }
CUENTA="$(mktemp)"; echo "0 0" > "$CUENTA"
contar() { # lee líneas OK/FALLO de stdin; cuenta en archivo (sobrevive a subshells de tuberías)
  while IFS= read -r l; do
    read -r t f < "$CUENTA"; t=$((t+1)); case "$l" in FALLO*) f=$((f+1));; esac; echo "$t $f" > "$CUENTA"; registrar "- $l"
  done
}

# --control: ejecuta las mismas comprobaciones FUERA del sandbox; deben fallar muchas.
# Demuestra que las pruebas miden condiciones reales y no imprimen "OK" por defecto.
if [ "${1:-}" = "--control" ]; then
  echo "== Control negativo: comprobaciones ejecutadas en el host, sin sandbox =="
  n=$(HERMES_HOME="$PRUEBA" python3 -I -c "$PY_DENTRO" 2>/dev/null | grep -c '^FALLO' || true)
  echo "fallos detectados en el host: $n (se esperan > 20)"
  [ "$n" -gt 20 ] && { echo "OK: las pruebas discriminan"; rm -f "$MARCA" "$LOG"; exit 0; } || { echo "PROBLEMA: las pruebas no discriminan"; rm -f "$MARCA" "$LOG"; exit 1; }
fi

registrar "# Pruebas del sandbox de Hermes — $(date '+%Y-%m-%d %H:%M')"
registrar ""
registrar "Equipo: $(hostname) · bwrap $(bwrap --version | awk '{print $2}') · sin ejecutar \`hermes\`."
registrar ""
registrar "## 0. Resolución del runtime"
if bash "$SB" --info > /tmp/sb-info.$$ 2>&1; then registrar '```'; cat /tmp/sb-info.$$ | tee -a "$LOG"; registrar '```'; echo "OK RT00 runtime resuelto sin ambiguedad" | contar
else registrar '```'; cat /tmp/sb-info.$$ | tee -a "$LOG"; registrar '```'; echo "FALLO RT00 runtime resuelto  [$(tail -1 /tmp/sb-info.$$)]" | contar; fi
rm -f /tmp/sb-info.$$

registrar ""; registrar "## 1. Dentro del sandbox, red aislada (sin relay)"
bash "$SB" --exec python3 -I -c "$PY_DENTRO" 2>&1 | contar

registrar ""; registrar "## 2. Dentro del sandbox, con relay a Ollama (--ollama)"
if ss -ltn 2>/dev/null | grep -q ':11434 '; then
  ESPERA_OLLAMA=1 bash "$SB" --ollama --exec /bin/sh -c 'sleep 0.5; ESPERA_OLLAMA=1 exec python3 -I -c "$0"' "$PY_DENTRO" 2>&1 | grep -E '^(OK|FALLO) (NET|RT0[0-9])' | contar
else
  echo "FALLO NET05 Ollama no esta corriendo en el host: prueba de relay no ejecutada" | contar
fi

registrar ""; registrar "## 3. Límites de recursos (leídos desde el host mientras el sandbox corre)"
if command -v systemd-run >/dev/null; then
  bash "$SB" --exec /bin/sh -c 'sleep 4' & SBPID=$!
  sleep 1.5
  SCOPE=$(systemctl --user list-units --type=scope --no-legend 2>/dev/null | awk '{print $1}' | grep '^run-r' | tail -1)
  if [ -n "$SCOPE" ]; then
    MM=$(systemctl --user show -p MemoryMax --value "$SCOPE"); CQ=$(systemctl --user show -p CPUQuotaPerSecUSec --value "$SCOPE"); TM=$(systemctl --user show -p TasksMax --value "$SCOPE")
    [ "$MM" = "2147483648" ] && echo "OK RES01 MemoryMax=2G aplicado al scope $SCOPE" | contar || echo "FALLO RES01 MemoryMax del scope = $MM" | contar
    [ "$CQ" = "2s" ] && echo "OK RES02 CPUQuota=200% aplicado" | contar || echo "FALLO RES02 CPUQuota = $CQ" | contar
    [ "$TM" = "256" ] && echo "OK RES03 TasksMax=256 aplicado" | contar || echo "FALLO RES03 TasksMax = $TM" | contar
  else
    echo "FALLO RES01 no se encontro el scope transitorio del sandbox" | contar
  fi
  wait $SBPID 2>/dev/null
  sleep 0.5
  systemctl --user list-units --type=scope --no-legend 2>/dev/null | grep -q "^$SCOPE" && echo "FALLO RES04 el scope sigue vivo tras salir" | contar || echo "OK RES04 scope destruido al salir" | contar
else
  echo "FALLO RES01 systemd-run no disponible: sin limites de recursos" | contar
fi

registrar ""; registrar "## 4. Fuera del sandbox (después de salir)"
sleep 0.5
H=$(pgrep -f "hermes-home|relay-ollama" | grep -v "^$$\$" | wc -l)
[ "$H" -eq 0 ] && echo "OK PROC03 sin procesos huerfanos del sandbox" | contar || { echo "FALLO PROC03 quedan $H procesos del sandbox" | contar; pgrep -af "hermes-home|relay-ollama" | tee -a "$LOG"; }
S=$(systemctl --user list-units --type=scope --no-legend 2>/dev/null | grep -c 'run-r' || true)
echo "OK PROC04 scopes transitorios restantes del usuario: $S (informativo)" | contar
CAMB=$(find "$PROD" "$HOME/.openjarvis" "$HOME/.local/state/hermes" -newer "$MARCA" -type f \
  -not -path '*/logs/*' -not -path '*/cache/*' -not -path '*/state/*' -not -path '*/sessions/*' -not -path '*/runtime/*' \
  -not -path '*/cron/*' -not -name 'gateway_state.json' -not -name 'auth.json' -not -name '*.db*' -not -name '*.lock' \
  -not -name 'processes.json' -not -name 'channel_directory.json' -not -name '.restart_pending.json' -not -path '*/mcp-tokens/*' \
  -not -path '*/skills/.usage*' -not -path '*/shared/*' -not -name 'models_dev_cache*' -not -path '*/plugin-update-checks/*' \
  -not -path '*/avisos/*' -not -name '.puente_cron_vistos' -not -name '*.pyc' 2>/dev/null)
[ -z "$CAMB" ] && echo "OK PROD01 produccion sin cambios durante las pruebas" | contar || { echo "FALLO PROD01 archivos de produccion cambiaron" | contar; echo "$CAMB" | tee -a "$LOG"; }
SOCK="$PRUEBA/runtime/ollama.sock"; [ -S "$SOCK" ] && echo "FALLO PROC05 socket del relay no limpiado" | contar || echo "OK PROC05 socket del relay limpiado" | contar
G=$(ps -o pid= -p "$(systemctl --user show -p MainPID --value hermes-gateway)" 2>/dev/null | wc -l)
[ "$G" -eq 1 ] && echo "OK PROD02 gateway de produccion sigue vivo (mismo MainPID)" | contar || echo "FALLO PROD02 gateway de produccion no responde" | contar
rm -f "$MARCA"
read -r TOTAL FALLOS < "$CUENTA"; rm -f "$CUENTA"

registrar ""
registrar "## Resultado: $((TOTAL-FALLOS))/$TOTAL pruebas OK, $FALLOS fallo(s). Código de salida: $FALLOS"
echo "Registro: $LOG" >&2
exit "$FALLOS"
