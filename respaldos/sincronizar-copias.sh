#!/usr/bin/env bash
# sincronizar-copias.sh — pone al día en ~/fable la copia del código y la configuración de Jarvis y Hermes que están en producción.
# (FABLE, 16 nov 2026; auditoría P1.) SOLO LEE producción y SOLO ESCRIBE dentro de ~/fable (jarvis/, hermes/, sistema/).
# Nunca copia .env, hermes.env, telegram.env, auth.json, vault ni bases de datos. Antes de dejar un archivo, busca claves con forma
# real; si encuentra una, no copia nada y sale con PROBLEMA.
#   bash respaldos/sincronizar-copias.sh          copia y dice qué cambió (no hace commit)
# Variables para pruebas: SC_REPO, SC_JARVIS, SC_HERMES, SC_SYSTEMD.
set -uo pipefail
REPO="${SC_REPO:-$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)}"
J="${SC_JARVIS:-$HOME/.openjarvis}"; H="${SC_HERMES:-$HOME/.hermes}"; SD="${SC_SYSTEMD:-$HOME/.config/systemd/user}"
problema() { echo "PROBLEMA: $*"; exit 3; }
CLAVE='(sk-or-v1-[A-Za-z0-9]{20}|sk-ant-[A-Za-z0-9_-]{20}|sk-[a-f0-9]{32}|gsk_[A-Za-z0-9]{20}|AIza[0-9A-Za-z_-]{30}|[0-9]{9,10}:AA[0-9A-Za-z_-]{30})'

# origen → destino (relativo al repo). Lista cerrada: nada de comodines sobre carpetas con secretos.
pares=()
for f in jarvis_voz.py jarvis_red.py voz_edge.py hermes_runs.py hermes_cliente.py jarvis_tareas.py puente_cron.py jarvis.sh \
         config.toml SOUL.md USER.md MEMORY.md procedimientos.json; do pares+=("$J/$f|jarvis/$f"); done
for f in "$H"/scripts/*.py "$H"/scripts/*.sh; do [ -f "$f" ] && pares+=("$f|hermes/scripts/$(basename "$f")"); done
pares+=("$H/SOUL.md|hermes/SOUL.md" "$H/cron/jobs.json|hermes/cron-jobs.json" "$H/config.yaml|hermes/config.yaml")
for f in "$SD"/hermes-*.service "$SD"/hermes-gateway.service.d/*.conf; do
  [ -f "$f" ] && pares+=("$f|sistema/${f#"$SD"/}")
done

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
for p in "${pares[@]}"; do
  src="${p%%|*}"; dst="${p#*|}"; [ -f "$src" ] || continue
  case "$src" in *.env|*/.env*|*auth.json|*/vault/*|*telegram.env|*hermes.env) problema "la lista incluye un archivo de secretos ($src). Nada cambió.";; esac
  mkdir -p "$tmp/$(dirname "$dst")" && cp -p "$src" "$tmp/$dst" || problema "no pude leer $src. Nada cambió."
done
hall="$(grep -rlE "$CLAVE" "$tmp" 2>/dev/null | sed "s|$tmp/||")"
[ -z "$hall" ] || problema "encontré algo con forma de clave en: $hall. Nada cambió."

n=0
while IFS= read -r -d '' f; do
  rel="${f#"$tmp"/}"
  if ! cmp -s "$f" "$REPO/$rel"; then
    mkdir -p "$REPO/$(dirname "$rel")" && cp -p "$f" "$REPO/$rel" || problema "no pude escribir $REPO/$rel"
    echo "  actualizado: $rel"; n=$((n+1))
  fi
done < <(find "$tmp" -type f -print0)
[ -f "$REPO/hermes/config.yaml" ] && chmod 600 "$REPO/hermes/config.yaml"
echo "TERMINADO: $n archivo(s) actualizados en la copia de FABLE (sin secretos)."
