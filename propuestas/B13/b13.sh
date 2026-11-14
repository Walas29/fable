#!/usr/bin/env bash
# B13 — configuración del motor de IA de Hermes (tiempos, respaldo, compresión, auxiliares).  (FABLE, 13 nov 2026)
#
# *** PROPUESTA. NO APLICADA. Aplicarla exige la autorización expresa de Walter (FABLE_B13_OK=1). ***
#
# Cambia SOLO ~/.hermes/config.yaml, en 5 bloques exactos (detalle en b13_parche.py y docs/B13-motor-ia-propuesta.md):
#   H1 fallback_providers      Groq sale de la cadena del agente principal (413 medido); queda Nemotron Lightning.
#   H2 providers.openrouter    stale_timeout_seconds: 300   (hoy: mínimo fijo de 600 s del código de Hermes).
#   H3 compression             threshold_tokens: 200000     (hoy: 0,50 de 1 M = 500.000, nunca actúa).
#   H4 agent                   api_max_retries: 2           (hoy: 3).
#   H5 auxiliary               free_only: true + openrouter_model :free + paciencia del resumen de compresión.
# NO toca: claves, cron (jobs.json), presencia, Jarvis, SOUL, skills, el modelo principal, el STT/TTS.
# NO reinicia nada: Hermes relee config.yaml al reiniciar el gateway, que hace Walter con Hermes ocioso.
#
# ETAPAS (recomendado tras la auditoría): B13_OMITIR=H3 aplica H1,H2,H4,H5 (sin tocar la compresión);
#   más adelante B13_SOLO=H3 aplica solo la compresión. Sin variables: los 5 bloques. Ver docs/B13-auditoria-seguridad.md.
# Subcomandos: --analizar (defecto) | --diff | --aplicar (FABLE_B13_OK=1) | --verificar | --revertir <respaldo>
# HERMES_CONFIG permite probar sobre una copia. Respaldos: ~/.claude/backups/ y ~/fable/respaldos/B13/.
set -uo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
CFG="${HERMES_CONFIG:-$HOME/.hermes/config.yaml}"
PARCHE="$AQUI/b13_parche.py"
VALIDADOR="$AQUI/../config-validator/validate.py"      # v2.3 de la propuesta (se usa para verificar)
VALIDADOR_INSTALADO="${B13_VALIDADOR_INSTALADO:-$HOME/.hermes/skills/config-validator/validate.py}"
ACEPTAR="$AQUI/../comun/aceptar_config.py"
FECHA="$(date +%Y%m%d-%H%M%S)"
BAK1="${B13_BAK_DIR:-$HOME/.claude/backups}/config.yaml.$FECHA.pre-B13"
if [ -n "${B13_BAK_DIR:-}" ]; then BAK2="$B13_BAK_DIR/copia/config.yaml.$FECHA.pre-B13"; else BAK2="$HOME/fable/respaldos/B13/config.yaml.$FECHA.pre-B13"; fi
# Con este intérprete se prueba también: es el que usan los cron de Hermes (sin PyYAML; cae a yaml_compat)
PY_BASE="$(ls "$HOME"/.hermes/tools/python-*/bin/python3 2>/dev/null | head -1)"

analizar() {
  echo "== B13 · Análisis — $(date '+%Y-%m-%d %H:%M') =="
  echo "Config: $CFG"
  if /usr/bin/python3 -I "$PARCHE" --comprobar "$CFG" >/dev/null 2>&1; then echo "Estado: B13 YA ESTÁ aplicado."
  elif /usr/bin/python3 -I "$PARCHE" --diff "$CFG" >/dev/null 2>&1; then echo "Estado: B13 se puede aplicar (los 5 bloques están tal cual)."
  else echo "Estado: un bloque no coincide: NO aplicar sin revisar a mano."; fi
  if grep -q 'AUX_AJUSTES' "$VALIDADOR_INSTALADO" 2>/dev/null; then echo "Validador instalado: v2.3 (entiende free_only) ✓"
  else echo "Validador instalado: v2.2 → hay que instalar el v2.3 ANTES (b10.sh --aplicar)"; fi
  echo "Agentes activos ahora: $(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2) (reiniciar el gateway solo con 0)"
}

verificar() {
  echo "--- Verificación B13 ---"
  local ok=0 out
  for py in /usr/bin/python3 "$PY_BASE"; do
    [ -x "$py" ] || continue
    out="$("$py" -I "$PARCHE" --comprobar "$CFG" 2>&1)"; rc=$?
    if [ $rc -eq 0 ]; then echo "OK  valores de B13 ($py)"; else echo "MAL $py: $out"; ok=1; fi
  done
  # El validador de costo/privacidad (B10) debe seguir sin fallos
  local v; v="$(HERMES_CONFIG="$CFG" CV_BUZON= CV_LOG=/dev/null /usr/bin/python3 -I "$VALIDADOR" --sin-buzon --sin-log 2>&1 >/dev/null)"
  if echo "$v" | grep -q '  - FALLO'; then echo "MAL validador:"; echo "$v" | grep '  - FALLO' | cut -c1-120; ok=1; else echo "OK  validador de costo/privacidad: 0 fallos"; fi
  [ "$ok" -eq 0 ] && echo "OK B13" || echo "ATENCIÓN B13: revisar"
  return "$ok"
}

aplicar() {
  [ "${FABLE_B13_OK:-}" = 1 ] || { echo "NIVEL 3: aplicar B13 requiere FABLE_B13_OK=1 (autorización expresa de Walter)." >&2; exit 2; }
  [ -f "$CFG" ] || { echo "PROBLEMA: no existe $CFG" >&2; exit 3; }
  # ORDEN OBLIGATORIO: el validador v2.2 instalado rechaza `auxiliary.free_only` como "tarea DESCONOCIDA" y daría un
  # FALLO falso en cada sesión de Hermes. El v2.3 (b10.sh) ya entiende esos ajustes: se instala ANTES.
  grep -q 'AUX_AJUSTES' "$VALIDADOR_INSTALADO" 2>/dev/null || {
    echo "PROBLEMA: el validador instalado no es el v2.3 ($VALIDADOR_INSTALADO). Primero:" >&2
    echo "  FABLE_B10_OK=1 bash $AQUI/../B10/b10.sh --aplicar     (no reinicia nada)" >&2; exit 3; }
  mkdir -p "$(dirname "$BAK1")" "$(dirname "$BAK2")"
  /usr/bin/python3 -I "$PARCHE" --diff "$CFG" >/dev/null || { echo "PROBLEMA: algún bloque no está tal cual; no se tocó nada." >&2; exit 3; }
  cp -p "$CFG" "$BAK1" && cp -p "$CFG" "$BAK2" || { echo "PROBLEMA: no se pudo respaldar" >&2; exit 3; }
  echo "Respaldo: $BAK1  y  $BAK2"
  /usr/bin/python3 -I "$PARCHE" --aplicar "$CFG" || { echo "PROBLEMA al aplicar; restaura con --revertir $BAK1" >&2; exit 4; }
  verificar || { echo "La verificación falló: restaura con  $0 --revertir $BAK1" >&2; exit 4; }
  cat <<EOF
Aplicado en el archivo. Hermes NO lo usa todavía: lee config.yaml al arrancar.
Siguiente (lo decide Walter, con Hermes ocioso: active_agents = 0 y sin sesión de reposo en curso):
  systemctl --user restart hermes-gateway
  python3 $ACEPTAR      # acepta SOLO el cambio de config en el auditor y conserva 'congelado'
EOF
}

revertir() {
  local bak="${1:-}"; [ -f "$bak" ] || { echo "Uso: $0 --revertir <respaldo>" >&2; exit 2; }
  cp -p "$bak" "$CFG" && echo "Restaurado $CFG desde $bak"
  echo "Si el gateway ya se había reiniciado con B13: reiniciarlo otra vez y volver a ejecutar $ACEPTAR"
}

case "${1:---analizar}" in
  --analizar|"") analizar ;;
  --diff)        /usr/bin/python3 -I "$PARCHE" --diff "$CFG" ;;
  --aplicar)     aplicar ;;
  --verificar)   verificar ;;
  --revertir)    shift; revertir "${1:-}" ;;
  *) sed -n '2,20p' "$0"; exit 1 ;;
esac
