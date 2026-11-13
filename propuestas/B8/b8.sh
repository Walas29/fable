#!/usr/bin/env bash
# B8 (opción b) — desactivar el MCP `canva` de Hermes.  (FABLE, 13 nov 2026)
#
# Hecho: en cada arranque y cada ~5 min el gateway intenta conectar con mcp.canva.com y falla
# ("non-interactive environment and no cached tokens"): 14 intentos fallidos entre 06:22 y 07:30.
# Opción a (si Walter quiere Canva desde Hermes): él ejecuta `hermes mcp login canva` en su terminal.
# Opción b (este script): `enabled: true` -> `false` en el bloque exacto de canva. Reversible.
# Tras aplicar: reiniciar el gateway con Hermes ocioso y aceptar SOLO el cambio de config en el
# auditor con ../comun/aceptar_config.py (conserva `congelado`; `auditor.py --aceptar` lo borraría).
#
# Subcomandos: --analizar | --aplicar (FABLE_B8_OK=1) | --verificar | --revertir <bak>
set -uo pipefail

CFG="${HERMES_CONFIG:-$HOME/.hermes/config.yaml}"
FECHA="$(date +%Y%m%d-%H%M%S)"
BAK1="${B8_BAK_DIR:-$HOME/.claude/backups}/config.yaml.$FECHA.pre-B8"
if [ -n "${B8_BAK_DIR:-}" ]; then BAK2_DIR="$B8_BAK_DIR/copia"; else BAK2_DIR="$HOME/fable/respaldos/B8"; fi
BAK2="$BAK2_DIR/config.yaml.$FECHA.pre-B8"
ACEPTAR="$(cd "$(dirname "$0")/../comun" && pwd)/aceptar_config.py"

VIEJO='  canva:
    url: https://mcp.canva.com/mcp
    auth: oauth
    enabled: true'
NUEVO='  canva:
    url: https://mcp.canva.com/mcp
    auth: oauth
    # B8 (13 nov 2026): desactivado; fallaba OAuth cada ~5 min. Para usarlo: `hermes mcp login canva` y poner true.
    enabled: false'

cuenta() { python3 -I - "$CFG" "$1" <<'PY'
import sys
print(open(sys.argv[1], encoding="utf-8").read().count(sys.argv[2]))
PY
}

yaml_ok() { python3 -I - "$CFG" <<'PY'
import sys
try:
    import yaml; load = yaml.safe_load
except ImportError:
    sys.path.insert(0, __import__("os").path.expanduser("~/.hermes/hermes-agent")); import hermes_yaml as y; load = y.safe_load
c = load(open(sys.argv[1], encoding="utf-8"))
print((c.get("mcp_servers") or {}).get("canva", {}).get("enabled"))
PY
}

analizar() {
  echo "== B8 · Análisis — $(date '+%Y-%m-%d %H:%M') =="
  echo "Config: $CFG"
  echo "Bloque canva activo tal cual: $(cuenta "$VIEJO")  ·  ya desactivado por B8: $(cuenta "$NUEVO")"
  echo "mcp_servers.canva.enabled (YAML): $(yaml_ok)"
  echo "Fallos OAuth de canva en la última hora: $(journalctl --user -u hermes-gateway --since '-1h' --no-pager 2>/dev/null | grep -c "MCP OAuth setup failed for 'canva'")"
}

verificar() {
  echo "--- Verificación B8 ---"
  [ "$(yaml_ok)" = "False" ] && { echo "OK canva.enabled = false"; return 0; } || { echo "MAL canva.enabled = $(yaml_ok)"; return 1; }
}

aplicar() {
  [ "${FABLE_B8_OK:-}" = 1 ] || { echo "NIVEL 3: aplicar B8 requiere FABLE_B8_OK=1 (autorización de Walter)." >&2; exit 2; }
  [ "$(cuenta "$VIEJO")" = 1 ] || { echo "PROBLEMA: el bloque canva no está exactamente una vez; revisar a mano." >&2; exit 3; }
  mkdir -p "$(dirname "$BAK1")" "$BAK2_DIR"
  cp -p "$CFG" "$BAK1" && cp -p "$CFG" "$BAK2" && echo "Respaldo: $BAK1  y  $BAK2"
  python3 -I - "$CFG" "$VIEJO" "$NUEVO" <<'PY' || { echo "PROBLEMA al editar; revierte con --revertir $BAK1" >&2; exit 4; }
import os, sys
p, v, n = sys.argv[1:4]
t = open(p, encoding="utf-8").read()
tmp = p + ".b8tmp"; open(tmp, "w", encoding="utf-8").write(t.replace(v, n, 1))
os.chmod(tmp, os.stat(p).st_mode & 0o7777); os.replace(tmp, p)
PY
  verificar || { echo "PROBLEMA: verificación; revierte con --revertir $BAK1" >&2; exit 4; }
  echo "Siguiente (con Hermes ocioso):"
  echo "  systemctl --user restart hermes-gateway"
  echo "  python3 $ACEPTAR      # acepta solo config.yaml en el auditor, conserva 'congelado'"
}

revertir() {
  local bak="${1:-}"; [ -f "$bak" ] || { echo "Uso: $0 --revertir <respaldo>" >&2; exit 2; }
  cp -p "$bak" "$CFG" && echo "Restaurado $CFG desde $bak (reinicia el gateway y vuelve a aceptar con $ACEPTAR)"
}

case "${1:---analizar}" in
  --analizar|"") analizar ;;
  --aplicar)     aplicar ;;
  --verificar)   verificar ;;
  --revertir)    shift; revertir "${1:-}" ;;
  *) sed -n '2,12p' "$0"; exit 1 ;;
esac
