#!/usr/bin/env bash
# B2 — poner el criterio de FABLE delante del SOUL.md de Hermes.  (FABLE, 14 nov 2026)
# Antepone B2/SOUL-bloque-fable.md al ~/.hermes/SOUL.md actual, sin borrar nada de lo que ya hay.
# Hermes lee SOUL.md al armar el prompt de cada sesión nueva: no hace falta reiniciar nada. El auditor
# no vigila SOUL.md. Costo: ~750 tokens más por llamada (se sirven de caché tras la primera).
# Subcomandos: --analizar (defecto) | --aplicar (FABLE_B2_OK=1) | --verificar | --revertir [respaldo]
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
BLOQUE="$AQUI/SOUL-bloque-fable.md"
SOUL="${B2_SOUL:-$HOME/.hermes/SOUL.md}"
BAKDIR="${B2_BAK_DIR:-$HOME/.claude/backups}"
MARCA_INI='<!-- ===== BLOQUE FABLE'
MARCA_FIN='<!-- ===== FIN DEL BLOQUE FABLE'
MAX=20000   # límite de Hermes para archivos de contexto (CONTEXT_FILE_MAX_CHARS)

tiene_bloque() { grep -qF "$MARCA_INI" "$SOUL" 2>/dev/null; }
analizar() {
  echo "== B2 · $(date '+%Y-%m-%d %H:%M') =="; echo "SOUL: $SOUL ($(wc -c < "$SOUL") bytes)"
  if tiene_bloque; then
    if /usr/bin/python3 -I - "$SOUL" "$BLOQUE" <<'PY'
import sys
s, b = open(sys.argv[1], encoding="utf-8").read(), open(sys.argv[2], encoding="utf-8").read()
sys.exit(0 if s.startswith(b) else 1)
PY
    then echo "Estado: bloque FABLE instalado y al día."; else echo "Estado: hay un bloque FABLE distinto (se sustituiría)."; fi
  else echo "Estado: sin bloque FABLE (se antepone)."; fi
  echo "Tamaño tras aplicar: $(( $(sin_bloque | wc -c) + $(wc -c < "$BLOQUE") )) de $MAX caracteres admitidos."
}
sin_bloque() {   # SOUL sin ningún bloque FABLE previo
  /usr/bin/python3 -I - "$SOUL" "$MARCA_INI" "$MARCA_FIN" <<'PY'
import sys
s, ini, fin = open(sys.argv[1], encoding="utf-8").read(), sys.argv[2], sys.argv[3]
while ini in s and fin in s:
    a = s.index(ini); b = s.index(fin, a); b = s.index("\n", b) + 1 if "\n" in s[b:] else len(s)
    s = s[:a] + s[b:].lstrip("\n")
sys.stdout.write(s)
PY
}
verificar() {
  local ok=0
  tiene_bloque && echo "OK  bloque presente" || { echo "MAL sin bloque"; ok=1; }
  [ "$(grep -cF "$MARCA_INI" "$SOUL")" = 1 ] && echo "OK  un solo bloque" || { echo "MAL bloque duplicado"; ok=1; }
  [ "$(wc -c < "$SOUL")" -le "$MAX" ] && echo "OK  tamaño $(wc -c < "$SOUL") <= $MAX" || { echo "MAL excede $MAX"; ok=1; }
  [ "$(stat -c %a "$SOUL")" = 600 ] && echo "OK  permisos 600" || { echo "MAL permisos"; ok=1; }
  grep -q "^# Hermes" "$SOUL" && echo "OK  el SOUL original sigue debajo" || { echo "MAL falta el SOUL original"; ok=1; }
  return $ok
}
aplicar() {
  [ "${FABLE_B2_OK:-}" = 1 ] || { echo "NIVEL 3: requiere FABLE_B2_OK=1 (autorización de Walter)." >&2; exit 2; }
  [ -f "$SOUL" ] || { echo "PROBLEMA: no existe $SOUL" >&2; exit 3; }
  local bak="$BAKDIR/SOUL.md.$(date +%Y%m%d-%H%M%S).pre-B2"
  mkdir -p "$BAKDIR" && cp -p "$SOUL" "$bak" || { echo "PROBLEMA: no se pudo respaldar" >&2; exit 3; }
  local tmp="$SOUL.b2.$$"
  { cat "$BLOQUE"; sin_bloque; } > "$tmp" && chmod 600 "$tmp" || { rm -f "$tmp"; exit 4; }
  [ "$(wc -c < "$tmp")" -le "$MAX" ] || { rm -f "$tmp"; echo "PROBLEMA: quedaría por encima de $MAX caracteres" >&2; exit 4; }
  mv -f "$tmp" "$SOUL"; echo "Respaldo: $bak"; verificar
}
revertir() {
  local bak="${1:-}"
  if [ -n "$bak" ]; then [ -f "$bak" ] || { echo "No existe $bak" >&2; exit 2; }; cp -p "$bak" "$SOUL" && echo "Restaurado desde $bak"
  else local tmp="$SOUL.b2.$$"; sin_bloque > "$tmp" && chmod 600 "$tmp" && mv -f "$tmp" "$SOUL" && echo "Bloque FABLE retirado"; fi
}
case "${1:---analizar}" in --analizar) analizar;; --aplicar) aplicar;; --verificar) verificar;; --revertir) shift; revertir "${1:-}";; *) sed -n 2,6p "$0"; exit 1;; esac
