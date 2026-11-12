# Agente HERMES — estado y capacidades (verificado 12 nov 2026)

**Rol:** ejecutor. Agente autónomo con navegador, control del escritorio, skills, cron y memoria propia. Razona con modelos gratuitos en la nube.

## Dónde vive
- HERMES_HOME: `/home/walas/.hermes/` (config, estado, memorias, skills, vault, cron).
- Código: `~/.hermes/hermes-agent/` (upstream `NousResearch/hermes-agent`, `v0.21.7+241.g3b63f7b`, 12 oct 2026, sin cambios locales). Python propio 3.14.7 y Node 26 en `~/.hermes/tools/`.
- Binario: `~/.local/bin/hermes` → `~/.hermes/hermes-agent/.hermes/bin/hermes`.
- Scripts propios de Walter: `~/.hermes/scripts/` (copia en `/home/walas/fable/hermes/scripts/`).
- Memoria larga: `/mnt/Datos/SuperHermes/` (NTFS) vía skill `superhermes`.
- Una sola instalación (`~/.hermes/installs/5f1dacf39031e9ba`).

## Cómo corre
- `hermes-gateway.service` (systemd --user, enabled): `hermes gateway run`, `WorkingDirectory=~/.hermes`, drop-in `hermes-gateway.service.d/pantalla.conf` con `DISPLAY=:0` + `XAUTHORITY` para que navegador y `computer_use` actúen en el escritorio real.
- `hermes-presencia.service`: `scripts/presencia.py`, congela la sesión de Hermes cuando Walter usa el PC.
- api_server en `127.0.0.1:8642` (solo localhost). Telegram del gateway: `platforms.telegram.enabled: false`.
- Cron interno (`~/.hermes/cron/jobs.json`, campo `enabled`, NO `paused`), 7 trabajos: **activos** `revision-diaria` (0 8 * * *), `autoevaluacion-semanal` (0 9 * * 0), `auditor` (*/10), `limpiar-navegadores` (*/10), `facebook-plan-lunes` (0 9 * * 1), `facebook-plan-jueves` (0 9 * * 4), todos con `last_status: ok` el 12 nov; **pausado** solo `sesion-reposo` (*/2, telegram) desde el 31 oct. Confirmar siempre con `hermes status` ("6 active, 7 total"). Scripts de cron no aceptan argumentos y viven en `~/.hermes/scripts/`; se editan con `hermes cron edit <id> --script X --deliver local`.
- `limpiar_navegadores.py` solo mata Chromium cuyo `--user-data-dir` ya no existe; no cubre los `browser_harness.daemon` (Python).
- Unidad extra `ia-embed.service` (disabled, inactiva): llama.cpp + `~/models/Qwen3-Embedding-0.6B-Q8_0.gguf` en `127.0.0.1:8084`, clave en `~/.config/ia-local/api-key`. Nadie la usa hoy.
- Hablarle desde la terminal: `hermes chat --query-file <archivo> --oneshot -Q`.

## Modelos (config.yaml, esquema 50)
- Principal: `nvidia/nemotron-3-ultra-550b-a55b:free` (OpenRouter).
- Fallback: `gemini-3.8-flash` → `nvidia/nemotron-3.5-lightning:free` → `qwen/qwen3.8-27b` (Groq).
- Auxiliares (aprobaciones, títulos, MCP): `qwen/qwen3.8-27b` en Groq.
- STT: Whisper en Groq (`stt.provider: groq`). Tiene `faster-whisper 1.2.1` instalado localmente sin usar.
- TTS: `gemini-3.1-flash-tts-preview` voz Kore (solo Telegram, apagado).
- `approvals.mode: smart`, `hooks_auto_accept: false`, `allow_all_users: false`.

## Herramientas
- `browser.headed: true`, `use_real_profile: false` (imposible: Chrome bloquea `Login Data`). `browser_vault` con bóveda Fernet en `~/.hermes/vault/` (handle para `https://broker.worbit.io`). La contraseña la carga Walter con `hermes vault add` en su terminal; nunca por chat.
- `computer_use` habilitado por `platform_toolsets.api_server: [hermes-api-server, computer_use]`. **Diferido tras `tool_search`**: el modelo no lo ve en la lista hasta cargarlo.
- MCP `canva` habilitado pero falla OAuth no interactivo en cada arranque (se aparca y reintenta).
- 32 skills en `~/.hermes/skills/` (29 con permisos 777 — riesgo).

## Memoria y configuración
- `config.yaml` (128 KB) + 7 `.bak`; `.env` (28 KB, claves) + 2 `.bak`; `SOUL.md` (v1, test 10 días 15–24 oct); `memories/MEMORY.md` (27 líneas), `memories/USER.md` (777).
- Estado: `state.db` (14 MB), `sessions/`, `logs/`, `runtime/`, `auth.json`, `kanban.db`, `response_store.db`, `runs_idempotency.db`.
- Enlaces `roadmap.md`, `test-10dias.md` → `/mnt/Datos/SuperHermes/registros/`.

## Rendimiento y trampas
- Un Chromium huérfano = 11 procesos y ~1 GB; se acumulan tras cada fallo. `scripts/limpiar_navegadores.py` los mata (solo si su `--user-data-dir` ya no existe). Hoy hay 2 `browser_harness.daemon` vivos.
- Las skills que Hermes dice crear pueden NO existir (su curator rechaza el patch en silencio): verificar en disco.
- `browser_vault fill` escribe la contraseña pero leer `#password.value` devuelve vacío por diseño (redacción). Verificar enviando y mirando la URL.
- El panel `broker.worbit.io` es React + Ant Design: usar el setter nativo de `HTMLInputElement.prototype.value` + `dispatchEvent('input')`. Detalle en skill `entrar-a-worbit-broker`.
