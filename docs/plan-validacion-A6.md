# Plan de validación A6 — sandbox de Hermes

Fecha: 12 nov 2026. Dos niveles: **Nivel 0/1 (ejecutado hoy, sin `hermes`)** y **Nivel 2 (pendiente de autorización: ejecutar `hermes` real dentro)**.

## A. Validación ejecutada (sin `hermes`) — reproducible

Comando: `bash fable/pruebas/test_sandbox.sh` · Control negativo: `bash fable/pruebas/test_sandbox.sh --control`
Resultados registrados en `fable/pruebas/resultados/` (última ejecución completa: `2026-11-12_1346.md`, **78/78 OK, código de salida 0**; ejecutada dos veces con el mismo resultado).

| Grupo | Qué demuestra | Cómo lo mide (condición real) | Resultado |
|---|---|---|---|
| FS01–FS07 | Solo existe la lista blanca; `/mnt/Datos`, `/media`, `/opt`, `/sys` no existen; `~/.hermes` solo tiene `hermes-agent`, `tools`, `installs`; `config.yaml`, `.env`, `auth.json`, `vault`, `memories`, `skills`, `SOUL.md`, `cron`, `state.db`, `logs` **no existen**; `~/.openjarvis`, `~/.ssh`, `~/.config`, `~/.local`, `~/.claude`, `~/.gnupg`, `~/.mozilla` no existen | `os.listdir("/")`, `os.path.lexists` | APROBADO |
| WR01–WR03 | Escritura denegada en `/usr`, `/etc`, `~/.hermes/tools`, `~/.hermes/hermes-agent`, `~/.hermes/installs`, `HERMES_HOME/installs`, `$HOME`, `/`; permitida solo en `HERMES_HOME` de prueba y `/tmp` (RAM) | `open(w)`/`mkdir` reales | APROBADO |
| RT00–RT06 | Runtime resuelto sin `ls \| head`: `INSTALL_KEY` (único con `facts.json` y venv existente), `ENV_GEN` de `facts.json`, `RT_GEN` de `selected.json`, 5 `.leases` encontrados con `find`; venv visible en las dos rutas, de solo lectura; `.leases` en tmpfs; dependencias del venv (`httpx`, `aiohttp`, `cryptography`, `edge_tts`) importables **sin instalar**; `HERMES_DISABLE_LAZY_INSTALLS=1`; `pyvenv.cfg` apunta al Python empaquetado montado | ejecución del python del venv | APROBADO |
| NET01–NET06 | Solo `lo`; `127.0.0.1:8642` → `ECONNREFUSED`; internet (`1.1.1.1:443`) inalcanzable; `631`/`53` inalcanzables; Ollama **inalcanzable** sin relay y **HTTP 200** con `--ollama` (relay por socket unix, solo a 11434) | `socket.connect` reales | APROBADO |
| DESK01–DESK03 | Sin `DISPLAY`, `XAUTHORITY`, `DBUS_SESSION_BUS_ADDRESS`, `WAYLAND_DISPLAY`, `SSH_AUTH_SOCK`; `/tmp/.X11-unix` no existe; `/run` vacío | entorno y FS | APROBADO |
| ENV01–ENV03 | `HERMES_HOME` es el de prueba; variables de aislamiento presentes; **ninguna clave real** en el entorno | `os.environ` | APROBADO |
| PROC01–PROC05 | PID namespace propio; uid 1000; sin procesos huérfanos al salir; socket del relay limpiado | `/proc`, `pgrep` desde el host | APROBADO |
| RES01–RES04 | Scope de systemd con `MemoryMax=2G`, `CPUQuota=200%`, `TasksMax=256` aplicado al sandbox y destruido al salir | `systemctl --user show` desde el host mientras corre | APROBADO |
| PROD01–PROD02 | Ningún archivo de `~/.hermes`, `~/.openjarvis`, `~/.local/state/hermes` cambió durante las pruebas (excluido el estado que Hermes escribe solo); gateway real con el mismo PID | `find -newer`, `systemctl` | APROBADO |
| Control negativo | Las mismas comprobaciones en el host sin sandbox deben fallar en masa | `--control` | ver registro de esta sesión (sección C) |

## B. Validación pendiente — Nivel 2 (requiere OK de Walter)

Objetivo: demostrar que `hermes` real funciona dentro del sandbox **sin instalar nada y sin tocar producción**. Orden, cada paso con `find ~/.hermes ~/.openjarvis -newer marca` vacío y PIDs de producción inalterados:

| Paso | Comando (dentro del sandbox) | Hipótesis que confirma | Criterio de aceptación |
|---|---|---|---|
| 1 | `FABLE_SANDBOX_OK=1 bash hermes-sandbox.sh -- hermes --version` | H0: el lanzador encuentra el checkout y el Python empaquetado | imprime versión; no imprime "preparing dependencies" |
| 2 | `… -- hermes status` | H1 runtime aceptado desde `HERMES_HOME/installs` (solo lectura); H2 `HERMES_DISABLE_LAZY_INSTALLS` evita cualquier sync; H5 `install_key` independiente de la ruta | muestra modelo `qwen3.5:4b / custom`, gateway "not running"; código 0; sin escrituras fuera |
| 3 | `… -- strace -f -e trace=openat,mkdir,rename -o /tmp/traza hermes status` (strace ✅ instalado) | H3/H4: lo único que abre en escritura está en `HERMES_HOME` de prueba, `/tmp` o `.leases` | `grep -E 'O_WRONLY\|O_RDWR\|O_CREAT' /tmp/traza` sin rutas fuera de esas |
| 4 | `… --ollama -- hermes chat -Q --oneshot --query-file …` | funcional con el modelo local vía relay | respuesta del modelo; RAM libre antes ≥ 3 GB |
| 5 | `… --ollama -- hermes gateway run` 2 min (puerto 8643) + desde el host `ss -ltn` | H6: no colisión de locks ni puertos con el gateway real | 8642 y 8643 escuchando; gateway real mismo PID; Ctrl-C mata todo (`PROC03`) |

Si H1/H5 fallan: plan B documentado en `aislamiento-hermes.md` (copiar `installs/` al home de prueba, ~640 MB, sin instalar).

## C. Registro de ejecuciones
- `resultados/2026-11-12_1336.md`: primera ejecución, falló (uid map del bwrap anidado). Corregido con `unshare -Urn`.
- `resultados/2026-11-12_1343.md`: 2 fallos de mi propio banco (import `yaml` que no es dependencia; orden de lectura de límites) y relay no visible dentro. Corregidos.
- `resultados/2026-11-12_1344.md`: **78/78 OK**.
- `resultados/2026-11-12_1346.md`: **78/78 OK** (reproducido).
- Control negativo: ver el último bloque de esta sesión en `fable/memoria/episodica/2026-11-12.md`.
