#!/usr/bin/env bash
# voz-hermes.sh — B24: la voz propia de Hermes (text_to_speech, provider edge) vuelve a funcionar.  (FABLE, 16 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/voz-hermes.sh actualizar   edge-tts 7.2.7 → 7.3.1 en el entorno de Hermes (pide SI)
#   bash ~/fable/voz-hermes.sh revertir     vuelve a la 7.2.7 desde el respaldo (pide SI)
# Causa (16 nov): Microsoft cambió la versión del token Sec-MS-GEC («1-» → «2-»); edge-tts 7.2.7 recibe 403 y la 7.3.1 (la de Jarvis)
# funciona. Mismas dependencias. Se instala SIN internet desde la caché local de uv. Solo toca el paquete edge-tts del entorno de Hermes.
# Ojo: `hermes update` puede volver a poner la 7.2.7 (Hermes la fija); el chequeo lo detecta por el 403 y basta repetir este script.
set -uo pipefail
ACC="${1:-}"; case "$ACC" in actualizar|revertir) ;; *) echo "Uso: bash ~/fable/voz-hermes.sh actualizar|revertir"; exit 2;; esac
ENV="${VH_ENV:-}"
if [ -z "$ENV" ]; then
  p="$(systemctl --user show hermes-gateway -p MainPID --value)"
  ENV="$(grep -o '/[^ ]*/environments/[^/]*/venv' "/proc/$p/maps" 2>/dev/null | head -1)"
fi
PY="$ENV/bin/python"; BAKDIR="${VH_BAK_DIR:-$HOME/.claude/backups}"; PRUEBA="${VH_PRUEBA:-}"; NUEVA=7.3.1; VIEJA=7.2.7
problema() { echo "PROBLEMA: $*"; exit "${CODIGO:-5}"; }
[ -x "$PY" ] || { CODIGO=3 problema "no encuentro el entorno de Hermes ($ENV). Nada cambió."; }
SP="$("$PY" -I -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
ver() { "$PY" -I -c "import importlib.metadata as m; print(m.version('edge-tts'))" 2>/dev/null; }
probar() { "$PY" -I -c "
import asyncio, edge_tts
async def m():
    n = 0
    async for c in edge_tts.Communicate('Prueba de voz de Hermes', 'es-CO-SalomeNeural').stream():
        n += len(c.get('data', b'')) if c['type'] == 'audio' else 0
    return n
print('VOZ_OK' if asyncio.run(m()) > 1000 else 'VOZ_VACIA')" 2>&1 | tail -1; }
v="$(ver)"; echo "Entorno de Hermes: $ENV · edge-tts $v · acción: $ACC"
if [ "$ACC" = actualizar ] && [ "$v" = "$NUEVA" ]; then echo "Ya estaba en $NUEVA. Nada cambió."; exit 0; fi
if [ "$ACC" = revertir ] && [ "$v" = "$VIEJA" ]; then echo "Ya estaba en $VIEJA. Nada cambió."; exit 0; fi
if [ -z "$PRUEBA" ]; then
  a="$(grep -o '"active_agents":[0-9]*' "$HOME/.hermes/gateway_state.json" 2>/dev/null | cut -d: -f2)"
  [ "${a:-1}" = 0 ] || { CODIGO=3 problema "Hermes está trabajando (${a:-?} agente/s). Intente luego. Nada cambió."; }
  read -r -p "Escriba SI para continuar (reinicia el gateway unos segundos): " r; [ "$r" = "SI" ] || { echo "Cancelado. Nada cambió."; exit 0; }
fi

if [ "$ACC" = actualizar ]; then
  [ "$v" = "$VIEJA" ] || { CODIGO=3 problema "esperaba edge-tts $VIEJA y hay ${v:-ninguna}. Nada cambió."; }
  bak="$BAKDIR/hermes-edge-tts-$VIEJA.$(date +%Y%m%d-%H%M%S).tar.gz"
  mkdir -p "$BAKDIR" && tar -C "$SP" -czf "$bak" edge_tts "edge_tts-$VIEJA.dist-info" && tar -tzf "$bak" >/dev/null \
    || { CODIGO=3 problema "no pude respaldar la versión actual. Nada cambió."; }
  echo "Respaldo: $bak"
  uv pip install --quiet --python "$PY" --offline --no-deps "edge-tts==$NUEVA" \
    || { CODIGO=4 problema "no pude instalar $NUEVA sin internet (¿falta en la caché de uv?). Nada cambió."; }
  [ "$(ver)" = "$NUEVA" ] || { CODIGO=4 problema "tras instalar, la versión no es $NUEVA."; }
else
  bak="${VH_RESPALDO:-$(ls -t "$BAKDIR"/hermes-edge-tts-$VIEJA.*.tar.gz 2>/dev/null | head -1)}"
  [ -f "$bak" ] || { CODIGO=3 problema "no encuentro el respaldo de $VIEJA en $BAKDIR. Nada cambió."; }
  uv pip uninstall --quiet --python "$PY" edge-tts && tar -C "$SP" -xzf "$bak" && [ "$(ver)" = "$VIEJA" ] \
    || { CODIGO=4 problema "no pude volver a $VIEJA; restaure a mano: tar -C $SP -xzf $bak"; }
fi

r="$(probar)"; echo "Prueba de voz con el Python de Hermes: $r"
if [ "$ACC" = actualizar ] && [ "$r" != VOZ_OK ]; then
  uv pip uninstall --quiet --python "$PY" edge-tts; tar -C "$SP" -xzf "$bak"
  CODIGO=5 problema "la voz no funcionó con $NUEVA; volví a $VIEJA ($(ver))."
fi
if [ -z "$PRUEBA" ]; then
  systemctl --user restart hermes-gateway
  for _ in $(seq 1 30); do sleep 2; [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:8642/health)" = 200 ] && ok=1 && break; done
  [ "${ok:-0}" = 1 ] || { CODIGO=6 problema "el gateway no volvió. Revise: systemctl --user status hermes-gateway"; }
  echo "Gateway arriba (/health 200)"
fi
echo "TERMINADO: edge-tts de Hermes en $(ver). Vuelta atrás: bash ~/fable/voz-hermes.sh $([ "$ACC" = actualizar ] && echo revertir || echo actualizar)"
