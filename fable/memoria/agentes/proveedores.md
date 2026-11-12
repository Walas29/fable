# Proveedores y modelos — registro de costo cero (§3)

Regla: antes de usar un proveedor, esta tabla debe tener **límite, privacidad y fecha de verificación con fuente oficial**. Si la fecha tiene más de 30 días, se vuelve a verificar. Nunca se guarda una clave aquí. "✅ oficial" = leído en la página del proveedor el día indicado; "📄 terceros" = blogs/agregadores, no fiable; "⏳" = sin verificar.

| Proveedor / modelo | Uso actual | Costo | Límite (verificado) | Privacidad (verificada) | Verificado | Fuente |
|---|---|---|---|---|---|---|
| OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` | Hermes principal | $0 | ✅ oficial: **20 req/min; 50 req/día** si la cuenta compró <10 créditos en toda su vida, 1 000/día si compró ≥10. Saldo negativo bloquea incluso los `:free`. Cuota **compartida** entre Hermes y cualquier otro cliente con la misma cuenta. | ⚠️ La página del modelo no declara política de datos de los proveedores que lo sirven (DeepInfra, KT, Baseten, Venice). Hay opt-out de entrenamiento en los ajustes de cuenta: "If you opt out of training in your account settings, OpenRouter will not route to providers that train." **Pendiente: confirmar que Walter tiene ese opt-out activado** (decisión suya; ajuste de cuenta). | 2026-11-12 | openrouter.ai/docs/api/reference/limits · openrouter.ai/docs/features/privacy-and-logging |
| OpenRouter `nvidia/nemotron-3.5-lightning:free` | Hermes fallback 2 | $0 | ✅ mismos límites `:free` (misma cuota diaria) | igual que arriba | 2026-11-12 | igual |
| Gemini `gemini-3.8-flash` | Hermes fallback 1 | $0 (nivel gratis) | ⚠️ ✅ oficial: el nivel gratis existe, pero Google **ya no publica** RPM/RPD por modelo Flash; se consultan por proyecto en aistudio.google.com/rate-limit. Terceros citan 20–250 RPD (📄 no fiable). | ❌ ✅ oficial (términos, servicios no pagados): Google **usa prompts y respuestas para mejorar sus productos** y "human reviewers may read, annotate, and process your API input and output". "Do not submit sensitive, confidential, or personal information to the Unpaid Services." | 2026-11-12 | aistudio.google.com/docs/rate-limits · aistudio.google.com/docs/terms |
| Gemini `gemini-3.1-flash-tts-preview` | Hermes TTS (Telegram, apagado) | $0 | ⏳ sin cifras públicas del nivel gratis | igual que arriba | 2026-11-12 | igual |
| Groq `qwen/qwen3.8-27b` | Hermes fallback 3 + auxiliares (aprobación, títulos, MCP) | $0 | ✅ oficial (tabla "plan base"): **30 RPM, 1 000 RPD, 8 000 TPM, 200 000 TPD**. Límites por organización, no por clave. (La página tiene pestañas Free/Developer; la tabla extraída es la base.) | ✅ oficial: "By default, Groq does not retain customer data for inference requests" (excepciones: hasta 30 días por fiabilidad/abuso). **ZDR activable por cualquier cliente** en Data Controls. Datos en GCP, EE. UU. Entrenamiento: la página "Your data" no lo dice; terceros citan que el Services Agreement lo prohíbe (📄 ⏳ leer el acuerdo). | 2026-11-12 | console.groq.com/docs/rate-limits · console.groq.com/docs/your-data |
| Groq Whisper (`whisper-large-v3`/`-turbo`) | Hermes STT | $0 | ✅ oficial: 20 RPM, 2 000 RPD, 7 200 s de audio/hora, 28 800 s/día | igual que Groq arriba; el audio sale del equipo | 2026-11-12 | console.groq.com/docs/rate-limits |
| Edge TTS | Jarvis TTS | $0 (sin clave) | ⏳ servicio no oficial de Microsoft; sin límites documentados; puede cerrarse sin aviso | el texto sale a Microsoft | ⏳ | — |
| Ollama `qwen3.5:4b`, `qwen3.5:2b` | Jarvis respaldo local; router de FABLE (último escalón) | $0 | hardware: CPU, ~3,3 GB RAM al cargar el 4b | 100 % local | 2026-11-12 ✅ | `ollama list` |
| faster-whisper `small` | Jarvis STT | $0 | CPU | 100 % local | 2026-11-12 ✅ | código |
| Kokoro `ef_dora` | Jarvis TTS respaldo | $0 | CPU, torch | 100 % local | 2026-11-12 ✅ | código |
| Claude Pro (Claude Code) | Arquitecto / motor de FABLE en sesiones de Walter | Ya pagado (sin costo marginal) | cuota del plan | según política de Anthropic para consumidores | 2026-11-12 | memoria de Claude |
| Telegram Bot API | Jarvis | $0 | sin límite relevante | los mensajes pasan por Telegram | 2026-11-12 ✅ | código |
| Canva MCP | Hermes (fallando OAuth) | $0 | — | — | 2026-11-12 ✅ falla | journal |
| `ia-embed.service` (llama.cpp + Qwen3-Embedding-0.6B) | nadie (unidad deshabilitada) | $0 | CPU | 100 % local | 2026-11-12 ✅ | systemd |

## Conclusiones para el router de FABLE (12 nov 2026)
1. **OpenRouter `:free` es escaso:** 50 req/día compartidos con Hermes. El router de FABLE no debe gastarlos salvo tarea de Walter; Hermes ya hace ~10–300 llamadas/hora según el auditor histórico ("uso desbocado: 291 llamadas/hora").
2. **Gemini gratis no es apto para datos personales ni de negocio** (entrenamiento + revisión humana por términos). Hoy es el **primer** fallback de Hermes: propuesta B9 → moverlo al último lugar o quitarlo de la cascada para tareas con datos de Walter (Nivel 3, config de producción).
3. **Groq es el más limpio de los gratuitos** (sin retención por defecto, ZDR disponible, 1 000 RPD). Recomendación: activar ZDR en la consola de Groq (lo hace Walter; ajuste de cuenta) y subirlo a primer fallback.
4. **Verificado=true en `modelos.json`** solo puede ponerse cuando la fila tenga límite y privacidad ✅ y Walter haya confirmado el opt-out (OpenRouter) o ZDR (Groq).

## Historial
- 2026-11-06: `thinkingmachines/inkling:free` dejó de ser gratis (~15 s de reintentos por orden). Sustituido por nemotron.
- 2026-11-12: tabla creada y verificada contra páginas oficiales de OpenRouter, Groq y Google AI Studio (ver fuentes). Pendientes: opt-out de entrenamiento en OpenRouter (cuenta de Walter), ZDR en Groq (cuenta de Walter), Services Agreement de Groq.
