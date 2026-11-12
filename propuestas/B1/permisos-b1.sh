#!/usr/bin/env bash
# permisos-b1.sh — propuesta B1 de FABLE: normalizar permisos de las skills y memorias de Hermes.
#
# Qué hace:  deja todo bajo ~/.hermes/skills y ~/.hermes/memories en  u=rwX, go=  (dueño walas):
#              directorios -> 700      archivos sin bit x -> 600      archivos con bit x -> 700
#            Conserva el bit de ejecución donde ya existe (los scripts de skills siguen ejecutables).
#            NUNCA toca enlaces simbólicos (en Linux su modo es siempre 777 y chmod afectaría al destino;
#            ~/.hermes/roadmap.md y test-10dias.md apuntan a /mnt/Datos, NTFS, sin permisos POSIX).
#
# Subcomandos:
#   --analizar                  informe de estado actual (solo lectura). Por defecto.
#   --aplicar                   aplica los cambios. Exige FABLE_B1_OK=1 (autorización de Walter, Nivel 3).
#                               Guarda SIEMPRE un snapshot de permisos antes de tocar nada.
#   --revertir <snapshot.txt>   restaura exactamente los modos del snapshot.
#   --verificar                 comprueba el estado final y el funcionamiento (código de salida = fallos).
#
# Snapshots: ~/.claude/backups/permisos-hermes-<fecha>.txt  (+ copia en ~/fable/respaldos/B1/)
set -uo pipefail

H="${HERMES_HOME:-$HOME/.hermes}"
OBJETIVOS=("$H/skills" "$H/memories")
FECHA="$(date +%Y%m%d-%H%M%S)"
RESP_DIR="$HOME/.claude/backups"
RESP_FABLE="$HOME/fable/respaldos/B1"
SNAP="$RESP_DIR/permisos-hermes-$FECHA.txt"

# find seguro: nunca enlaces simbólicos, nunca fuera de los objetivos
buscar() { find "${OBJETIVOS[@]}" ! -type l "$@" 2>/dev/null; }

analizar() {
  echo "== B1 · Estado de permisos — $(date '+%Y-%m-%d %H:%M') =="
  echo
  echo "Cadena de directorios padre (determina si el 777 es alcanzable por otros usuarios):"
  stat -c '  %a %U:%G  %n' "$HOME" "$H" "${OBJETIVOS[@]}" 2>/dev/null
  echo
  local ow_d ow_f ow_fx tot_d tot_f enlaces
  ow_d=$(buscar -perm -o+w -type d | wc -l); ow_f=$(buscar -perm -o+w -type f | wc -l)
  ow_fx=$(buscar -perm -o+w -type f -perm -u+x | wc -l)
  tot_d=$(buscar -type d | wc -l); tot_f=$(buscar -type f | wc -l)
  enlaces=$(find "${OBJETIVOS[@]}" -type l 2>/dev/null | wc -l)
  echo "Elementos con escritura para TODOS (o+w):"
  echo "  directorios: $ow_d de $tot_d"
  echo "  archivos:    $ow_f de $tot_f  (de ellos con bit de ejecución: $ow_fx)"
  echo "  TOTAL o+w:   $((ow_d + ow_f))"
  echo "  enlaces simbólicos (se omiten siempre): $enlaces"
  echo
  echo "Reparto de modos actuales (archivos):"; buscar -type f -printf '%m\n' | sort | uniq -c | sort -rn | head -6
  echo "Reparto de modos actuales (directorios):"; buscar -type d -printf '%m\n' | sort | uniq -c | sort -rn | head -6
  echo
  echo "Elementos o+w de primer nivel (muestra):"; buscar -maxdepth 1 -perm -o+w -printf '  %m %p\n' | head -12
  echo
  echo "Tras aplicar B1: directorios 700, archivos 600 (700 si ya eran ejecutables), 0 elementos o+w."
}

aplicar() {
  [ "${FABLE_B1_OK:-}" = "1" ] || { echo "NIVEL 3: aplicar B1 requiere la autorización de Walter (FABLE_B1_OK=1)." >&2; exit 2; }
  mkdir -p "$RESP_DIR" "$RESP_FABLE" || exit 3
  echo "1/4 Snapshot de permisos actuales -> $SNAP"
  buscar -printf '%m %p\n' > "$SNAP" || { echo "PROBLEMA: no se pudo escribir el snapshot" >&2; exit 3; }
  cp -p "$SNAP" "$RESP_FABLE/" && echo "    copia en $RESP_FABLE/$(basename "$SNAP")"
  local n; n=$(wc -l < "$SNAP"); echo "    $n elementos registrados"
  [ "$n" -gt 0 ] || { echo "PROBLEMA: snapshot vacío, no se aplica nada" >&2; exit 3; }

  echo "2/4 Aplicando u=rwX,go= (conserva el bit de ejecución, omite enlaces)"
  # -print0 + xargs: tolera espacios; chmod sin -R para no seguir enlaces por accidente
  buscar -print0 | xargs -0 -r chmod u=rwX,go= || { echo "PROBLEMA: chmod falló; revierte con --revertir $SNAP" >&2; exit 4; }

  echo "3/4 Los propios directorios raíz:"
  chmod u=rwX,go= "${OBJETIVOS[@]}" && stat -c '    %a %n' "${OBJETIVOS[@]}"

  echo "4/4 Verificación"
  verificar
}

revertir() {
  local snap="${1:-}"
  [ -f "$snap" ] || { echo "Uso: $0 --revertir <snapshot.txt>   (hay snapshots en $RESP_DIR)" >&2; exit 2; }
  local n=0
  while read -r modo ruta; do
    [ -n "$modo" ] && [ -e "$ruta" ] && ! [ -L "$ruta" ] && chmod "$modo" "$ruta" && n=$((n+1))
  done < "$snap"
  echo "Restaurados $n elementos desde $snap"
  analizar | sed -n '/TOTAL o+w/p'
}

verificar() {
  local fallos=0
  echo "--- Verificación B1 ---"
  local ow; ow=$(buscar -perm -o+w | wc -l)
  if [ "$ow" -eq 0 ]; then echo "OK   PERM01 ningún elemento con escritura para otros"; else echo "FALLO PERM01 quedan $ow elementos o+w"; fallos=$((fallos+1)); fi
  local og; og=$(buscar -perm -o+r | wc -l)
  if [ "$og" -eq 0 ]; then echo "OK   PERM02 ningún elemento legible por otros"; else echo "FALLO PERM02 quedan $og elementos o+r"; fallos=$((fallos+1)); fi
  # El dueño conserva acceso
  if [ -r "$H/memories/USER.md" ] && [ -r "$H/skills" ]; then echo "OK   PERM03 el dueño conserva lectura"; else echo "FALLO PERM03 el dueño perdió acceso"; fallos=$((fallos+1)); fi
  # Los scripts que ya eran ejecutables lo siguen siendo
  local sinx; sinx=$(buscar -type f -name '*.sh' ! -perm -u+x | wc -l)
  if [ "$sinx" -eq 0 ]; then echo "OK   PERM04 los .sh conservan bit de ejecución"; else echo "AVISO PERM04 $sinx .sh sin bit x (puede ser su estado original)"; fi
  # Funcional: la skill que Hermes invoca por ruta directa sigue ejecutable
  local v="$H/skills/config-validator/validate.py"
  if [ ! -e "$v" ] || [ -x "$v" ]; then echo "OK   PERM05 el hook config-validator sigue ejecutable"; else echo "FALLO PERM05 config-validator perdió el bit x"; fallos=$((fallos+1)); fi
  # Funcional: una skill se puede leer y parsear
  if head -3 "$H/skills/superhermes/SKILL.md" >/dev/null 2>&1; then echo "OK   PERM06 una skill se lee correctamente"; else echo "FALLO PERM06 no se pudo leer una skill"; fallos=$((fallos+1)); fi
  # Los enlaces no se tocaron
  if [ -L "$H/roadmap.md" ] && [ -e "$H/roadmap.md" ]; then echo "OK   PERM07 los enlaces a SuperHermes intactos"; else echo "AVISO PERM07 roadmap.md no es un enlace válido (¿disco D desmontado?)"; fi
  echo "--- $fallos fallo(s) ---"
  return "$fallos"
}

case "${1:---analizar}" in
  --analizar|"") analizar ;;
  --aplicar)     aplicar ;;
  --revertir)    shift; revertir "${1:-}" ;;
  --verificar)   verificar ;;
  *) sed -n '2,20p' "$0"; exit 1 ;;
esac
