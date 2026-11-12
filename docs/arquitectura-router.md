# Arquitectura objetivo del router de FABLE (costo cero, local-first)

Fecha: 12 nov 2026. **Diseñar no autoriza cambiar el router de producción**: la cascada real de Hermes (`fallback_providers` en `~/.hermes/config.yaml`) no se toca; su cambio es la propuesta B9 (Nivel 3). Lo que sigue está implementado solo en el prototipo `fable/router/` (10 pruebas OK).

## 1. Cascada objetivo (orden de Walter, verificado contra `docs/proveedores-modelos.md`)

| Escalón | Motor | Condición para usarlo | Estado en `modelos.json` |
|---|---|---|---|
| 1 | **Ollama local** `qwen3.5:4b` (`2b` si RAM libre < 3 GB) | siempre; único motor sin internet | `verificado: true`, primero en `orden` |
| 2 | **Groq** `qwen/qwen3.8-27b` | 🔒 Walter lee los límites Free en su cuenta y activa ZDR → entonces `verificado: true` | `verificado: false` (salta) |
| 3 | **Gemini gratis** `gemini-3.8-flash` | solo consultas **no sensibles** (`solo_no_sensible: true`); 🔒 cuota real en AI Studio | `verificado: false` (salta); el flag `--sensible` lo excluye siempre |
| 4 | **OpenRouter** `:free` | **reservado para Hermes** (50 req/día por cuenta) | `activo: false` (FABLE no lo gasta) |
| 5 | **Claude Code CLI** (Pro) | solo con decisión C1 de Walter (consume su cuota Pro) | `activo: false` |

Voz: **STT faster-whisper `small` local** (ya en Jarvis; B3 lo propone para Hermes) · **TTS Kokoro local** principal; **Edge TTS** solo para texto no sensible (servicio no oficial sin contrato).

## 2. Reglas que el router aplica (código, no promesas)
1. `verificado=false` → nunca se llama (prueba `test_nunca_llama_a_un_motor_no_verificado`).
2. `--sensible` → se saltan los motores `solo_no_sensible` (prueba `test_consulta_sensible_salta_motores_que_entrenan`).
3. Cuota diaria por motor en `fable/router/.cuotas.json`; agotada → siguiente (prueba `test_respeta_cuota_diaria`).
4. Sin internet → solo locales (prueba `test_sin_internet_solo_queda_el_local`).
5. Falla uno → siguiente; fallan todos → error claro, nunca respuesta inventada.
6. La identidad de FABLE (`fable/memoria/identidad.md` + `core.md`) va como system prompt en todos los motores.

Estado hoy (`router.py --estado`): usaría **Ollama**; Groq y Gemini saltan por "no verificado"; OpenRouter y Claude desactivados.

## 3. Cómo encaja con Hermes y Jarvis (sin cambios en producción)

```
 Walter ─ voz/Telegram ─► JARVIS ─► HERMES api_server 8642 ─► fallback_providers de Hermes
                                                              (nemotron:free → gemini → lightning:free → groq)   ← producción, intocable
 FABLE (prototipo, ~/fable) ─► router.py ─► Ollama ▸ [Groq] ▸ [Gemini no sensible] ▸ (OpenRouter reservado) ▸ (Claude C1)
```
Cuando Walter apruebe B9, la cascada de Hermes quedaría alineada con esta: Groq primero, OpenRouter después, Gemini último o fuera.

## 4. Lo que falta para pasar de prototipo a uso real (todo requiere su decisión)
- 🔒 Tres ajustes de cuenta (OpenRouter opt-out, Groq ZDR + límites Free, Claude entrenamiento).
- Prueba real contra Ollama local (no ejecutada: RAM libre 1,8 GB; cargar el 4b empuja a swap). Se hará cuando Walter autorice o cuando haya ≥ 3 GB libres.
- Fase 3: el router pasa a ser el orquestador entre Jarvis y Hermes (decisión C4).
