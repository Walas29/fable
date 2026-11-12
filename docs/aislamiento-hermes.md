# Aislamiento completo de Hermes para pruebas — implementación, evidencias y riesgos

Fecha: 12 nov 2026 (v2, sustituye al diseño de la mañana; copia anterior en `respaldos/antes-2026-11-12-noche/docs/`).
Autor: Claude Code (arquitecto FABLE). Estado: **sandbox implementado y validado con 78/78 pruebas automatizadas sin ejecutar `hermes`; la ejecución de `hermes` real dentro es Nivel 2 y no se ha hecho.**

Leyenda: ✅ comprobado por prueba automatizada (`fable/pruebas/resultados/2026-11-12_1346.md`) · 📄 leído en el código · 💭 hipótesis · ⏳ pendiente (Nivel 2)

## 1. Problema que resuelve (causa raíz, 📄 código de Hermes)
- El runtime (venv) se busca en `HERMES_HOME/installs/<install_key>/…`; un `HERMES_HOME` nuevo no lo tiene y Hermes lo instala ("preparing dependencies for this data root"), escribiendo además `~/.hermes/tools/facts.json` (almacén anclado al **checkout**, no a `HERMES_HOME`).
- `Path.home()` (207 usos), `TMPDIR`/`tempfile` (≈385), `XDG_*` (≈70), locks en `$XDG_STATE_HOME/hermes/gateway-locks`: **las variables de entorno no bastan**. Hay que aislar lo que el proceso *ve*.
- Evidencia del gateway real por `/proc` en `fable/salud/informes/mapa-rutas-hermes-2026-11-12_1314.md`.

## 2. Alternativas comparadas y decisión

| Opción | Archivos | Red | Escritorio | Hijos | Recursos | Instalar/root | Decisión |
|---|---|---|---|---|---|---|---|
| **A. bubblewrap 0.9 + `unshare -Urn` (capa de red) + `systemd-run --user --scope`** ✅ instalados; userns sin privilegios permitido | lista blanca, RO, tmpfs | netns propio, solo `lo`; Ollama por relay unix | sin DISPLAY/DBUS | pid ns + die-with-parent + scope | cgroup v2 delegado (cpu, memory, pids ✅) | **no** | **Elegida e implementada** |
| B. Solo variables de entorno | parcial | no | no | no | no | no | insuficiente (fue el fallo de A6) |
| C. `unshare` a mano para todo | igual que A, más frágil | igual | igual | parcial | igual | no | no aporta |
| D. `systemd-run` con `ProtectHome`… | requiere root para las propiedades fuertes | — | — | sí | sí | root | solo como complemento (usado para recursos) |
| E. Usuario Linux aparte | sí | no (misma red) | sí | sí | sí | `sudo adduser` (Nivel 3) + 2,2 GB duplicados | descartada por ahora |
| F. Docker/Podman (el repo trae Dockerfile) | sí | sí | sí | sí | sí | **no instalados** (Nivel 3) | descartada por ahora |
| G. `--cap-add` en bwrap anidado para `lo` | — | fallaba el mapeo de uid interno ✅ | — | — | — | — | descartada; `unshare -Ur` sí mapea |

Por qué A: cumple costo cero, no instala nada, no toca producción, y cada garantía se mide con una prueba real (sección 4).

## 3. Implementación (`fable/pruebas/hermes-sandbox.sh`, v2)

Capas: `systemd-run --user --scope` (límites) → `unshare -Urn --kill-child` (userns uid 1000→0 solo para `ip link set lo up`; netns con solo loopback) → `bwrap` (uid 1000, pid/ipc/uts ns, montajes, `--clearenv`, `--die-with-parent`, `--new-session`).

| Dentro | Origen | Modo | Por qué |
|---|---|---|---|
| `/usr`, `/etc` (+ enlaces `/bin /sbin /lib /lib64`) | sistema | RO | ejecutar Python/Node; TLS/locale |
| `/dev` mínimo, `/proc` propio | — | — | sin `/sys`, sin `/run/user` (keyring, dbus, X) |
| `/tmp`, `/run` | tmpfs | RAM | temporales; `/run` vacío |
| `$HOME` | tmpfs | RO al final | nada de producción existe |
| `~/.hermes/hermes-agent`, `~/.hermes/tools` | producción | **RO** | código y binarios; **sin** config, `.env`, vault, memorias, skills, cron, logs, state |
| `~/.hermes/installs` y `<prueba>/installs` | producción | **RO** | el venv graba rutas absolutas; Hermes lo busca en `HERMES_HOME/installs` |
| 5 × `.leases` (en ambas vistas) | — | tmpfs | lo único que Hermes escribe junto al runtime (📄 `/proc` del gateway real) |
| `fable/pruebas/hermes-home` (sin `installs`) | prueba | **RW: lo único en disco** | config de prueba, `.env` de prueba (puerto 8643, sin claves), locks, XDG, estado |
| `<prueba>/runtime/relay-ollama.py` | repo | RO | relay; el resto de `~/fable` no es visible |
| Entorno | `--clearenv` + `HOME USER LOGNAME LANG PATH HERMES_HOME HERMES_GATEWAY_LOCK_DIR HERMES_DISABLE_LAZY_INSTALLS=1 HERMES_SKIP_UPDATE_CHECK=1 XDG_*_HOME XDG_RUNTIME_DIR TMPDIR FABLE_SANDBOX` | — | sin DISPLAY, XAUTHORITY, DBUS, SSH_AUTH_SOCK, claves |

Runtime resuelto **sin adivinar** (`--info`): `INSTALL_KEY` = única clave de `installs/` con `facts.json` y venv existente (error si hay varias); `ENV_GEN` de `facts.json → packages.venv.environment`; `RT_GEN` de `pm-runtime/selected.json`; `.leases` por `find`; se exige que `pyvenv.cfg` apunte al Python empaquetado. Si algo falta o es un enlace simbólico, el script se niega (`die`).

Red: `--ollama` arranca en el host `relay-ollama.py host` (socket unix en el home de prueba → `127.0.0.1:11434`) y dentro `relay-ollama.py sandbox` (`127.0.0.1:11434` del netns → socket). Solo Ollama cruza; el socket se borra al salir. Sin `--ollama`, red totalmente aislada. **Internet: nunca.**

Guardarraíl: `-- <cmd>` exige `FABLE_SANDBOX_OK=1`; `--exec` sirve para pruebas (sh/python) y es lo que usa el banco.

## 4. Evidencias (prueba automatizada, condiciones reales, códigos de salida)
`bash fable/pruebas/test_sandbox.sh` → **78/78 OK, salida 0**, dos ejecuciones idénticas (`resultados/2026-11-12_1344.md`, `_1346.md`). `--control` (mismas comprobaciones fuera del sandbox) → **44 fallos**: las pruebas miden, no decoran. Detalle por grupo en `docs/plan-validacion-A6.md` §A.

Resumen de lo demostrado ✅: producción invisible e ilegible (config/.env/vault/memories/skills/cron/state/logs **no existen**); SuperHermes y `~/.openjarvis` no existen; escritura denegada en todo salvo home de prueba y `/tmp`; runtime RO y dependencias importables sin instalar; solo `lo`, 8642 e internet inalcanzables, Ollama solo vía relay; sin escritorio ni dbus; pid ns, uid 1000, sin huérfanos; límites 2G/200%/256 aplicados y scope destruido; producción sin cambios y gateway con el mismo PID.

## 5. Recursos (equipo Lenovo, 11 GB, 4 núcleos/8 hilos)
`MemoryMax=2G`, `MemoryHigh=1536M` (presión antes del OOM), `CPUQuota=200%` (2 hilos), `TasksMax=256`. Razón: con 1,8–2 GB libres típicos, el sandbox nunca puede empujar a Jarvis/Hermes a swap más allá de lo que el propio `MemoryMax` permite; si el modelo local (3,3 GB) no cabe, el sandbox falla, no el host. Ajustable con `SANDBOX_SIN_LIMITES=1` (no recomendado).

## 6. Riesgos residuales (honestos)
| # | Riesgo | Severidad | Mitigación / estado |
|---|---|---|---|
| R1 | `~/.hermes/hermes-agent` y `tools` son legibles (código, binarios, Chromium). Si el checkout contuviera secretos, se verían | Baja: ✅ buscado: solo `.envrc` (direnv, sin claves) y `.env.example` | Revisión periódica con `find -name '.env*'` |
| R2 | El relay expone **Ollama** al sandbox; Ollama puede cargar modelos (RAM del host) | Media | Solo con `--ollama`; MemoryMax no limita a Ollama (corre fuera). Antes de usarlo: RAM libre ≥ 3 GB |
| R3 | `/etc` completo es legible (sin secretos para el usuario; `/etc/shadow` ya es ilegible) | Baja | Podría reducirse a `/etc/{ssl,resolv.conf,…}`; no hecho para no romper Python/locale |
| R4 | bwrap no filtra llamadas al sistema (sin seccomp) | Baja | Hermes de prueba corre como uid 1000 sin capacidades; añadir `--seccomp` requiere un BPF compilado (pendiente) |
| R5 | **Hipótesis H0–H6 no validadas** (Hermes real podría intentar instalar o buscar rutas no previstas) | — | Nivel 2 pendiente; `HERMES_DISABLE_LAZY_INSTALLS=1` + RO hacen que falle en vez de escribir |
| R6 | Un operador puede saltarse el guardarraíl exportando `FABLE_SANDBOX_OK=1` | — | Es deliberado: la autorización es de Walter, no técnica |
| R7 | Ollama queda alcanzable también para cualquier proceso que Hermes lance dentro | Baja | Mismo alcance que Hermes; sin internet |

## 7. Qué NO se hizo (y por qué)
- No se ejecutó `hermes` dentro (regla de Walter). Plan exacto en `docs/plan-validacion-A6.md` §B.
- No se instaló nada (bwrap, unshare, systemd-run, strace, socat ya estaban).
- No se cambió ningún archivo de `~/.hermes`, `~/.openjarvis`, servicios, cron ni cuentas (✅ PROD01/PROD02 en cada ejecución).
