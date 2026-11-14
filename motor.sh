#!/usr/bin/env bash
# motor.sh — elige el motor de Jarvis.  (FABLE, 14 nov 2026)   LO EJECUTA WALTER: es su autorización.
#
#   bash ~/fable/motor.sh              estado: qué motor está puesto y el saldo real de DeepSeek
#   bash ~/fable/motor.sh deepseek     Jarvis -> DeepSeek V4.1 Flash (DE PAGO, tope = saldo prepago); cron sigue gratis
#   bash ~/fable/motor.sh gratis       vuelve todo al Nemotron gratuito
#
# Cambia solo ~/.hermes/config.yaml (3 bloques, con respaldo), actualiza el validador a v2.4 si hace falta, acepta el
# cambio en el auditor y reinicia el gateway de Hermes (unos segundos). No toca claves, cron, presencia ni Jarvis.
set -uo pipefail
F="$HOME/fable"; P="$F/propuestas"
CFG="${MOTOR_CONFIG:-$HOME/.hermes/config.yaml}"
VAL_INST="${MOTOR_VALIDADOR:-$HOME/.hermes/skills/config-validator/validate.py}"
BAKDIR="${MOTOR_BAK_DIR:-$HOME/.claude/backups}"
PRUEBA="${MOTOR_PRUEBA:-}"        # =1 en pruebas: no reinicia el gateway ni toca el auditor ni el validador real
rojo() { printf '\033[31m%s\033[0m\n' "$*"; }; verde() { printf '\033[32m%s\033[0m\n' "$*"; }

ocioso() {
  local a; a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
  [ "${a:-1}" = 0 ] || { echo "Hermes tiene $a agente(s) trabajando."; return 1; }
  systemctl --user list-units --type=scope --state=running --no-legend --plain 2>/dev/null | grep -q 'hermes-worker-cron-a1f90b93afa0' \
    && { echo "Hay una sesión de reposo de Hermes en curso."; return 1; }
  return 0
}
saldo() { /usr/bin/python3 -B "$P/B16/saldo_deepseek.py" 2>/dev/null; }

estado() {
  local m; m="$(/usr/bin/python3 -I "$P/B16/motor_parche.py" estado "$CFG")"
  echo "Motor de Jarvis: $m"
  case "$m" in
    deepseek) echo "  Jarvis -> deepseek-flash (DeepSeek, de pago). Respaldo: Nemotron Ultra gratis y luego Lightning. Cron: gratis.";;
    gratis)   echo "  Todo en Nemotron Ultra gratuito (OpenRouter). Respaldo: Lightning.";;
    *)        rojo "  El config está a medias: no cambie nada y avise a FABLE.";;
  esac
  [ -n "$PRUEBA" ] || echo "Saldo de DeepSeek: $(saldo)"
}

cambiar() {
  local modo="$1" actual; actual="$(/usr/bin/python3 -I "$P/B16/motor_parche.py" estado "$CFG")"
  [ "$actual" = "$modo" ] && { verde "Ya está en «$modo». No se cambió nada."; exit 0; }
  [ "$actual" = mixto ] && { rojo "El config está a medias; no se toca."; exit 3; }
  if [ "$modo" = deepseek ] && [ -z "$PRUEBA" ]; then
    local s; s="$(saldo)"; echo "Saldo de DeepSeek: $s"
    echo "$s" | grep -q '"disponible": true' || { rojo "DeepSeek no tiene saldo disponible o la clave no responde: no se cambia."; exit 3; }
    cat <<'AVISO'

ANTES DE SEGUIR, lea esto:
 - Es DE PAGO: se descuenta de su saldo prepago de DeepSeek. Cuando se acabe, Jarvis vuelve solo al modelo gratuito.
 - PRIVACIDAD: DeepSeek no garantiza no entrenar con lo que se envía. Todo lo que hable con Jarvis, y el historial que
   Jarvis ya tiene guardado, irá a DeepSeek. No lo use para asuntos de la Fundación, de menores, de clientes ni claves.
 - Se deshace con:  bash ~/fable/motor.sh gratis
AVISO
  fi
  if [ -z "$PRUEBA" ]; then
    ocioso || { rojo "Espere a que Hermes termine y vuelva a intentarlo."; exit 3; }
    read -r -p "Escriba SI (en mayúsculas) para poner el motor «$modo»: " r; [ "$r" = "SI" ] || { echo "Cancelado. No se cambió nada."; exit 0; }
    if ! grep -q 'RUTAS_API_SERVER' "$VAL_INST" 2>/dev/null; then
      echo "──── Validador v2.4 (entiende la ruta de pago autorizada)"
      FABLE_B10_OK=1 bash "$P/B10/b10.sh" --aplicar || { rojo "PROBLEMA con el validador; no se cambió el motor."; exit 4; }
    fi
  else
    [ "${FABLE_B16_OK:-}" = 1 ] || { echo "NIVEL 3: requiere FABLE_B16_OK=1" >&2; exit 2; }
  fi
  local bak="$BAKDIR/config.yaml.$(date +%Y%m%d-%H%M%S).pre-motor-$modo"
  mkdir -p "$BAKDIR" && cp -p "$CFG" "$bak" || { rojo "No se pudo respaldar."; exit 3; }
  /usr/bin/python3 -I "$P/B16/motor_parche.py" "$modo" "$CFG" || { rojo "No se cambió nada."; exit 4; }
  # El validador de costo debe seguir sin FALLOS (con la ruta de pago solo deja un AVISO)
  local v; v="$(HERMES_CONFIG="$CFG" CV_BUZON= CV_LOG=/dev/null CV_ESTADO= /usr/bin/python3 -I "$P/config-validator/validate.py" --sin-buzon --sin-log 2>&1 >/dev/null)"
  if echo "$v" | grep -q '  - FALLO'; then
    echo "$v" | grep '  - FALLO' | cut -c1-140; cp -p "$bak" "$CFG"; rojo "El validador encontró fallos: config restaurado, nada cambió."; exit 4
  fi
  echo "Respaldo: $bak"
  if [ -z "$PRUEBA" ]; then
    /usr/bin/python3 "$P/comun/aceptar_config.py" || rojo "AVISO: no pude aceptar el cambio en el auditor (avisará una vez)."
    systemctl --user restart hermes-gateway
    local ok=1; for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8642/health)" = 200 ] && { ok=0; break; }; done
    [ $ok = 0 ] && verde "Gateway arriba (/health 200)" || { rojo "El gateway no respondió: restaure con  cp -p $bak $CFG  y reinícielo."; exit 4; }
  fi
  verde "TERMINADO. Motor de Jarvis: $modo"
  [ "$modo" = deepseek ] && echo "Dé una orden a Jarvis y avise a FABLE para que compruebe que la contestó DeepSeek."
  return 0
}

case "${1:-estado}" in
  estado)   estado ;;
  deepseek) cambiar deepseek ;;
  gratis)   cambiar gratis ;;
  *)        sed -n 2,10p "$0"; exit 1 ;;
esac
