#!/usr/bin/env bash
# B9 — retirar Gemini de las rutas sensibles de Hermes (fallback + TTS).  (FABLE, 13 nov 2026)
#
# Motivo: el nivel gratuito de Gemini usa prompts y respuestas para entrenar y los revisan humanos
# (términos oficiales). Hoy Gemini es el PRIMER fallback de razonamiento y el proveedor de TTS de
# Hermes. B9 lo quita de ambos:
#   fallback_providers:  Gemini fuera; queda Groq (contrato no-entrena) primero y OpenRouter después.
#   tts.provider:        "gemini" -> "edge"  (gratis, sin cuenta ni clave = sin cobro posible; no entrena).
#                        El TTS de Hermes solo se usa con Telegram, hoy desactivado. Para privacidad
#                        total habría que instalar un TTS local (Nivel 3, fuera de B9).
#
# NO toca el modelo principal (OpenRouter nemotron), ni STT, ni claves, ni cuentas.
# Reemplaza BLOQUES DE TEXTO EXACTOS (no sed por línea): si el bloque no está tal cual, aborta.
#
# Subcomandos:  --analizar (defecto, solo lectura) | --aplicar (exige FABLE_B9_OK=1) | --revertir <bak> | --verificar
# Respeta HERMES_CONFIG (para probar sobre una copia). Respaldo en ~/.claude/backups/ y ~/fable/respaldos/B9/.
set -uo pipefail

CFG="${HERMES_CONFIG:-$HOME/.hermes/config.yaml}"
VALIDADOR="$(cd "$(dirname "$0")/../config-validator" && pwd)/validate.py"
FECHA="$(date +%Y%m%d-%H%M%S)"
BAK1="$HOME/.claude/backups/config.yaml.$FECHA.pre-B9"
BAK2="$HOME/fable/respaldos/B9/config.yaml.$FECHA.pre-B9"

FB_VIEJO='fallback_providers:
  # Gemini plan gratis (otro proveedor: cubre si OpenRouter se satura). Usa GEMINI_API_KEY
  - provider: gemini
    model: gemini-3.8-flash
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
  - provider: custom:groq
    model: qwen/qwen3.8-27b'
FB_NUEVO='fallback_providers:
  # B9 (13 nov 2026): Gemini retirado — su nivel gratis entrena con los datos (términos oficiales).
  # Orden por privacidad: Groq (Services Agreement §4.2: no entrena) primero, OpenRouter después.
  - provider: custom:groq
    model: qwen/qwen3.8-27b
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free'

TTS_VIEJO='tts:
  provider: "gemini"'
TTS_NUEVO='tts:
  # B9 (13 nov 2026): Gemini TTS -> Edge (gratis, sin cuenta ni clave; no entrena). El TTS de Hermes
  # solo actúa con Telegram, hoy desactivado. Privacidad total: instalar un TTS local (Nivel 3).
  provider: "edge"'

existe_bloque() { python3 -I - "$1" "$2" <<'PY'
import sys
cfg, bloque = sys.argv[1], sys.argv[2]
print("1" if bloque in open(cfg, encoding="utf-8").read() else "0")
PY
}

reemplazar() { python3 -I - "$1" "$2" "$3" <<'PY'
import sys
cfg, viejo, nuevo = sys.argv[1], sys.argv[2], sys.argv[3]
t = open(cfg, encoding="utf-8").read()
if t.count(viejo) != 1:
    sys.exit(f"bloque no encontrado exactamente una vez ({t.count(viejo)})")
open(cfg, "w", encoding="utf-8").write(t.replace(viejo, nuevo, 1))
PY
}

analizar() {
  echo "== B9 · Análisis — $(date '+%Y-%m-%d %H:%M') =="
  echo "Config: $CFG"
  echo "Bloque fallback con Gemini presente:  $([ "$(existe_bloque "$CFG" "$FB_VIEJO")" = 1 ] && echo sí || echo 'NO (ya cambiado o distinto)')"
  echo "TTS provider gemini presente:          $([ "$(existe_bloque "$CFG" "$TTS_VIEJO")" = 1 ] && echo sí || echo 'NO')"
  echo
  echo "Tras B9: fallback = Groq, OpenRouter (sin Gemini); tts.provider = edge."
  echo "Validador esperado: 0 FALLOS (quedan avisos de privacidad de OpenRouter y Edge)."
}

verificar() {
  echo "--- Verificación B9 ---"
  local fallos
  HERMES_CONFIG="$CFG" CV_BUZON= CV_LOG=/dev/null CV_HOY="$(date +%F)" python3 -I "$VALIDADOR" --sin-buzon >/dev/null 2>/tmp/b9-verif.$$
  fallos=$(grep -c '  - FALLO' /tmp/b9-verif.$$ 2>/dev/null); fallos=${fallos:-0}
  local gem; gem=$(grep -c 'gemini' /tmp/b9-verif.$$ 2>/dev/null); gem=${gem:-0}
  echo "FALLOS del validador: $fallos"; grep '  - FALLO' /tmp/b9-verif.$$ | cut -c1-110
  echo "menciones de 'gemini' en el veredicto: $gem"
  rm -f /tmp/b9-verif.$$
  if [ "$fallos" -eq 0 ]; then echo "OK B9: sin fallos de costo/privacidad"; return 0
  else echo "ATENCIÓN B9: aún hay fallos"; return 1; fi
}

aplicar() {
  [ "${FABLE_B9_OK:-}" = 1 ] || { echo "NIVEL 3: aplicar B9 requiere FABLE_B9_OK=1 (autorización de Walter)." >&2; exit 2; }
  [ -f "$CFG" ] || { echo "PROBLEMA: no existe $CFG" >&2; exit 3; }
  [ "$(existe_bloque "$CFG" "$FB_VIEJO")" = 1 ] || { echo "PROBLEMA: el bloque fallback no está tal cual; revisar a mano." >&2; exit 3; }
  [ "$(existe_bloque "$CFG" "$TTS_VIEJO")" = 1 ] || { echo "PROBLEMA: el bloque tts no está tal cual; revisar a mano." >&2; exit 3; }
  mkdir -p "$(dirname "$BAK1")" "$(dirname "$BAK2")"
  cp -p "$CFG" "$BAK1" && cp -p "$CFG" "$BAK2" && echo "Respaldo: $BAK1  y  $BAK2"
  reemplazar "$CFG" "$FB_VIEJO" "$FB_NUEVO" || { echo "PROBLEMA al cambiar fallback; restaura con --revertir $BAK1" >&2; exit 4; }
  reemplazar "$CFG" "$TTS_VIEJO" "$TTS_NUEVO" || { echo "PROBLEMA al cambiar tts; restaura con --revertir $BAK1" >&2; exit 4; }
  # Validación sintáctica del YAML resultante (sin red)
  python3 -I - "$CFG" <<'PY' || { echo "PROBLEMA: el YAML resultante no parsea; revierte." >&2; exit 4; }
import sys
try:
    import yaml; load = yaml.safe_load
except ImportError:
    sys.path.insert(0, __import__("os").path.expanduser("~/.hermes/hermes-agent")); import hermes_yaml as y; load = y.safe_load
load(open(sys.argv[1], encoding="utf-8")); print("YAML OK")
PY
  echo "Aplicado. Hermes relee config.yaml al reiniciar el gateway (con Hermes ocioso):"
  echo "  systemctl --user restart hermes-gateway"
  echo "El auditor avisará 'config.yaml cambió'; acepta el nuevo estado con:"
  echo "  python3 ~/.hermes/scripts/auditor.py --aceptar   (o hermes-reanudar)"
  verificar
}

revertir() {
  local bak="${1:-}"; [ -f "$bak" ] || { echo "Uso: $0 --revertir <respaldo>  (en ~/.claude/backups/ o ~/fable/respaldos/B9/)" >&2; exit 2; }
  cp -p "$bak" "$CFG" && echo "Restaurado $CFG desde $bak"
}

case "${1:---analizar}" in
  --analizar|"") analizar ;;
  --aplicar)     aplicar ;;
  --verificar)   verificar ;;
  --revertir)    shift; revertir "${1:-}" ;;
  *) sed -n '2,20p' "$0"; exit 1 ;;
esac
