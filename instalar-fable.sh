#!/usr/bin/env bash
# instalar-fable.sh — instala en producción, en orden y con respaldo, lo que FABLE dejó preparado y probado.
# (FABLE, 14 nov 2026)   LO EJECUTA WALTER en su terminal: es su autorización expresa.
#
#   bash ~/fable/instalar-fable.sh              muestra el plan, pide escribir SI y lo instala
#   bash ~/fable/instalar-fable.sh --ensayo     solo analiza; no cambia nada
#   bash ~/fable/instalar-fable.sh --deshacer   revierte la última instalación, en orden inverso
#
# Qué instala (cada pieza tiene su propio instalador, pruebas y vuelta atrás):
#   1. Validador v2.3            ~/.hermes/skills/config-validator/        (no reinicia nada)
#   2. B13 mínimo (H1+H2+H5)     ~/.hermes/config.yaml: respaldo solo Lightning, paciencia 300 s, auxiliares gratis
#   3. Reinicio del gateway de Hermes (unos segundos) y aceptación del cambio en el auditor
#   4. B2: criterio de FABLE     ~/.hermes/SOUL.md (se antepone un bloque; nada se borra)
#   5. B14: Jarvis               ~/.openjarvis/hermes_runs.py y jarvis_voz.py (plazo ante silencio + árbitro)
# Qué NO hace: no toca claves ni .env, cron, presencia ni cuentas; no activa la compresión (H3); no llama a modelos.
set -uo pipefail
F="$HOME/fable"; P="$F/propuestas"
MANIFIESTO="$HOME/.claude/backups/fable-instalacion.ultima"
rojo() { printf '\033[31m%s\033[0m\n' "$*"; }; verde() { printf '\033[32m%s\033[0m\n' "$*"; }

ocioso() {
  local a; a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
  [ "${a:-1}" = 0 ] || { echo "Hermes tiene $a agente(s) trabajando."; return 1; }
  if systemctl --user list-units --type=scope --state=running --no-legend --plain 2>/dev/null | grep -q 'hermes-worker-cron-a1f90b93afa0'; then
    echo "Hay una sesión de reposo de Hermes en curso."; return 1; fi
  return 0
}

ensayo() {
  echo "== ENSAYO: nada se modifica =="
  bash "$P/B10/b10.sh" --analizar | sed -n 1,6p
  B13_OMITIR="H3 H4" bash "$P/B13/b13.sh" --analizar
  bash "$P/B2/b2.sh" --analizar
  bash "$P/B14/b14.sh" --analizar
  ocioso && echo "Hermes está ocioso: se puede reiniciar el gateway." || echo "AHORA NO conviene reiniciar el gateway (espere a que termine)."
}

ultimo() { ls -t $1 2>/dev/null | head -1; }

instalar() {
  ensayo; echo
  ocioso || { rojo "Espere a que Hermes termine y vuelva a ejecutar este instalador."; exit 3; }
  read -r -p "Escriba SI (en mayúsculas) para instalar: " r; [ "$r" = "SI" ] || { echo "Cancelado. No se cambió nada."; exit 0; }
  # Segunda ejecución (p. ej. otra terminal que quedó abierta): no pisar el manifiesto de respaldos de la primera.
  if grep -q 'AUX_AJUSTES' "$HOME/.hermes/skills/config-validator/validate.py" 2>/dev/null \
     && grep -q 'BLOQUE FABLE' "$HOME/.hermes/SOUL.md" 2>/dev/null \
     && cmp -s "$HOME/.openjarvis/hermes_runs.py" "$P/B14/hermes_runs.py"; then
    verde "Ya está todo instalado. No se cambió nada."; exit 0
  fi
  mkdir -p "$(dirname "$MANIFIESTO")"
  [ -s "$MANIFIESTO" ] && cp -p "$MANIFIESTO" "$MANIFIESTO.anterior.$(date +%Y%m%d-%H%M%S)"
  : > "$MANIFIESTO"
  paso() { echo; echo "──── $1"; }
  fallo() { rojo "PROBLEMA en: $1"; echo "Lo ya instalado se revierte con:  bash $0 --deshacer"; exit 4; }

  paso "1/5 Validador v2.3"
  FABLE_B10_OK=1 bash "$P/B10/b10.sh" --aplicar || fallo "validador"
  echo "validador=$(ultimo "$HOME/.claude/backups/config-validator.*.pre-B10.tar.gz")" >> "$MANIFIESTO"

  paso "2/5 B13 mínimo en config.yaml"
  FABLE_B13_OK=1 B13_OMITIR="H3 H4" bash "$P/B13/b13.sh" --aplicar || fallo "B13"
  echo "config=$(ultimo "$HOME/.claude/backups/config.yaml.*.pre-B13")" >> "$MANIFIESTO"

  paso "3/5 Auditor y reinicio del gateway"
  /usr/bin/python3 "$P/comun/aceptar_config.py" || fallo "aceptar_config"
  systemctl --user restart hermes-gateway || fallo "reinicio del gateway"
  local ok=1; for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8642/health)" = 200 ] && { ok=0; break; }; done
  [ $ok = 0 ] && verde "Gateway arriba (/health 200)" || fallo "el gateway no respondió en 60 s"
  echo "gateway=reiniciado" >> "$MANIFIESTO"

  paso "4/5 Criterio de FABLE en SOUL.md"
  FABLE_B2_OK=1 bash "$P/B2/b2.sh" --aplicar || fallo "B2"
  echo "soul=$(ultimo "$HOME/.claude/backups/SOUL.md.*.pre-B2")" >> "$MANIFIESTO"

  paso "5/5 Jarvis: plazo ante silencio y árbitro"
  FABLE_B14_OK=1 bash "$P/B14/b14.sh" --aplicar || fallo "B14"
  echo "jarvis=$(ultimo "$HOME/.claude/backups/jarvis.*.pre-B14.tar.gz")" >> "$MANIFIESTO"

  echo; verde "TERMINADO. Respaldos anotados en $MANIFIESTO"
  echo "Falta un paso suyo: cierre la ventana de JARVIS y ábrala otra vez para que cargue su código nuevo:"
  echo "    bash ~/.openjarvis/jarvis.sh"
  echo "Si algo no le gusta:  bash $0 --deshacer"
}

deshacer() {
  [ -s "$MANIFIESTO" ] || { echo "No hay una instalación anotada en $MANIFIESTO"; exit 2; }
  # shellcheck disable=SC1090
  local validador="" config="" soul="" jarvis="" gateway=""; . "$MANIFIESTO"
  cat "$MANIFIESTO"; read -r -p "Escriba SI para revertir todo lo anterior: " r; [ "$r" = "SI" ] || { echo "Cancelado."; exit 0; }
  [ -n "$jarvis" ] && bash "$P/B14/b14.sh" --revertir "$jarvis"
  [ -n "$soul" ] && bash "$P/B2/b2.sh" --revertir "$soul"
  if [ -n "$config" ]; then      # primero el config, después el validador (el v2.2 no entiende free_only)
    bash "$P/B13/b13.sh" --revertir "$config" && /usr/bin/python3 "$P/comun/aceptar_config.py"
    if ocioso; then systemctl --user restart hermes-gateway && echo "Gateway reiniciado"; else rojo "Reinicie el gateway cuando Hermes termine: systemctl --user restart hermes-gateway"; fi
  fi
  [ -n "$validador" ] && bash "$P/B10/b10.sh" --revertir "$validador"
  mv -f "$MANIFIESTO" "$MANIFIESTO.revertida.$(date +%Y%m%d-%H%M%S)"
  echo "Revertido. Reabra Jarvis si lo había reabierto con el código nuevo."
}

case "${1:-}" in
  --ensayo)   ensayo ;;
  --deshacer) deshacer ;;
  "")         instalar ;;
  *)          sed -n 2,17p "$0"; exit 1 ;;
esac
