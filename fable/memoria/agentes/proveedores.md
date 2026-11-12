# Proveedores y modelos — registro de costo cero (§3)

Regla: antes de usar un proveedor, esta tabla debe tener **límite, privacidad y fecha de verificación**. Si la fecha tiene más de 30 días o la casilla dice "no verificado", se verifica contra la documentación oficial antes de usarlo. Nunca se guarda una clave aquí.

| Proveedor / modelo | Uso actual | Costo | Límite conocido | Privacidad | Verificado | Fuente |
|---|---|---|---|---|---|---|
| OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` | Hermes principal | $0 | **No verificado** (los `:free` tienen cuota diaria de peticiones; cambia sin aviso) | **No verificado**: los `:free` pueden usar prompts para entrenar | pendiente | openrouter.ai/docs (pendiente) |
| OpenRouter `nvidia/nemotron-3.5-lightning:free` | Hermes fallback 2 | $0 | No verificado | No verificado | pendiente | — |
| Gemini `gemini-3.8-flash` | Hermes fallback 1 | $0 (plan gratis) | No verificado | No verificado | pendiente | ai.google.dev (pendiente) |
| Gemini `gemini-3.1-flash-tts-preview` | Hermes TTS (Telegram, apagado) | $0 | No verificado | — | pendiente | — |
| Groq `qwen/qwen3.8-27b` | Hermes fallback 3 + auxiliares | $0 (plan gratis) | No verificado | No verificado | pendiente | console.groq.com/docs (pendiente) |
| Groq Whisper | Hermes STT | $0 | No verificado | Envía audio a terceros | pendiente | — |
| Edge TTS | Jarvis TTS | $0 (sin clave) | Sin límite documentado; servicio no oficial | Envía texto a Microsoft | pendiente | — |
| Ollama `qwen3.5:4b`, `qwen3.5:2b` | Jarvis respaldo local | $0 | Hardware: CPU, ~3,3 GB RAM al cargar | 100 % local | 2026-11-12 (instalados) | `ollama list` |
| faster-whisper `small` | Jarvis STT | $0 | CPU | 100 % local | 2026-11-12 | código |
| Kokoro `ef_dora` | Jarvis TTS respaldo | $0 | CPU, torch | 100 % local | 2026-11-12 | código |
| Claude Pro (Claude Code) | Arquitecto / motor de FABLE en sesiones de Walter | Ya pagado (sin costo marginal) | Cuota de uso del plan | Según política Anthropic | 2026-11-12 (memoria de Claude) | — |
| Telegram Bot API | Jarvis | $0 | Sin límite relevante | Mensajes pasan por Telegram | 2026-11-12 | código |
| Canva MCP | Hermes (fallando) | $0 (OAuth) | — | — | 2026-11-12: falla OAuth no interactivo | journal |

## Historial
- 2026-11-06: `thinkingmachines/inkling:free` dejó de ser gratis (~15 s de reintentos por orden). Sustituido por nemotron.
- 2026-11-12: tabla creada por FABLE a partir de `~/.hermes/config.yaml` y `~/.openjarvis/config.toml`. Casillas "no verificado" = tarea pendiente de fase 1 (investigación con fuentes oficiales).
