#!/usr/bin/env bash
# Arranca el Chromium de Hermes sin pantalla, abre una página y lee su título por DevTools. Imprime CHROMIUM_OK o el motivo.
C="${1:-$HOME/.hermes/tools/chromium-1208/chrome-linux64/chrome}"; d=$(mktemp -d)
"$C" --headless=new --disable-gpu --no-first-run --disable-background-networking --user-data-dir="$d" --remote-debugging-port=0 about:blank 2>"$d/err" & pid=$!
for _ in $(seq 1 40); do sleep 0.5; port=$(grep -oE 'ws://127.0.0.1:[0-9]+' "$d/err" | head -1 | cut -d: -f3); [ -n "$port" ] && break; done
r=SIN_DEVTOOLS
if [ -n "$port" ]; then
  curl -s -m 5 -X PUT "http://127.0.0.1:$port/json/new?data:text/html,<title>b21ok</title>" >/dev/null
  for _ in $(seq 1 20); do sleep 0.5; curl -s -m 3 "http://127.0.0.1:$port/json/list" | grep -q '"title": *"b21ok"' && { r=CHROMIUM_OK; break; }; r=SIN_PAGINA; done
fi
kill $pid 2>/dev/null; wait $pid 2>/dev/null; rm -rf "$d"; echo "$r"
