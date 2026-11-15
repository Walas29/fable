#!/usr/bin/env bash
# reanudar-reposo.sh — reanuda la sesión de reposo de Hermes tras una congelación del auditor.  (FABLE, 15 nov 2026)
# LO EJECUTA WALTER. No usa `hermes-reanudar` (ese acepta TODO el estado del sistema); aquí solo se quita la marca
# `congelado` y se conservan los avisos ya dados, de modo que el auditor sigue vigilando lo demás.
set -uo pipefail
ST="${REPOSO_STATE:-$HOME/.hermes/cron/auditor_state.json}"
BAK="${REPOSO_BAK_DIR:-$HOME/.claude/backups}/auditor_state.json.$(date +%Y%m%d-%H%M%S).pre-reanudar"
echo "Avisos que causaron la congelación:"; /usr/bin/python3 -c "
import json,sys; s=json.load(open(sys.argv[1])); print('  congelado =', s.get('congelado')); [print('  -', a) for a in s.get('avisados', [])]" "$ST" || exit 3
echo "Escucha abierta a la red AHORA (debe salir vacío):"; ss -ltnH 2>/dev/null | awk '{print $4}' | grep -vE '^(127\.|\[::1\]|\[::ffff:127\.)' || true
[ -n "${REPOSO_PRUEBA:-}" ] || { read -r -p "Escriba SI para reanudar la sesión de reposo: " r; [ "$r" = "SI" ] || { echo "Cancelado."; exit 0; }; }
mkdir -p "$(dirname "$BAK")" && cp -p "$ST" "$BAK" || exit 3
/usr/bin/python3 - "$ST" <<'PY' || exit 4
import json, os, sys
p = sys.argv[1]; s = json.load(open(p)); s["congelado"] = False
t = p + ".tmp"; open(t, "w").write(json.dumps(s, indent=1)); os.chmod(t, os.stat(p).st_mode & 0o777); os.replace(t, p)
PY
echo "Respaldo: $BAK"
[ -n "${REPOSO_PRUEBA:-}" ] || "$HOME/.hermes/hermes-agent/hermes" cron resume a1f90b93afa0
echo "TERMINADO. La sesión de reposo corre cuando el equipo lleve 1 minuto sin uso (máximo 5 al día)."
