#!/usr/bin/env bash
# encierro.sh — E1/B21-ligero: encierra el gateway de Hermes ENTERO con el sandbox de systemd.  (FABLE, 16 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/encierro.sh           lo instala (pide SI)
#   bash ~/fable/encierro.sh quitar    lo quita (pide SI)
# Qué cambia: un archivo nuevo ~/.config/systemd/user/hermes-gateway.service.d/b21-encierro.conf (copia de
# propuestas/B21/gateway-encierro.conf) y un parche de 3 líneas al vigilante (auditor.py, con respaldo: tolera no poder
# leer el crontab dentro del encierro). NO toca config.yaml, .env ni la caja B20.
# Efecto: casa en solo lectura salvo las carpetas de trabajo de Hermes; config.yaml, SOUL.md y scripts de vigilancia en solo lectura;
# credenciales de Claude, SSH, navegadores personales, llaveros y telegram.env invisibles. Lo heredan computer_use, navegador,
# skills, MCP y los workers de cron (systemd-run --scope).
# Antes de instalar repite la prueba en un proceso temporal; si el gateway no vuelve, quita el archivo, reinicia y sale con PROBLEMA.
set -uo pipefail
AQUI="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)/propuestas/B21"; SRC="${ENCIERRO_SRC:-$AQUI/gateway-encierro.conf}"
DIR="${ENCIERRO_DROPIN_DIR:-$HOME/.config/systemd/user/hermes-gateway.service.d}"; DROP="$DIR/b21-encierro.conf"
SALUD="${ENCIERRO_SALUD_URL:-http://127.0.0.1:8642/health}"
AUD="${ENCIERRO_AUDITOR:-$HOME/.hermes/scripts/auditor.py}"; PARCHE_AUD="$AQUI/auditor_crontab.py"; BAKDIR="${ENCIERRO_BAK_DIR:-$HOME/.claude/backups}"
# El vigilante de Hermes corre DENTRO del encierro, donde `crontab -l` no se puede leer: sin este parche congelaría la autonomía.
vigilante() { /usr/bin/python3 -I "$PARCHE_AUD" "$1" "$AUD" >/dev/null; }
ACC=instalar; [ "${1:-}" = quitar ] && ACC=quitar
problema() { echo "PROBLEMA: $*"; exit "${CODIGO:-5}"; }
salud() { for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "$SALUD")" = 200 ] && return 0; done; return 1; }
reiniciar() { systemctl --user daemon-reload && systemctl --user restart hermes-gateway && salud; }
pid_gw() { systemctl --user show hermes-gateway -p MainPID --value; }

echo "Encierro E1: $([ -f "$DROP" ] && echo puesto || echo ausente) · acción: $ACC"
if [ "$ACC" = instalar ] && [ -f "$DROP" ]; then echo "Ya estaba puesto. Nada cambió."; exit 0; fi
if [ "$ACC" = quitar ] && [ ! -f "$DROP" ]; then echo "Ya estaba quitado. Nada cambió."; exit 0; fi

if [ "$ACC" = instalar ]; then
  [ "$HOME" = "${ENCIERRO_CASA:-/home/walas}" ] || { CODIGO=3 problema "el encierro tiene rutas de /home/walas y HOME es $HOME. Nada cambió."; }
  [ -f "$SRC" ] || { CODIGO=3 problema "falta $SRC. Nada cambió."; }
  [ -f "$DIR/b20-caja.conf" ] || echo "Aviso: la caja B20 no está puesta; el encierro funciona igual, pero conviene tener las dos."
  echo "Prueba previa en un proceso temporal (unos 20 s)…"
  if ! out="$(bash "${ENCIERRO_PRUEBA:-$AQUI/prueba_encierro.sh}" 2>&1)"; then echo "$out" | grep -E '^FALLA'; CODIGO=3 problema "la prueba previa falló. Nada cambió."; fi
  echo "Prueba previa: $(echo "$out" | grep -c '^ok') comprobaciones bien (credenciales ocultas, casa en solo lectura, caja B20, cron y navegador funcionan)."
fi
a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
[ "${a:-1}" = 0 ] || { CODIGO=3 problema "Hermes está trabajando (${a:-?} agente/s). Intente luego. Nada cambió."; }
read -r -p "Escriba SI para continuar (reinicia el gateway; Jarvis queda unos segundos sin Hermes): " r; [ "$r" = "SI" ] || { echo "Cancelado. Nada cambió."; exit 0; }

if [ "$ACC" = quitar ]; then
  mv "$DROP" "$DROP.retirado.$(date +%Y%m%d-%H%M%S)" || { CODIGO=4 problema "no pude retirar $DROP."; }
  vigilante quitar || echo "Aviso: no pude devolver el vigilante a su versión original (respaldo en $BAKDIR/auditor.py.*.pre-E1)."
  reiniciar || { CODIGO=6 problema "quité el encierro pero el gateway no vuelve. Revise: systemctl --user status hermes-gateway"; }
  echo "TERMINADO: encierro quitado; el gateway vuelve a ver la casa como antes."; exit 0
fi

bak="$BAKDIR/auditor.py.$(date +%Y%m%d-%H%M%S).pre-E1"
mkdir -p "$BAKDIR" && cp -p "$AUD" "$bak" && cmp -s "$AUD" "$bak" || { CODIGO=3 problema "no pude respaldar el vigilante. Nada cambió."; }
vigilante aplicar || { cp -p "$bak" "$AUD"; CODIGO=3 problema "no pude preparar el vigilante para el encierro. Nada cambió."; }
mkdir -p "$DIR" && tmp="$DROP.tmp.$$" && cp "$SRC" "$tmp" && mv "$tmp" "$DROP" && cmp -s "$SRC" "$DROP" || { rm -f "${tmp:-}"; vigilante quitar; CODIGO=4 problema "no pude escribir $DROP; vigilante devuelto a su versión original."; }
deshacer() { mv "$DROP" "$DROP.fallido.$(date +%Y%m%d-%H%M%S)"; vigilante quitar; if reiniciar; then CODIGO=5 problema "$1; quité el encierro y el gateway funciona como antes."; else CODIGO=6 problema "$1; quité el encierro pero el gateway no vuelve. Revise: systemctl --user status hermes-gateway"; fi; }
inicio=$(date +%s)
reiniciar || deshacer "el gateway no arrancó con el encierro"
p="$(pid_gw)"
grep -q "NoNewPrivs:	1" "${ENCIERRO_STATUS_FILE:-/proc/$p/status}" 2>/dev/null || deshacer "el gateway arrancó sin el encierro (no_new_privs inactivo)"
awk '$5=="/home/walas"{print $6}' "${ENCIERRO_MOUNTINFO_FILE:-/proc/$p/mountinfo}" 2>/dev/null | grep -q '^ro' \
  || deshacer "el gateway arrancó sin la casa en solo lectura"
sleep 5; [ "$(stat -c %Y "$HOME/.hermes/gateway_state.json" 2>/dev/null || echo 0)" -ge "$inicio" ] || deshacer "el gateway no pudo escribir su estado en ~/.hermes"
# Prueba real del cron: alguna tarea (sesion-reposo corre cada 2 min) debe ejecutarse con el encierro puesto. Hasta 4 min.
cron_corre() { /usr/bin/python3 -I -c "import json,sys,datetime as d
j=json.load(open(sys.argv[1])); j=j.get('jobs',j) if isinstance(j,dict) else j
t=[d.datetime.fromisoformat(x['last_run_at']).timestamp() for x in j if x.get('last_run_at')]
sys.exit(0 if t and max(t)>=float(sys.argv[2]) else 1)" "${ENCIERRO_JOBS:-$HOME/.hermes/cron/jobs.json}" "$inicio"; }
echo "Espero a que corra una tarea programada con el encierro puesto (hasta 4 min)…"
ok_cron=1; for _ in $(seq 1 48); do cron_corre && { ok_cron=0; break; }; sleep 5; done
[ $ok_cron = 0 ] || deshacer "ninguna tarea programada corrió en 4 minutos con el encierro"
[ "$(/usr/bin/python3 -I "$PARCHE_AUD" estado "$AUD")" = puesto ] || deshacer "el vigilante no quedó preparado para el encierro"
echo "Respaldo del vigilante: $bak"
echo "Gateway arriba (/health 200), encerrado (no_new_privs, casa en solo lectura), escribe su estado y una tarea programada ya corrió encerrada."
echo "TERMINADO. Comprueba tú mismo: grep NoNewPrivs /proc/\$(systemctl --user show hermes-gateway -p MainPID --value)/status  → debe decir 1."
echo "Y pídele a Jarvis algo normal (por ejemplo «abre el navegador en wikipedia.org y dime el título»): debe funcionar igual que antes."
echo "Si algo legítimo falla por «solo lectura», avísame qué carpeta era. Vuelta atrás: bash ~/fable/encierro.sh quitar"
