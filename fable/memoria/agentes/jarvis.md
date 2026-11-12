# Agente JARVIS — estado y capacidades (verificado 12 nov 2026)

**Rol:** interfaz. Voz en el PC (micrófono interno) y Telegram. No razona por sí mismo: delega en Hermes.

## Dónde vive
- Raíz: `/home/walas/.openjarvis/` (datos + código propio).
- Base OpenJarvis (upstream `open-jarvis/OpenJarvis`, commit `45504ac`, 1 nov 2026, `1.0.5.dev163`): `~/.openjarvis/src/`.
- Venv que corre: `~/.openjarvis/src/.venv/` (Python 3.13.18). Venv duplicado del CLI: `~/.openjarvis/.venv/`.
- **Programa activo:** `~/.openjarvis/jarvis_voz.py` (839 líneas, 10 nov). Copia en `/home/walas/fable/jarvis/`.
- Obsoleto: `~/jarvis_voz.py` (92 líneas, sin Hermes). No usar.

## Cómo corre
- Autostart: `~/.config/autostart/jarvis.desktop` → `bash ~/.openjarvis/jarvis.sh` (30 s de retardo, terminal visible).
- `jarvis.sh` fija `JARVIS_NUM_CTX=4096` y sink HDMI; lanza `jarvis_voz.py`.
- Hilos: micrófono/Whisper, Telegram (polling), vigilante del buzón `~/.openjarvis/avisos/`.
- Crontab de usuario: `*/5 * * * * python3 ~/.openjarvis/puente_cron.py` (copia salidas de cron de Hermes al buzón).
- Relanzar (si se cae): `DISPLAY=:0 XAUTHORITY=~/.Xauthority setsid gnome-terminal --title=JARVIS -- bash ~/.openjarvis/jarvis.sh`.
- Trampa: `pkill -f`/`pgrep -f jarvis_voz.py` se encuentran a sí mismos. Usar PIDs.

## Modelos
- STT: faster-whisper `small`, int8, CPU, 4 hilos, Silero VAD, `VOCABULARIO` como initial_prompt. ~10 % de palabras erradas (medido 6 nov). `large-v3-turbo` no sirve aquí (12 s/frase, 2,7 GB).
- TTS: Edge TTS (nube gratis) con respaldo local Kokoro (`ef_dora`, arrastra torch CPU).
- Razonamiento: Hermes vía API. Respaldo si Hermes no responde: Ollama `qwen3.5:4b` (`127.0.0.1:11434`).

## Conexiones
- → Hermes: `http://127.0.0.1:8642/v1/runs` (SSE: `tool.started`, `approval.request`, `steer`, `stop`) por `hermes_runs.py`; respaldo `/v1/chat/completions` por `hermes_cliente.py`. Clave en `~/.openjarvis/hermes.env` (debe coincidir con `API_SERVER_KEY` de `~/.hermes/.env`). Sesión `jarvis-telegram-v2-<chat>`.
- → escribe skills dictadas en `~/.hermes/skills/<slug>/SKILL.md` (`jarvis_tareas.py`).
- ← lee `~/.openjarvis/avisos/*.txt` y los dice en voz alta / manda a Telegram.
- Telegram: `~/.openjarvis/telegram.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`). Hermes NO tiene Telegram activo.

## Configuración y memoria
`config.toml` (motor ollama, agente orchestrator, perfil seguridad personal), `SOUL.md`, `USER.md`, `MEMORY.md` (vacío), `memory.db`, `procedimientos.json`, `traces.db`, `telemetry.db`, `audit.db`.

## Limitaciones conocidas
- En el PC no se puede decir "detente" por voz mientras corre una tarea (el bucle espera); solo por Telegram.
- Confianza Whisper < −0,5 → pregunta "¿Dijo: …?".
- El modelo gratis de Hermes confabulaba que corría "en un servidor remoto"; `CONTEXTO_ACCION` en `jarvis_voz.py` lo corrige.
