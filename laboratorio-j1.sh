#!/usr/bin/env bash
# laboratorio-j1.sh — mide de verdad «DeepSeek dirige, modelos gratis ejecutan» con 4 tareas reales.  (FABLE, 16 nov 2026)  LO EJECUTA WALTER.
#   bash ~/fable/laboratorio-j1.sh            dos modos: A) subagentes GRATIS  B) subagentes DeepSeek (para comparar)
#   bash ~/fable/laboratorio-j1.sh --solo-a   solo el modo A (más barato)
# No toca ~/.hermes: usa un Hermes de laboratorio (HERMES_HOME aparte) en ~/hermes-trabajo/.lab-j1-*, dentro de la caja B20.
# GASTO: solo DeepSeek. Tope duro 0,10 USD medido con el saldo real; se detiene al alcanzarlo. Las claves se copian al laboratorio y se borran al final.
set -uo pipefail
F="$HOME/fable"; J="$F/propuestas/J1"; HA="$HOME/.hermes/hermes-agent"; V="$HOME/.hermes/installs/5f1dacf39031e9ba/environments/e188d450172a4b7da355e26c404e1e58/venv/bin/python"
CAJA="$HOME/.local/lib/fable-b20"; TOPE="${J1_TOPE_USD:-0.10}"; MODOS="A B"; [ "${1:-}" = --solo-a ] && MODOS="A"
saldo() { /usr/bin/python3 -B "$F/propuestas/B16/saldo_deepseek.py" | /usr/bin/python3 -c "import json,sys; d=json.load(sys.stdin); print(d['usd'] if d.get('ok') else 'x')"; }
[ -x "$V" ] || { echo "PROBLEMA: no encuentro el Python de Hermes ($V)."; exit 3; }
[ -x "$CAJA/bash" ] || { echo "PROBLEMA: la caja B20 no está instalada; no corro el laboratorio sin ella."; exit 3; }
s0="$(saldo)"; [ "$s0" = x ] && { echo "PROBLEMA: no pude leer el saldo de DeepSeek."; exit 3; }
echo "Saldo DeepSeek: $s0 USD · modos: $MODOS · tope de gasto: $TOPE USD (estimado real: 0,02–0,06)."
read -r -p "Escriba SI para autorizar el gasto y correr el laboratorio: " r; [ "$r" = SI ] || { echo "Cancelado."; exit 0; }

STAMP="$(date +%Y%m%d-%H%M)"; BASE="$HOME/hermes-trabajo/.lab-j1"; H="$BASE/hermes"; LAB="$BASE/$STAMP"; RES="$F/pruebas/resultados/lab-j1-$STAMP.jsonl"
HB="$HA/.hermes/bin/hermes"
# UN solo HERMES_HOME de laboratorio para siempre (trampa 46): la primera vez Hermes prepara ahí su entorno (~400 MB); después lo reutiliza.
# No se mueve: el entorno preparado guarda rutas absolutas. Si existe el del primer intento, se usa donde está.
viejo="$(ls -d "$HOME"/hermes-trabajo/.lab-j1-2*/A/.hermes 2>/dev/null | head -1)"; [ ! -d "$H" ] && [ -n "$viejo" ] && { H="$viejo"; echo "Reutilizo el entorno ya preparado ($H)."; }
mkdir -p "$H" "$LAB"; chmod 700 "$BASE"
crece0="$(du -sm "$H" | cut -f1)"; fallos=0
limpiar() { rm -f "$H/.env"; for f in "$H"/logs/*; do [ -f "$f" ] && sed -i -E 's/(sk-[A-Za-z0-9_-]{6})[A-Za-z0-9_-]+/\1…/g' "$f"; done; }
trap limpiar EXIT
for MODO in $MODOS; do
  W="$LAB/$MODO/trabajo"; mkdir -p "$W"; [ -f "$H/logs/agent.log" ] && mv "$H/logs/agent.log" "$H/logs/agent.log.antes-$MODO-$STAMP"
  ( umask 077; grep -E '^(DEEPSEEK_API_KEY|OPENROUTER_API_KEY)=' "$HOME/.hermes/.env" > "$H/.env" )   # se borra al salir (trap)
  if [ "$MODO" = A ]; then HIJOS='  model: "nvidia/nemotron-3.5-lightning:free"
  provider: "openrouter"
  fallback_providers:
    - {provider: openrouter, model: "particle-ai/particle-1:free"}
    - {provider: openrouter, model: "nvidia/nemotron-3-ultra-550b-a55b:free"}'; else HIJOS='  model: "deepseek-flash"
  provider: "deepseek"'; fi
  cat > "$H/config.yaml" <<YAML
model:
  default: "deepseek-flash"
  provider: "deepseek"
fallback_providers:
  - {provider: openrouter, model: "nvidia/nemotron-3-ultra-550b-a55b:free"}
providers:
  deepseek: {stale_timeout_seconds: 180}
approvals:
  mode: "off"
$(sed -n '/# >>> B19 inicio/,/# <<< B19 fin/p' "$HOME/.hermes/config.yaml")
delegation:
  max_iterations: 30
  max_concurrent_children: 3
$HIJOS
terminal: {backend: "local", timeout: 120}
YAML
  /usr/bin/python3 -B "$J/tareas.py" preparar "$W" "$F"
  for T in programacion depuracion analisis documentacion; do
    gastado="$(/usr/bin/python3 -c "print(round($s0 - $(saldo), 4))")"
    if /usr/bin/python3 -c "import sys; sys.exit(0 if $gastado >= $TOPE else 1)"; then echo "Tope alcanzado ($gastado USD): me detengo."; break 2; fi
    q="$LAB/$MODO/q-$T.txt"; /usr/bin/python3 -B "$J/tareas.py" prompt "$W" "$T" > "$q"
    t0=$(date +%s)
    ( cd "$W" && env -i HOME="$HOME" USER="$USER" LANG="${LANG:-es_CO.UTF-8}" HERMES_HOME="$H" PATH="$CAJA:/usr/bin:/bin" SHELL="$CAJA/bash" \
        HERMES_NATIVE_FILE_READ=0 B20_HOME_REAL="$HOME" TERMINAL_CWD="$W" timeout 900 "$HB" chat --query-file "$q" --oneshot -Q \
        > "$LAB/$MODO/salida-$T.txt" 2>&1 )
    if grep -q "^Traceback" "$LAB/$MODO/salida-$T.txt"; then fallos=$((fallos + 1)); echo "  [$MODO] $T: Hermes no arrancó (ver $LAB/$MODO/salida-$T.txt)"; fi
    seg=$(( $(date +%s) - t0 )); v="$(/usr/bin/python3 -B "$J/tareas.py" verificar "$W" "$T")"
    echo "  [$MODO] $T: $v · ${seg}s"
    echo "{\"modo\":\"$MODO\",\"tarea\":\"$T\",\"seg\":$seg,\"verificacion\":$v}" >> "$RES"
    crece="$(du -sm "$H" | cut -f1)"; [ "$crece0" -gt 200 ] && [ $((crece - crece0)) -gt 50 ] && { echo "PROBLEMA: el laboratorio creció +$((crece - crece0)) MB (descargas). Me detengo."; break 2; }
  done
  m="$(/usr/bin/python3 -B "$J/tareas.py" metricas "$H/logs/agent.log")"; echo "{\"modo\":\"$MODO\",\"metricas\":$m}" >> "$RES"
done
s1="$(saldo)"; echo "{\"saldo_antes\":$s0,\"saldo_despues\":\"$s1\"}" >> "$RES"
echo "Gasto real DeepSeek: $(/usr/bin/python3 -c "print(round($s0 - ${s1/x/$s0}, 4))") USD · resultados: $RES"
if [ "$fallos" -gt 0 ]; then echo "PROBLEMA: Hermes no arrancó en $fallos tarea(s). Pásale la salida a Claude/FABLE."; exit 5; fi
[ -d "$HOME/hermes-trabajo/.lab-j1-20261115-2313/B" ] && echo "El entorno duplicado del primer intento (…/.lab-j1-20261115-2313/B, ~400 MB) ya no hace falta; lo puedes borrar."
echo "TERMINADO. Dile a Claude/FABLE «ya corrí el laboratorio» para analizar los resultados."
