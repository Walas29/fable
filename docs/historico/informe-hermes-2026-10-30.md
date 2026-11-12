# Informe: agente Hermes con modelos gratis — estado al 30-oct-2026

> **Para Claude:** evalúa si este agente está completo según el objetivo de abajo. Dime qué falta, qué riesgos ves (sobre todo de gasto y de RAM) y qué harías después, en orden de prioridad. Responde en español, directo y corto. Todo lo marcado ✅ fue verificado con comandos reales el 29 y 30 de octubre.

## 1. Contexto

- **Equipo:** Lenovo IdeaPad S145-14IIL, Linux Mint 22.3, i5-1035G4 (4 núcleos / 8 hilos), 8 GB RAM (máx. 12 GB oficial), sin GPU dedicada. NVMe con 153 GB libres; `/mnt/Datos` es HDD.
- **Agente:** Hermes Agent en `~/.hermes` (commit `3b63f7b0a4`), servicio systemd de usuario `hermes-gateway`, conectado a Telegram.
- **Regla principal del dueño:** CERO GASTO. Solo modelos gratis; DeepSeek no se usa (cuesta).

## 2. Objetivo original (prompt de configuración)

| Rol | Plan original | Qué quedó |
|---|---|---|
| Cerebro | OpenRouter `openai/gpt-oss-120b:free` | OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` (gpt-oss-120b:free ya no es gratis: HTTP 404 "unavailable for free") |
| Respaldo del cerebro | Groq | 1) OpenRouter `nvidia/nemotron-3.5-lightning:free` → 2) Groq `qwen/qwen3.8-27b` |
| Auxiliares (approval, títulos, MCP) | Groq `gpt-oss-120b` | Groq `qwen/qwen3.8-27b` |
| Embeddings locales | Qwen3-Embedding-0.6B Q8_0 con llama.cpp | Corriendo en `127.0.0.1:8084`, **no conectado a Hermes** |

## 3. Qué funciona (con evidencia)

- ✅ **Gateway** activo; Telegram respondió hoy a un mensaje real (`platform=telegram`, modelo nemotron-3-ultra:free, 34 s).
- ✅ **Cerebro:** precio verificado en vivo en `GET /api/v1/models` → prompt 0, completion 0, contexto 1.000.000.
- ✅ **Respaldo probado:** se forzó la caída del principal con un modelo inexistente; el log muestra `Fallback activated → nvidia/nemotron-3.5-lightning:free` y respondió.
- ✅ **Groq:** clave HTTP 200; generación de títulos con qwen sin errores (antes fallaba).
- ✅ **Embeddings:** `POST /v1/embeddings` → HTTP 200, vector de 1024. Escucha solo en 127.0.0.1, protegido con API key.
- ✅ **Tope de gasto:** la key de OpenRouter que usa Hermes tiene `limit: 0` (confirmado por API). Uso histórico $9,98 de antes de este trabajo.
- ✅ **Validador propio** (`config-validator`, hook en `on_session_start`): pasa OK; sigue rechazando modelos de OpenRouter sin `:free`.
- ✅ **Errores en el log del agente hoy:** 0 fallos de API, 0 fallos de títulos en 10 llamadas.

## 4. Problemas encontrados y cómo se resolvieron

1. **Groq + gpt-oss da HTTP 400.** Hermes envía `reasoning_effort` como "default" o "none" a la URL de Groq, y gpt-oss solo acepta low/medium/high. Se pasó a `qwen/qwen3.8-27b`, que sí lo acepta.
2. **Groq no sirve como respaldo del cerebro.** El plan gratis permite 8.000 tokens por minuto y cada petición de Hermes pesa ~16.000–18.000 tokens, así que responde HTTP 413. Hermes lo interpreta como contexto lleno y corta la cadena. Por eso OpenRouter lightning quedó primero y Groq segundo.
3. **El límite de $0 estaba en otra key** ("Default key"). Se corrigió en la key real (`Hermesvideo`).
4. **Una clave de Groq se expuso en el chat:** se borró en la consola de Groq y se creó otra.

## 5. Lo que NO está hecho

- ❌ **Embeddings conectados a Hermes:** la documentación no tiene un ajuste para un endpoint de embeddings propio. Existe un proveedor de memoria (plugin) con `Embedder: openai, ollama`; no se revisó a fondo si acepta un servidor llama.cpp.
- ❌ **Approval y MCP en Groq** no se probaron directamente (usan la misma ruta que los títulos, que sí funciona).
- ❌ **Whisper por Groq (audio):** no configurado. `stt` usa la opción por defecto.
- ❌ **Gemini como respaldo extra** del cerebro: no configurado.
- ❌ **Modelo local "portero" (Qwen3 1.7B):** no montado; con la RAM actual no se recomienda.

## 6. Riesgos

- **Límite diario de OpenRouter:** el plan gratis da unas 50 peticiones al día (dato de una fuente externa, no verificado en vivo). Con varias llamadas por tarea se puede agotar rápido; entonces cae a lightning (misma cuenta y mismo límite) y luego a Groq, que no aguanta el tamaño. **Puede quedarse sin cerebro a mitad del día.**
- **RAM:** 1,1 GB disponibles de 7,6 GB. Hay avisos de "memory pressure" en el gateway. El servicio de embeddings ocupa ~0,7 GB.
- **Gasto posible fuera de OpenRouter:** TTS usa Gemini (`gemini-3.1-flash-tts-preview`) con `GEMINI_API_KEY`. **No se verificó** si ese modelo está en el plan gratis de Google.
- **DeepSeek:** no está configurado como modelo ni respaldo, pero su clave sigue en `.env` (el dueño decidió dejarla).
- **Privacidad:** los planes gratis pueden usar los datos para entrenar. No deben pasar datos de clientes ni bancarios.
- **Telegram:** la conexión se cae y se recupera sola varias veces al día (problema de red hacia api.telegram.org).

## 7. Archivos modificados y respaldos

| Archivo | Cambio | Respaldo |
|---|---|---|
| `~/.hermes/config.yaml` | `fallback_providers`, nuevo `providers.groq`, nuevo `auxiliary` | `.bak-20261029-075837` (original), `-101556`, `-101713` |
| `~/.hermes/.env` | `GROQ_API_KEY` agregada | `.bak-20261029-075422` |
| `~/.hermes/skills/config-validator/validate.py` | Acepta modelos de Groq; revisa también approval y mcp | `.bak-20261030-115212` |
| `~/.config/systemd/user/ia-embed.service` | Nuevo (embeddings, sin arranque automático) | — |
| `~/models/Qwen3-Embedding-0.6B-Q8_0.gguf` | Nuevo (610 MB, en NVMe) | — |
| `~/.local/bin/ia-embed-toggle` + `.desktop` | Botón ON/OFF de embeddings en escritorio y menú | — |
| `~/.config/nemo/desktop-metadata` | Iconos del escritorio movibles libremente | `.bak-*` |

## 8. Preguntas para el evaluador

1. ¿Está completo para uso diario por Telegram, o el límite de ~50 peticiones/día de OpenRouter lo hace inviable?
2. ¿Qué respaldo gratis del cerebro aguantaría ~18.000 tokens por petición (Gemini Flash gratis, Cerebras, Mistral, otro)?
3. ¿Vale la pena conectar los embeddings o conviene apagarlos y ahorrar RAM?
4. ¿Cómo confirmar sin gastar que el TTS de Gemini está en el plan gratis?
