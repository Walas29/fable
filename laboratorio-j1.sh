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

STAMP="$(date +%Y%m%d-%H%M)"; LAB="$HOME/hermes-trabajo/.lab-j1-$STAMP"; RES="$F/pruebas/resultados/lab-j1-$STAMP.jsonl"
inst0="$(du -sm "$HOME/.hermes/installs" | cut -f1)"
limpiar() { rm -f "$LAB"/*/.hermes/.env; for f in "$LAB"/*/.hermes/logs/*; do [ -f "$f" ] && sed -i -E 's/(sk-[A-Za-z0-9_-]{6})[A-Za-z0-9_-]+/\1…/g' "$f"; done; }
trap limpiar EXIT
for MODO in $MODOS; do
  H="$LAB/$MODO/.hermes"; W="$LAB/$MODO/trabajo"; mkdir -p "$H" "$W"; chmod 700 "$LAB"
  ( umask 077; grep -E '^(DEEPSEEK_API_KEY|OPENROUTER_API_KEY)=' "$HOME/.hermes/.env" > "$H/.env" )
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
        HERMES_NATIVE_FILE_READ=0 B20_HOME_REAL="$HOME" TERMINAL_CWD="$W" timeout 900 "$V" -B -c \
        "import sys; sys.path.insert(0, '$HA'); sys.argv=['hermes','chat','--query-file','$q','--oneshot','-Q']; from hermes_cli.main import main; sys.exit(main())" \
        > "$LAB/$MODO/salida-$T.txt" 2>&1 )
    seg=$(( $(date +%s) - t0 )); v="$(/usr/bin/python3 -B "$J/tareas.py" verificar "$W" "$T")"
    echo "  [$MODO] $T: $v · ${seg}s"
    echo "{\"modo\":\"$MODO\",\"tarea\":\"$T\",\"seg\":$seg,\"verificacion\":$v}" >> "$RES"
    inst="$(du -sm "$HOME/.hermes/installs" | cut -f1)"; [ $((inst - inst0)) -gt 30 ] && { echo "PROBLEMA: Hermes empezó a descargar componentes (+$((inst - inst0)) MB). Me detengo."; break 2; }
  done
  m="$(/usr/bin/python3 -B "$J/tareas.py" metricas "$H/logs/agent.log")"; echo "{\"modo\":\"$MODO\",\"metricas\":$m}" >> "$RES"
done
s1="$(saldo)"; echo "{\"saldo_antes\":$s0,\"saldo_despues\":\"$s1\"}" >> "$RES"
echo "Gasto real DeepSeek: $(/usr/bin/python3 -c "print(round($s0 - ${s1/x/$s0}, 4))") USD · resultados: $RES"
echo "TERMINADO. Dile a Claude/FABLE «ya corrí el laboratorio» para analizar los resultados."
