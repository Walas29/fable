#!/usr/bin/env bash
# a-disco-d.sh — respaldo fechado de FABLE al disco D (Constitución §4: sincronización eventual).
#
# Copia a /mnt/Datos/SuperHermes/respaldos/fable/<fecha>/ SOLO lo versionado en git
# (memoria, docs, código propio, scripts) más un manifiesto sha256. Nunca copia .env,
# bases de datos ni nada ignorado por git. No toca ninguna otra carpeta de SuperHermes.
#
# Uso:  bash respaldos/a-disco-d.sh            -> hace el respaldo
#       bash respaldos/a-disco-d.sh --verificar <fecha>  -> compara sha256 de un respaldo
# Nivel 0 (crear respaldos). Escribe únicamente dentro de .../respaldos/fable/.

set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DESTINO_BASE="/mnt/Datos/SuperHermes/respaldos/fable"
FECHA="$(date +%Y-%m-%d_%H%M)"

if ! mountpoint -q /mnt/Datos; then
  echo "PROBLEMA: /mnt/Datos no está montado. Abre el disco D en el explorador y vuelve a intentar." >&2; exit 2
fi
[ -d /mnt/Datos/SuperHermes ] || { echo "PROBLEMA: no existe /mnt/Datos/SuperHermes" >&2; exit 2; }

if [ "${1:-}" = "--verificar" ]; then
  DIR="$DESTINO_BASE/${2:?fecha requerida, p. ej. 2026-11-12_1230}"
  [ -f "$DIR/MANIFIESTO.sha256" ] || { echo "PROBLEMA: no hay manifiesto en $DIR" >&2; exit 2; }
  (cd "$DIR" && sha256sum --quiet -c MANIFIESTO.sha256) && echo "TERMINADO: respaldo $2 íntegro"
  exit 0
fi

DESTINO="$DESTINO_BASE/$FECHA"
mkdir -p "$DESTINO"
cd "$REPO"
# Solo archivos versionados (git ls-files): excluye secretos y estado por construcción.
git ls-files -z | tar --null -T - -cf - | tar -xf - -C "$DESTINO"
git log -1 --format='commit %H%n%ci%n%s' > "$DESTINO/COMMIT.txt"
(cd "$DESTINO" && find . -type f ! -name MANIFIESTO.sha256 -print0 | sort -z | xargs -0 sha256sum > MANIFIESTO.sha256)

# Comprobación: ningún secreto en el respaldo
if grep -rlE '(sk-or-|sk-ant-|gsk_|AIza|API_KEY=[^ ]{8,}|TOKEN=[^ ]{8,})' "$DESTINO" --exclude=MANIFIESTO.sha256 \
   | grep -vE 'plan-fase-0.md|superhermes.py|a-disco-d.sh|test_router.py|test_sandbox.sh|hermes-sandbox.sh|validate.py|test_validate.py|arbitro/arbitro.py|test_b13.py|salud/auditor_posteriori.py|test_auditor_posteriori.py|evasiones_despacho_real.py|sincronizar-copias.sh' ; then  # falsos positivos conocidos: contienen el patrón de búsqueda
  echo "PROBLEMA: patrón de clave detectado en el respaldo; revisa antes de confiar en él." >&2; exit 3
fi
N=$(find "$DESTINO" -type f | wc -l)
echo "TERMINADO: $N archivos en $DESTINO (manifiesto sha256 incluido)"
# Conservar los 10 respaldos más recientes; informar, no borrar (borrar es decisión de Walter).
TOTAL=$(find "$DESTINO_BASE" -mindepth 1 -maxdepth 1 -type d | wc -l)
[ "$TOTAL" -gt 10 ] && echo "Aviso: hay $TOTAL respaldos; los más viejos se pueden borrar a mano (no lo hago solo)."
exit 0
