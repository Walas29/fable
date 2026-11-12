# Aislamiento completo de Hermes para pruebas — diseño y evidencias

Fecha: 12 nov 2026 · Autor: Claude Code (arquitecto FABLE) · Estado: **diseño verificado en modo demo; la ejecución de `hermes` dentro del sandbox es Nivel 2 y no se ha hecho.**

Leyenda: ✅ comprobado en el equipo · 📄 leído en el código/documentación · 💭 hipótesis · ⏳ pendiente (se verifica en la prueba de Nivel 2)

## 1. Qué pasó en A6 y por qué (causa raíz)

✅ Al ejecutar `hermes status` con `HERMES_HOME=…/fable/pruebas/hermes-home`, Hermes imprimió "preparing dependencies for this data root (the checkout's updates belong to /home/walas/.hermes)", empezó a instalar un runtime Python en el home de prueba y escribió `~/.hermes/tools/facts.json` y `.pyc` en producción.

📄 Causa, en el código (`hermes_cli/venv_sync.py`, `pm/paths.py`, `pm/environments.py`):
- El **runtime** (venv con las dependencias) se busca en `HERMES_HOME/installs/<install_id>/environments/<generación>`. Un `HERMES_HOME` nuevo no lo tiene → `_sync_source_dependencies(borrowed_from=…)` lo construye ("data root que toma prestado el checkout").
- El **almacén de herramientas** (`tools/`: python, node, chromium, cua-driver, ffmpeg, uv, ripgrep; 1,6 GB) y su `facts.json` están anclados al **checkout** (`~/.hermes/hermes-agent` → `~/.hermes/tools`), no a `HERMES_HOME`. Al sincronizar, el PM escribe `facts.json` ahí.
- Los **locks del gateway** van a `$XDG_STATE_HOME/hermes/gateway-locks` (por usuario, compartidos entre perfiles) salvo `HERMES_GATEWAY_LOCK_DIR`.
- Además el código usa `Path.home()` (207 refs), `TMPDIR`/`tempfile` (153+141+91), `XDG_RUNTIME_DIR` (33), `XDG_CONFIG_HOME` (23): variables de entorno **no bastan** para garantizar que nada escriba fuera.

✅ Evidencia del gateway real (`/proc/1655`): cwd `~/.hermes`; archivos abiertos en `~/.hermes` (17), `~/.hermes/logs`, `~/.local/state/hermes/gateway-locks`, `~/.hermes/kanban`, `~/.hermes/installs/…/.leases` (2); 89 bibliotecas mapeadas desde `~/.hermes/installs` y 8 desde `~/.hermes/tools`. Variables presentes: `HERMES_HOME`, `HOME`, `DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR` (sin `XDG_STATE_HOME`). Informe completo: `fable/salud/informes/mapa-rutas-hermes-2026-11-12_1314.md` (generado por `fable/salud/mapa_rutas_hermes.py`, solo lectura).

**Conclusión:** para aislar a Hermes hay que aislar el **sistema de archivos que ve el proceso**, no solo sus variables.

## 2. Alternativas comparadas

| Opción | Aísla archivos | Aísla locks/tmp/XDG | Aísla escritorio (DISPLAY) | Aísla procesos hijos | Necesita instalar / root | Veredicto |
|---|---|---|---|---|---|---|
| **A. bubblewrap (`bwrap` 0.9.0)** ✅ instalado; userns sin privilegios permitido (`unprivileged_userns_clone=1`, `apparmor_restrict_unprivileged_userns=0`) | Sí: `--ro-bind / /` + `--tmpfs $HOME` + binds explícitos | Sí: tmpfs `/tmp`, XDG dentro del home de prueba | Sí: sin `DISPLAY`/`XAUTHORITY` en el entorno limpio (`--clearenv`) | Sí: `--unshare-pid` + `--die-with-parent` (nada sobrevive al cerrar) | **No** | **Recomendada** |
| B. Solo variables de entorno (`HERMES_HOME`, `HERMES_GATEWAY_LOCK_DIR`, `XDG_*`, `TMPDIR`) | Parcial: `Path.home()` y el almacén del checkout siguen apuntando a producción | Parcial | No | No | No | Insuficiente (fue A6) |
| C. `unshare -Urm` a mano | Igual que A pero construyendo los montajes a mano | Sí | Sí | Parcial | No | Más frágil que A; sin ventaja |
| D. `systemd-run --user` con `ProtectHome=`, `PrivateTmp=` | Las propiedades fuertes (`ProtectHome`, `ProtectSystem`, `InaccessiblePaths`) requieren unidad de sistema o root en systemd 255 | Parcial | Parcial | Sí (cgroup) | Para aislamiento real, root | Útil solo como "cgroup + límite de memoria" encima de A |
| E. Usuario Linux aparte (`hermes-prueba`) | Sí (permisos POSIX) | Sí | Sí (otra sesión) | Sí | **Sí: `sudo adduser`** (Nivel 3) y duplica 2,2 GB de runtimes | Buena, pero exige cambios de sistema |
| F. Docker / Podman (el repo trae `Dockerfile` y `docker-compose.yml`) | Sí | Sí | Sí | Sí | **No instalados**; instalarlos es Nivel 3; imagen pesada para 11 GB | No ahora |
| G. Clon aparte del checkout (`git clone` en `~/fable`) + runtime propio | Separa el almacén del checkout | No por sí solo | No | No | Descarga ~1,6 GB de herramientas + venv | Complemento futuro, no sustituto |

## 3. Diseño recomendado: `fable/pruebas/hermes-sandbox.sh` (bwrap)

Lo que el sandbox monta y expone (todo verificado en `--demo`, que **no ejecuta `hermes`**):

| Dentro del sandbox | Qué es | Modo | Evidencia ✅ (`--demo`) |
|---|---|---|---|
| `/` | sistema | solo lectura | `touch` en `~/.hermes/tools` → "Sistema de archivos de solo lectura" |
| `$HOME` | tmpfs vacío | RAM, se pierde al salir | `HOME contiene: fable .hermes` (nada más); `~/.openjarvis` no existe; `~/.local/state` no existe |
| `~/.hermes/hermes-agent`, `~/.hermes/tools`, `~/.hermes/installs` | código, binarios y runtime de producción | solo lectura | `config.yaml`/`.env` de producción **no legibles** (no están montados) |
| `…/hermes-home/installs` ← `~/.hermes/installs` | el runtime ya instalado, donde Hermes lo busca para este `HERMES_HOME` | solo lectura | "runtime visible en HERMES_HOME/installs? SI"; escritura denegada |
| `…/.leases` (2 rutas) | lo único que Hermes escribe junto al runtime | tmpfs | "ok-en-RAM" |
| `…/hermes-home` (sin `installs`) | config de prueba, estado, logs, locks, XDG, runtime dir | **escribible en disco (lo único)** | "ok" |
| `/tmp` | temporales | tmpfs | "0 archivos" |
| entorno | `--clearenv` + solo `HOME, USER, LANG, PATH, HERMES_HOME, HERMES_GATEWAY_LOCK_DIR, HERMES_DISABLE_LAZY_INSTALLS=1, HERMES_SKIP_UPDATE_CHECK=1, XDG_*_HOME, XDG_RUNTIME_DIR, TMPDIR` | — | `DISPLAY=<vacío>`; variables HERMES_* listadas |
| procesos | `--unshare-pid`, `--die-with-parent` | — | "procesos visibles: 5" (no ve a Jarvis ni al gateway real) |
| red | del host (para Ollama `127.0.0.1:11434`); `--demo-offline` la quita | — | con red: `lo wlp1s0 enx…`; sin red: solo `lo` ✅; Ollama responde 200 desde dentro ✅ |

Puerto del api_server de prueba: **8643** (`.env` del home de prueba), distinto del 8642 real. El `.env` de prueba no contiene claves reales.

Guardarraíl: `hermes-sandbox.sh -- <comando>` se niega (código 2) salvo `FABLE_SANDBOX_OK=1`, para que nadie ejecute Hermes ahí por accidente antes del OK de Walter. ✅

## 4. Hipótesis que la prueba de Nivel 2 debe confirmar

| # | Hipótesis 💭 | Cómo se verifica | Si falla |
|---|---|---|---|
| H1 | Con `~/.hermes/installs` montado en `HERMES_HOME/installs`, Hermes encuentra el runtime y **no** intenta instalar | `hermes status` dentro del sandbox no imprime "preparing dependencies" | Montar además el checkout como data root propio, o permitir un runtime en el home de prueba (una sola vez, ~640 MB) |
| H2 | `HERMES_DISABLE_LAZY_INSTALLS=1` convierte cualquier intento de instalar en un error claro, no en una escritura | mensaje de error y salida ≠ 0; `find ~/.hermes -newer marca` vacío | Igual que H1 |
| H3 | Las dos rutas `.leases` en tmpfs bastan; Hermes no escribe en ningún otro sitio del runtime | `strace -f -e trace=openat -o /tmp/traza hermes status` dentro del sandbox, filtrar `O_WRONLY|O_RDWR` fuera del home de prueba | Añadir tmpfs sobre la ruta que aparezca |
| H4 | `facts.json` del almacén solo se escribe durante la sincronización, no en operación normal | igual que H3 | Montar `~/.hermes/tools` con tmpfs sobre `facts.json` |
| H5 | El `install_id` (`5f1dacf39031e9ba`) no depende de la ruta del data root; Hermes acepta el runtime montado | `hermes status` muestra "Install directory" y modelo `qwen3.5:4b / custom` | Copiar `installs/` al home de prueba (copia, no instalación: ~640 MB) |
| H6 | El gateway de prueba en 8643 no colisiona con el real: locks propios, `HERMES_GATEWAY_LOCK_DIR` distinto | el gateway real sigue `active` con el mismo PID; `ss -ltn` muestra 8642 y 8643 | Parar el de prueba; revisar `gateway/host_rendezvous.py` |

Prueba propuesta (cuando Walter la autorice), en este orden y con RAM disponible ≥ 3 GB:
1. `FABLE_SANDBOX_OK=1 bash fable/pruebas/hermes-sandbox.sh -- hermes --version` (sin red: `--demo-offline` primero).
2. `… -- hermes status` → H1, H2, H5.
3. `… -- strace -f -e trace=openat -o /tmp/traza hermes status` → H3, H4 (strace ✅ disponible en Mint; se confirma con `command -v strace` antes).
4. `… -- hermes chat -Q --oneshot --query-file …` con el modelo local → prueba funcional.
5. Solo si 1–4 pasan: `… -- hermes gateway run` (8643) durante 2 minutos → H6; parar con Ctrl-C (muere todo por `--die-with-parent`).
Verificación externa tras cada paso: `find ~/.hermes ~/.openjarvis ~/.local/state -newer <marca> -type f` (excluyendo estado automático) debe estar vacío; PIDs 3347 y 1655 inalterados.

## 5. Qué NO cubre este diseño (honestidad)
- La **red** no se aísla (por diseño, para Ollama). Un Hermes de prueba con claves reales podría llamar a proveedores de nube; por eso el `.env` de prueba no tiene claves y el modelo es local. Para pruebas con nube, se añadirían las claves solo en ese `.env` y se aceptaría el gasto de cuota.
- **SuperHermes** (`/mnt/Datos`) es visible en solo lectura dentro del sandbox (está bajo `/`). Si una prueba no debe leerlo, añadir `--tmpfs /mnt/Datos`.
- bwrap no limita RAM/CPU. Para eso: `systemd-run --user --scope -p MemoryMax=2G bash hermes-sandbox.sh …` (opción D encima de A) ✅ `systemd-run` disponible.
- El escritorio: sin `DISPLAY` el navegador headed y `computer_use` fallan; es lo deseado en pruebas. Para probar navegador se usaría `headed: false` (ya en el `config.yaml` de prueba) y Chromium escribiría su perfil en el home de prueba.

## 6. Recomendación final
Adoptar **A (bwrap)** como entorno de Nivel 1 de FABLE para Hermes. Costo: $0, nada que instalar, nada que cambiar en producción. Riesgo residual: las seis hipótesis de la sección 4, todas verificables en una sesión de prueba de ~15 minutos cuando Walter la autorice. Si H1/H5 fallan, el plan B es copiar (no instalar) `installs/` al home de prueba (~640 MB, dentro de `/home/walas/fable/`), lo que sigue sin tocar producción.
