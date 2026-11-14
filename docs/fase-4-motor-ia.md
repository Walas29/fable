# Fase 4 — Motor de IA de Hermes: diagnóstico y propuesta

Fecha: 13 nov 2026 · Estado: **solo diagnóstico. Nada aplicado, nada instalado, ninguna clave tocada.**
Método: lectura de `~/.hermes/logs/agent.log*`, `~/.hermes/config.yaml` y el código de Hermes (solo lectura);
documentación oficial de cada proveedor; API pública de OpenRouter (sin clave). Cada dato lleva su etiqueta:
**[medido]** en los registros · **[fuente]** documentación o página citada · **[inferencia]** deducción mía · **[no verificado]**.

## 1. Corrección previa (error mío)

Hace unas horas anoté que la llamada de 31 minutos y los dos cortes eran la sesión "congelada" por el vigilante de
presencia. **Era falso.** Línea de tiempo [medido]: llamada nº 7 empieza 18:34:20 → corte 18:44:52 → corte 18:55:24 →
termina 19:05:16 → el vigilante congela a las 19:08:49. La lentitud fue del proveedor. Ya está corregido en la memoria.

## 2. Diagnóstico: qué pasó realmente

**El modelo no es lento en general; tiene una cola de bloqueos, y Hermes la paga entera antes de usar el respaldo.**

| Hecho | Dato [medido] |
|---|---|
| Llamadas a `nemotron-3-ultra:free` analizadas | 1.725 (27 oct – 13 nov) |
| Latencia normal | mediana 4,7–8,0 s según tamaño de entrada; p90 14–36 s |
| Llamadas de más de 60 s | 1–3 % de cada tramo de tamaño; de más de 300 s: 0 % salvo las salidas largas |
| Relación con el tamaño de la entrada | **débil**: con 100 mil+ tokens la mediana sigue en 7,7 s |
| Relación con el tamaño de la **salida** | **fuerte**: de 116 llamadas con salida ≥ 1.000 tokens, las 8 más lentas tardaron 107, 125, 181, 191, 223, 343, 579 y **1.855 s** |
| La llamada de 31 min | salida de 3.733 tokens (el `REGLAS.md` de 9,9 KB). Tres intentos de ~10,5 min: 2 cortados por `Broken pipe`, el tercero terminó |

**Por qué tarda 30 minutos en vez de 2** [código de Hermes, `agent/reasoning_timeouts.py` y `chat_completion_helpers.py`]:
Hermes tiene un mínimo fijo de **600 s** de paciencia sin recibir datos para `nemotron-3-ultra` (lo fijó para
cortes de NVIDIA de 60–180 s). Reintenta 3 veces el mismo proveedor antes de pasar al respaldo → 3 × ~10 min.
Un ajuste explícito por proveedor (`providers.<id>.stale_timeout_seconds` / `request_timeout_seconds`) tiene prioridad
sobre ese mínimo y está documentado en el propio `config.yaml`. Hoy no hay ninguno configurado.

**El primer respaldo está roto para el uso real** [medido, 13 nov 11:11:52]: Groq respondió
`413 Request too large … input tokens per minute (ITPM): Limit 7000, Requested 38557`. Hermes envía entre 21.000 y
230.000 tokens por llamada. Una llamada de 10.942 tokens al mismo Groq sí pasó en 0,66 s (auxiliar de compresión).
Conclusión: Groq sirve para tareas auxiliares pequeñas, **no** como respaldo del agente principal. Falla rápido
(inofensivo) pero gasta un intento y no rescata nada.

**El contexto nunca se comprime** [inferencia]: `compression.threshold: 0.50` sobre una ventana de 1.000.000 de tokens
= 500.000. Las sesiones solo crecen: la de Jarvis mediana 134 mil tokens por llamada (historial de 561 mensajes), la de
reposo pasó de 21 mil a 88 mil en 7 llamadas (unos 20 mil fijos son el prompt del sistema y las herramientas).

**Cuota de OpenRouter** [fuente + medido]: sin 10 créditos comprados alguna vez, el límite de modelos `:free` es 50
peticiones/día; con ellos, 1.000/día; siempre 20/min. El día con más uso (10 nov) hubo 355 llamadas → la cuenta no
está en el nivel de 50. Uso máximo ≈ 36 % del tope. [no verificado] el nivel exacto de la cuenta.

## 3. Comparación de proveedores y modelos

Velocidad: solo cuento como medida lo que está en los registros de Hermes. El resto es lo que dice el proveedor.

| Modelo | Proveedor | Gratis real | Límites | Velocidad | Compatibilidad con Hermes | Ventajas | Desventajas |
|---|---|---|---|---|---|---|---|
| **nemotron-3-ultra-550b:free** (actual) | OpenRouter (upstream NVIDIA) | Sí, precio 0/0 [medido en `/models`] | 20/min; 1.000/día con ≥10 créditos comprados; ventana 1 M, salida 65 k | **Medido**: mediana 4,7–8 s; cola larga en salidas largas | Nativa | Gratis, contexto enorme, herramientas, razona | Bloqueos de 10 min; 600 s de paciencia fija; cuota compartida con el respaldo 2 |
| nemotron-3.5-lightning:free (respaldo 2 actual) | OpenRouter | Sí | Los mismos de la cuenta | **Medido**: mediana 8,6 s, p90 62 s | Nativa | Distinto modelo | **Mismo proveedor y cuota**: si OpenRouter cae, caen los dos |
| inkling(-2-small):free | OpenRouter | Sí | Los mismos | **Medido** (versión anterior `inkling:free`): mediana 7,8 s, p90 22 s, máx 222 s | Nativa | Sin colas de más de 4 min en 361 llamadas | Cambia de nombre y estado con frecuencia; ventana 1 M |
| gemma-4-31b-it:free, ling-3.2-flash:free, ernie-5.5-flash:free | OpenRouter | Sí | Los mismos | **No medida** | Nativa (todos con herramientas) | Candidatos a probar; "flash" sugiere rapidez [inferencia] | Sin datos propios; proveedores subyacentes desconocidos |
| **qwen3.8-27b**, gpt-oss-120b/20b | **Groq Free** | Sí (plan Free confirmado en la cuenta) | 30/min, 1.000/día, **8.000 tokens/min**, 200 mil/día | **Medido**: 0,66 s con 10.9 k tokens | Ya configurado (`custom:groq`) | Rapidísimo, retención cero activable | **Inservible para contextos de Hermes** (413 medido) |
| **qwen-3.8-27b**, gpt-oss-120b | **Cerebras** (prueba gratuita) | Sí, "Free Trial" [fuente]; **duración no indicada** | qwen: 300/min, 150 k tokens/min de entrada; gpt-oss: 5/min, 30 k/min | Proveedor: ~1.850 y ~3.000 tokens/s [fuente, no medido] | Como `custom:` (igual que Groq); no es proveedor integrado | Muy rápido; límites holgados | **Ventana gratis de 64 k** (Hermes envía 21–230 k); cuenta nueva; privacidad: sin cuenta de entrenamiento confirmada (fuentes en conflicto) |
| Gemini Flash | Google AI Studio | La página de límites no lista modelos gratis claros [fuente] | No confirmado | **Medido**: 4 llamadas, mediana 6,1 s, una de 183 s | Integrada | Rápido en lo medido | **Descartado en B9**: el nivel gratis puede usar los datos para mejorar productos. Reabrirlo es decisión de Walter |
| nemotron vía NIM directo | NVIDIA build.nvidia.com | Sí, "trial" | ~40/min [comunidad, **no oficial**] | Mismo origen que OpenRouter (log: `upstream=Nvidia`) | Integrada (`nvidia`) | Sin intermediario | Términos de prueba: "pruebas internas, no producción"; cuota no publicada |
| Mistral (plan gratis) | Mistral | Dudoso | Sin página oficial legible (404); terceros se contradicen | No medida | Como `custom:` | — | Un agregador dice que el plan gratis exige aceptar entrenamiento: **descartado hasta verificarlo** |
| Workers AI | Cloudflare | Sí, 10.000 "neuronas"/día, bloquea al agotarse | Muy bajo para contextos de 20 k+ | No medida | Endpoint compatible no confirmado | Cero riesgo de cargos | Sin encaje con este uso |
| GitHub Models | GitHub | **Cerrado** el 30 jul 2026 [fuente] | — | — | — | — | Descartado |
| qwen3.5:4b / 2b local | Ollama (CPU) | Sí | RAM libre 1,8–5 GB | **No medida**; sin GPU, rellenar 20 k tokens en CPU tardará minutos [inferencia] | Ya instalado | Sin red, sin cuota | No sirve para el prompt de Hermes; solo tareas minúsculas |
| Ollama Cloud, Hugging Face, Fireworks, xAI, Z.ai, Kimi | varios | **No evaluados** | — | — | Existen en Hermes | — | Fuera de esta ronda; lo digo para que no se dé por revisado |

## 4. Arquitectura recomendada (propuesta, sin aplicar)

```
Tareas autónomas de Hermes (reposo, planes)
  │
  ├─ PRINCIPAL  nemotron-3-ultra:free · OpenRouter
  │     + paciencia propia: stale_timeout_seconds ≈ 300 s (hoy 600 s fijos; corregido en B13, ver errata)
  │     + esfuerzo de razonamiento bajo en el trabajo de reposo (a probar)
  │
  ├─ SECUNDARIO (otro proveedor, para no compartir cuota ni caídas)
  │     opción A: Cerebras qwen-3.8-27b · requiere cuenta, clave y comprimir el contexto a < 64 k
  │     opción B (sin cuenta nueva): un modelo :free de OpenRouter de otro fabricante,
  │               a elegir tras medirlo: gemma-4-31b / ling-3.2-flash
  │
  ├─ RESPALDO 3  nemotron-3.5-lightning:free (el actual)
  │
  └─ AUXILIARES (títulos, aprobaciones, MCP): Groq qwen3.8-27b, como hoy (prompts pequeños)
       Groq sale de la cadena del agente principal.
```

**Escalado según la tarea ("potente solo cuando haga falta")** [código, `hermes cron edit --model/--provider/--reasoning-effort`]:
cada trabajo programado admite su propio modelo, proveedor y esfuerzo de razonamiento. Propuesta: el reposo corre con el
principal y esfuerzo bajo; una tarea difícil puntual se lanza aparte con un modelo más fuerte. No vi un enrutador
automático por dificultad en Hermes; no recomiendo construirlo todavía.

**ERRATA (13 nov, 20:05) — corregí esta cifra al preparar B13.** Había escrito «solo 3 llamadas superaron 240 s». Era el
subconjunto de salidas largas. Contando todas [medido]: **17 de 1.731 llamadas (1,0 %) duraron más de 240 s**, 10 de ellas
entre 247 y 262 s, y 7 superaron 300 s (318, 343, 385, 404, 579, 606, 1.855). Los registros no permiten saber cuántas
eran sanas pero silenciosas; si lo eran, 240 s las habría cortado y duplicado su tiempo. Por eso B13 propone **300 s**
(el escalón que Hermes ya usa para contextos de más de 100.000 tokens) y no 240. Detalle en `docs/B13-motor-ia-propuesta.md`.

**Reducción de contexto** (siempre por configuración, sin código):
1. Bajar `compression.threshold` para que comprima mucho antes de los 500 mil tokens (valor concreto a decidir tras probar).
2. Reducir las herramientas cargadas en el trabajo de reposo (hoy ~20 mil tokens fijos; el trabajo tiene el campo
   `enabled_toolsets` vacío = todas). [no verificado] cómo cambiarlo desde la línea de comandos.
3. Para cualquier modelo de ventana de 64 k (Cerebras) esto no es opcional.
4. La sesión de Jarvis (134 mil por llamada) es de Jarvis: se señala, no se toca.

## 5. Qué no sé y cómo se resolvería (sin tocar producción)

| Duda | Cómo se cierra |
|---|---|
| Velocidad real de gemma/ling/ernie y Cerebras | Banco de pruebas en el sandbox con el mismo prompt de 20 k tokens, 20 repeticiones por modelo, sin tocar el Hermes real. Exige usar claves: necesita su sí |
| Si Cerebras sigue gratis pasado cierto tiempo | Mirar la consola al crear la cuenta (la documentación solo dice "Free Trial") |
| Privacidad de Cerebras y de los modelos `:free` | La política dice no retener entradas/salidas; fuentes en conflicto sobre entrenamiento. Mismo ajuste de cuenta que ya tiene pendiente en OpenRouter |
| Si el corte por silencio daña respuestas sanas | Probarlo en el sandbox con las 17 llamadas de más de 240 s del historial |

## 6. Decisiones que le tocan a Walter

1. ¿Autoriza preparar (no aplicar) el cambio de configuración: paciencia de 300 s (corregida), orden del respaldo, umbral de compresión?
2. Secundario: ¿opción A (Cerebras, cuenta nueva con la clave en `.env` por usted) o B (solo OpenRouter, sin cuenta nueva)?
3. ¿Autoriza el banco de pruebas en el sandbox (usa claves de prueba, costo cero, no toca producción)?
4. Gemini sigue descartado por privacidad salvo que usted diga lo contrario.

## Fuentes

- Registros locales: `~/.hermes/logs/agent.log*`, `errors.log`, `presencia.log`; código: `agent/reasoning_timeouts.py`, `agent/chat_completion_helpers.py`.
- [OpenRouter, límites](https://openrouter.ai/docs/api/reference/limits) · [API pública de modelos](https://openrouter.ai/api/v1/models)
- [Groq, límites](https://console.groq.com/docs/rate-limits) · [Groq, tus datos](https://console.groq.com/docs/your-data)
- [Cerebras, límites](https://inference-docs.cerebras.ai/support/rate-limits) · [Cerebras, modelos](https://inference-docs.cerebras.ai/models/overview) · [política de privacidad](https://cloud.cerebras.ai/privacy)
- [Google AI Studio, límites](https://aistudio.google.com/docs/rate-limits)
- [GitHub Models retirado](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models)
- [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/)
- NVIDIA build: foros de desarrolladores de NVIDIA y artículos de terceros (cifra de 40/min **no oficial**).
- Mistral: solo agregadores de terceros; la página oficial dio 404.
