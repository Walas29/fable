#!/usr/bin/env bash
# sincronizar-lista-blanca.sh — copia la lista blanca de modelos verificados de FABLE al validador que corre dentro de Hermes.  LO EJECUTA WALTER.
#   bash ~/fable/sincronizar-lista-blanca.sh
# Por qué: el validador de producción (~/.hermes/skills/config-validator, al iniciar cada sesión) no conoce los modelos verificados
# después de su última copia y avisa «NO está en la lista blanca» (16 nov: el modelo de visión de E6). Solo copia ese archivo, con respaldo.
set -uo pipefail
SRC="${SLB_SRC:-$HOME/fable/propuestas/config-validator/lista-blanca.json}"; DST="${SLB_DST:-$HOME/.hermes/skills/config-validator/lista-blanca.json}"
BAKDIR="${SLB_BAK_DIR:-$HOME/.claude/backups}"
problema() { echo "PROBLEMA: $*"; exit 3; }
[ -f "$SRC" ] && [ -f "$DST" ] || problema "falta $SRC o $DST. Nada cambió."
/usr/bin/python3 -I -c "import json,sys; json.load(open(sys.argv[1]))" "$SRC" || problema "la lista de FABLE no es JSON válido. Nada cambió."
cmp -s "$SRC" "$DST" && { echo "Ya estaban iguales. Nada cambió."; exit 0; }
echo "Diferencias (producción → FABLE):"; diff <(/usr/bin/python3 -m json.tool "$DST") <(/usr/bin/python3 -m json.tool "$SRC") | grep '^[<>]' | cut -c1-140
read -r -p "Escriba SI para copiarla: " r; [ "$r" = "SI" ] || { echo "Cancelado. Nada cambió."; exit 0; }
bak="$BAKDIR/lista-blanca.json.$(date +%Y%m%d-%H%M%S).pre-sincronizar"
mkdir -p "$BAKDIR" && cp -p "$DST" "$bak" && cmp -s "$DST" "$bak" || problema "no pude respaldar. Nada cambió."
cp "$SRC" "$DST.tmp.$$" && mv "$DST.tmp.$$" "$DST" && cmp -s "$SRC" "$DST" || { cp -p "$bak" "$DST"; problema "no pude copiar; restaurado el original."; }
echo "Respaldo: $bak"
echo "TERMINADO: lista blanca sincronizada. Vuelta atrás: cp -p $bak $DST"
