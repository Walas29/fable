#!/usr/bin/env bash
# preparar-permisos.sh — propuesta B1: cerrar los permisos 777 de skills y memorias de Hermes.
#
# ESTE SCRIPT NO CAMBIA NADA. Solo muestra:
#   1) qué elementos de ~/.hermes tienen escritura para todos (o+w),
#   2) el comando de respaldo de permisos actuales (para poder revertir),
#   3) los comandos chmod exactos que Walter ejecutaría si autoriza B1,
#   4) el comando de rollback.
# Ejecutar los chmod es Nivel 3 (producción): requiere el sí explícito de Walter.

set -u
H="${HERMES_HOME:-$HOME/.hermes}"
FECHA="$(date +%Y%m%d-%H%M%S)"
RESPALDO="$HOME/.claude/backups/permisos-hermes-$FECHA.txt"

echo "== 1. Elementos de $H con escritura para todos (o+w) =="
mapfile -t ABIERTOS < <(find "$H/skills" -maxdepth 1 -mindepth 1 -perm -o+w 2>/dev/null; \
                        find "$H/memories" "$H/SOUL.md" -maxdepth 1 -perm -o+w 2>/dev/null)
if [ "${#ABIERTOS[@]}" -eq 0 ]; then
  echo "ninguno — B1 ya no es necesaria"; exit 0
fi
for p in "${ABIERTOS[@]}"; do stat -c '%a %n' "$p"; done
echo "total: ${#ABIERTOS[@]}"
echo
echo "== 2. Respaldo de permisos actuales (ejecutar ANTES de cambiar nada) =="
echo "find \"$H/skills\" \"$H/memories\" \"$H/SOUL.md\" -maxdepth 2 -exec stat -c '%a %n' {} + > \"$RESPALDO\""
echo
echo "== 3. Comandos propuestos (NO ejecutados por este script) =="
for p in "${ABIERTOS[@]}"; do
  if [ -d "$p" ]; then
    echo "chmod 700 \"$p\" && find \"$p\" -type f -exec chmod 600 {} + && find \"$p\" -type d -exec chmod 700 {} +"
  else
    echo "chmod 600 \"$p\""
  fi
done
echo
echo "== 4. Rollback =="
echo "while read -r modo ruta; do chmod \"\$modo\" \"\$ruta\"; done < \"$RESPALDO\""
echo
echo "== 5. Verificación después =="
echo "find \"$H/skills\" \"$H/memories\" -maxdepth 1 -perm -o+w | wc -l   # debe dar 0"
echo "hermes status                                                   # Hermes sigue cargando skills"
echo
echo "Nota: los scripts dentro de skills que deban ser ejecutables (p. ej. superhermes.py, validate.py) quedan en 600;"
echo "Hermes los invoca con 'python3 ruta', así que no necesitan bit de ejecución. Si alguno se ejecuta directo, usar 700."
