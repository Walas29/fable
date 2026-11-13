# B9 — Retirar Gemini de las rutas sensibles de Hermes

Fecha: 13 nov 2026 · Preparó: Claude Code (Opus 4.8) · Estado: **CORREGIDO, PENDIENTE DE AUTORIZACIÓN** (Nivel 3; nada aplicado a producción).
Script: `propuestas/B9/b9.sh` · Verificado sobre una copia de `config.yaml` (no se tocó `~/.hermes`).

## Problema (el único FALLO de costo-cero/privacidad activo)
El validador v2 contra la config real marca 2 fallos, ambos por Gemini en rutas que reciben datos sensibles:
1. `fallback_providers[0]` → `gemini / gemini-3.8-flash` (primer fallback de razonamiento).
2. `tts.provider` → `gemini / gemini-3.1-flash-tts-preview`.

El nivel gratis de Gemini **usa prompts y respuestas para mejorar los productos de Google y los pueden revisar humanos** (términos oficiales de "Unpaid Services"). Hermes maneja datos de negocio y una bóveda con acceso a dinero real.

## Cambios (bloques de texto exactos en `~/.hermes/config.yaml`)
**Fallback** — se quita Gemini; Groq primero (Services Agreement §4.2: no entrena), OpenRouter después:
```yaml
fallback_providers:
  - provider: custom:groq
    model: qwen/qwen3.8-27b
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
```
**TTS** — `provider: "gemini"` → `provider: "edge"`. Edge TTS es el default de Hermes, **gratis sin cuenta ni clave (sin cobro posible) y no entrena**. El TTS de Hermes solo actúa con Telegram, hoy **desactivado**, así que el impacto operativo inmediato es nulo.

## Decisiones y por qué
- **Gemini se quita, no se mueve al final:** en una ruta sensible, Gemini entrena esté donde esté; moverlo no quita el fallo. El modelo principal (OpenRouter nemotron-ultra) no se toca.
- **Groq como primer fallback:** es el único proveedor de nube con contrato que prohíbe entrenar, y tiene cuota propia (1K req/día en plan Free, confirmado en la cuenta el 13 nov).
- **TTS → Edge, no local:** no hay ningún TTS local instalado en el venv de Hermes (solo `edge_tts`); instalar uno (kittentts/piper) sería Nivel 2/3. Edge quita el fallo (no entrena) y deja solo un AVISO de privacidad. **Privacidad total del TTS = sub-propuesta opcional: instalar un motor local.**

## Instalación (cuando Walter autorice)
```bash
FABLE_B9_OK=1 bash ~/fable/propuestas/B9/b9.sh --aplicar
systemctl --user restart hermes-gateway          # con Hermes ocioso; relee config.yaml
python3 ~/.hermes/scripts/auditor.py --aceptar    # acepta el cambio esperado de config.yaml
```
El script respalda `config.yaml` en `~/.claude/backups/` y `~/fable/respaldos/B9/`, reemplaza los dos bloques solo si están tal cual, valida que el YAML resultante parsea, y corre el validador v2 (debe dar 0 fallos).
**Rollback:** `bash ~/fable/propuestas/B9/b9.sh --revertir ~/.claude/backups/config.yaml.<fecha>.pre-B9` y reiniciar el gateway.

## Prueba ejecutada (13 nov, sobre copia en scratchpad, producción intacta)
- `--aplicar` → YAML OK · **validador: 0 FALLOS · 0 menciones de gemini** · "OK B9".
- `--revertir` → copia **idéntica** al `config.yaml` original (`diff` limpio; Gemini vuelve).
- `--aplicar` sin `FABLE_B9_OK=1` → se niega, código 2.
Tras B9 quedan solo AVISOS de privacidad (OpenRouter sin opt-out confirmado; Edge envía texto a Microsoft) — ninguno es FALLO.

## Riesgo residual
- Si OpenRouter (principal + fallback) se satura y Groq agota su cuota, Hermes se queda sin más escalones de nube (antes caía a Gemini). Es el precio de la privacidad; el modo local (Ollama) sigue disponible para Jarvis. Aceptable y reversible.
- Edge TTS envía el texto a Microsoft sin contrato (AVISO). Solo relevante si se reactiva Telegram en Hermes.

## Estado: APLICADO (13 nov 2026, 06:21) — autorización de Walter: "Sí, aplica B9"
- `FABLE_B9_OK=1 b9.sh --aplicar` → código 0, YAML válido, validador 0 FALLOS.
- `systemctl --user restart hermes-gateway` → active, MainPID 1639 → 15742, `/health` 200 al 4.º intento.
- `auditor.py --aceptar` → estado aceptado; `congelado` desaparece del estado. `sesion-reposo` **sigue pausado** (reanudarlo es C3, no autorizado).
- Jarvis no se tocó (PID 5346, sin reinicio). Journal del gateway sin errores nuevos tras el reinicio.
- Evidencia: `propuestas/B9/evidencia/aplicado-2026-11-13.txt` (bloques resultantes, veredicto, sha256 de config y respaldo).
- **Rollback:** `bash ~/fable/propuestas/B9/b9.sh --revertir ~/.claude/backups/config.yaml.20261113-062138.pre-B9` y reiniciar el gateway.
- Pendiente de observar: primera caída real a fallback (Groq) y que no aparezcan 403/429 de Groq en el journal.
