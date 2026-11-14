# Hermes / Jarvis — Auditoría estratégica de proveedores y arquitectura

Fecha: 13 nov 2026 · **ESTADO: informe y propuesta. Nada aplicado, ningún servicio reiniciado, ninguna llamada a modelos, ninguna clave leída o impresa, ninguna descarga.**
Fuentes: registros de Hermes, una **copia** de su base de sesiones (solo conteos, sin leer texto), el código de Hermes y de Jarvis (solo lectura), documentación oficial de proveedores, y los informes B13 ya existentes.

Etiquetas: **[C]** comprobado (medido en registros, copia de la base, código o documentación oficial) · **[I]** inferido · **[P]** pendiente de verificar (y qué haría falta).

## 0. Correcciones a mis informes anteriores (las encontré al cruzar la evidencia)

| # | Lo que dije | Lo que es |
|---|---|---|
| 1 | «Una llamada de 10.942 tokens a Groq sí pasó en 0,66 s» (Fase 4) | **Falsa.** Esa llamada también falló: `failure_class=summary_generation_failed`, error 413. La única llamada de resumen que Groq completó tenía 2.145 tokens y tardó 3,2 s [C]. **No hay ninguna medición válida de la velocidad de Groq con Hermes** |
| 2 | «Peor caso antes del respaldo 30 → 10 min» (B13) | **Sin sustento** (ver §7): faltaba el bucle interno de 3 intentos de flujo |
| 3 | `abort_on_summary_failure`: «peor caso = como hoy» | **Sin sustento**: con fallos sostenidos el código documenta un reinicio total de sesión diferido |
| 4 | «`free_only` cierra la única vía de pago» | Solo cierra el carril de OpenRouter de los auxiliares; hoy ese carril ya era gratuito |

## 1. Diagnóstico: causas reales, y de quién son

| Problema | Causa | ¿De quién? | Evidencia |
|---|---|---|---|
| Respuesta normal lenta | Nemotron Ultra es un modelo razonador de 550 B | Proveedor/modelo | Mediana 6,5 s, p90 24 s, 1.761 llamadas [C]. **No es el problema**: el 99 % de las llamadas es razonable |
| **Bloqueo de 31 min (13 nov)** | Un flujo se queda mudo; la conexión muere sin error | Proveedor (origen NVIDIA) **amplificado por Hermes** | 3 intentos de ~10,5 min [C]; Hermes fija un mínimo de **600 s** de silencio para este modelo y reintenta 3 veces el flujo [C código] |
| «Reintentos prolongados» | Hay **dos bucles multiplicados**: 3 intentos de flujo (`HERMES_STREAM_RETRIES`, solo variable de entorno) × reintentos exteriores; el respaldo se activa tras el 2.º fallo exterior | **Hermes** | `chat_completion_helpers.py:3740`, `turn_recovery.py` ~1894 [C código]. Peor caso hoy ≈ 6 esperas de silencio ≈ 60 min [I] |
| **Jarvis espera sin límite** | Jarvis vigila silencios con `read=180 s`, pero el servidor de Hermes manda un latido `: keepalive` **cada 10 s**; el temporizador nunca salta. Jarvis no tiene plazo total y su respaldo local solo actúa ante una excepción | **Jarvis** (arquitectura) | `hermes_runs.py:26`, `api_server.py:236`, `jarvis_voz.py:445-456` [C código]. No observado en vivo [P] |
| Fallos de proveedor | Disponibilidad del modelo principal 96,4 % en el último día; Lightning 99,8 %; sin garantía de servicio | Proveedor (nivel gratuito) | API pública de OpenRouter; FAQ oficial: los modelos gratis «no suelen ser aptos para producción» y no prometen disponibilidad [C] |
| **Pérdida de contexto (507/583 mensajes, 13 nov 11:11)** | Hermes **cayó a Groq** (ventana 131 k) con una sesión de 265 k; compactó a la fuerza; el resumen con Groq falló (413) y aplicó el resumen determinista | **Elección de respaldo + diseño de Hermes** | Telemetría: `main_provider=custom:groq`, `main_context_limit=131072`, `context_overflow`, `deterministic_fallback` [C] |
| Contexto enorme | Jarvis usa **una sola sesión eterna** (869 llamadas, 134 k tokens de entrada de media, máx. 310 k) y la compresión (0,5 × 1 M = 500 k) nunca actúa | **Hermes + Jarvis** | Registros [C] |
| Consumo de tokens | El prompt fijo de Hermes pesa ~16–22 k por llamada (p5) más el historial; Jarvis genera el 66 % de la entrada total (117 M de 178 M); el 95 % se sirve de caché | **Hermes/Jarvis** | Registros [C] |
| Riesgo de pago | Claves de DeepSeek y Gemini en `.env`, cuenta de OpenRouter con crédito comprado alguna vez, carriles automáticos de Hermes | **Hermes (defaults) + cuenta** | Código y registros; >50 peticiones/día con éxito implica cuenta con ≥10 créditos comprados [I] |
| Compresión y recuperación | Resumen heredado del modelo razonador; tiempos de higiene del gateway de 30 s; sin «deshacer»; los mensajes compactados quedan en la base (520/520 indexados) | **Hermes** | Código y copia de la base [C] |

**Conclusión del diagnóstico:** la mayor parte del dolor **no es del proveedor**. El proveedor aporta un fallo raro (1 incidente en 1.761 llamadas) y no ofrece garantías; Hermes lo convierte en 30–60 min por su paciencia fija y sus reintentos multiplicados; y Jarvis no pone un plazo. Cambiar de proveedor **no** arregla eso.

## 2. Comparación técnica de proveedores (verificada, no por la etiqueta `:free`)

Demanda real a satisfacer [C]: picos de **15 peticiones/min**, máximo **574/día**, prompts de **16–22 k** (p5) a **310 k** tokens; solo el 0–1 % de las llamadas cabe en 7 k tokens, el 32–82 % en 64 k y el 49–100 % en 131 k.

| Opción | ¿Gratis de verdad? | Límites | Ventana | Velocidad | Disponibilidad | Encaja con la demanda de Hermes |
|---|---|---|---|---|---|---|
| **OpenRouter `:free`** (Ultra, Lightning, otros) | Sí por precio 0 [C]. **Condiciones reales** [C, FAQ oficial]: 20 peticiones/min; **50/día** si nunca se compraron créditos, **1.000/día** con ≥10 comprados; sin promesa de disponibilidad; puede dar errores con saldo negativo; si se activa el ajuste de «no entrenar», **no enruta a proveedores que registran**, lo que puede dejar sin proveedor a modelos gratis [I] | Ver izquierda | **1 M** | Medida: mediana 6,5 s (Ultra), 9,6 s (Lightning) | Ultra 96,4 % · Lightning 99,8 % (último día) | **Sí**: único gratuito que admite 20–310 k tokens, herramientas y razonamiento. Margen: 15/20 por minuto, 574/1.000 por día |
| **Groq Free** | Sí en su plan Free, sin método de pago (confirmado en la cuenta) | 30/min, 1.000/día, **7–8 k tokens/min de entrada**, 200 k/día | 131 k | Sin medición válida (§0); rápido por hardware [P] | Sin datos | **No** para Hermes (0–1 % de las llamadas). **Sí** para turnos pequeños y auxiliares |
| **Cerebras (prueba gratuita)** | «Free Trial»: **duración no indicada** [C]; cuenta nueva | qwen-3.8-27b: 300/min, 150 k tokens/min sin caché; gpt-oss-120b: 5/min | **64 k** gratis | ~1.850 tok/s (dice el proveedor) [P] | Sin datos | Parcial: cabría el 76–82 % de las llamadas de cron/otros y solo el 32 % de las de Jarvis. Privacidad: política dice no retener entradas/salidas; fuentes se contradicen sobre entrenamiento [P] |
| NVIDIA NIM directo | «Prueba»; cifra de 40/min **no oficial**; términos de prueba «uso interno, no producción» [C] | ~40/min [P] | modelos propios | Mismo origen que el principal | = | Quita el intermediario pero no el riesgo de NVIDIA; riesgo de términos |
| Google AI Studio | Nivel gratis **entrena con los datos** (B9) [C] | página de límites ilegible | — | 3 llamadas medidas, mediana 6 s | — | **Excluido** por privacidad |
| Mistral | Dudoso; oficial dio 404; terceros se contradicen y uno dice que exige aceptar entrenamiento | — | — | — | — | Excluido hasta verificar |
| Z.ai GLM Flash | Sin cifras oficiales; concurrencia 1 según agregadores; retirada anunciada sin confirmar | 1 a la vez [P] | — | — | — | Excluido: no hay garantía de continuidad |
| Ollama Cloud | Pasó a cobro por token el 31 ago 2026 (agregadores), 1 concurrente en gratis | — | — | — | — | **Excluido**: riesgo de cargo |
| Ollama local (CPU) | Sí | RAM 11 GB | 4 k–32 k | Prompt de 20 k en CPU tardaría minutos [I] | Local | Solo para Jarvis simple (ya existe) |
| GitHub Models | **Cerrado** 30 jul 2026 [C] | — | — | — | — | Descartado |
| Cloudflare Workers AI | 10.000 neuronas/día, bloquea al agotar [C] | muy bajo | — | — | — | Descartado |

**Ventajas reales de OpenRouter:** único con ventana de 1 M; muchos modelos gratis de **fabricantes distintos** (en el catálogo público hoy: 17 con precio 0, entre ellos `ling-3.2-flash`, `inkling-2-small`, `particle-1`, `ernie-5.5-flash`, `gemma-4`) → permite diversificar origen sin cambiar de proveedor [C]; ya funciona; Hermes lo soporta de forma nativa. **Desventajas reales:** sin SLA; cuota compartida (un solo punto de fallo); el modelo principal y Lightning comparten origen NVIDIA; catálogo gratuito inestable (`inkling:free` dejó de ser gratis el 4 nov); depende de la cuenta (50 frente a 1.000/día).

**Por qué Groq no sirve de respaldo del principal** [C]: 413 reales; solo el 0–1 % de las llamadas cabe en 7 k; **y además es contraproducente**: al caer a una ventana de 131 k con una sesión de 265 k, forzó la compactación destructiva del 13 nov. **El mismo razonamiento descarta a Cerebras (64 k) como respaldo automático de Jarvis.**

## 3. Arquitectura recomendada

Principio rector (nuevo, derivado de la evidencia): **la ventana más pequeña de la cadena de respaldo debe ser mayor que la sesión viva**; si no, la conmutación destruye contexto. Por eso los respaldos del agente son **solo de 1 M** y los proveedores rápidos de ventana pequeña van **por un carril aparte**, no como respaldo.

```
                        ┌─ Carril A (agente con herramientas, cron, contexto largo) ───────────────┐
 Jarvis ── plazo total ─┤  OpenRouter :free  Nemotron Ultra (1 M)                                  │
 (nuevo)   + stop       │    → respaldo 1: Nemotron Lightning (1 M, 99,8 %)                         │
                        │    → respaldo 2: un modelo 1 M de otro fabricante (tras medirlo)          │
                        ├─ Carril B (turnos simples de voz, ~51 % de los turnos, sin herramientas) ─┤
                        │  Groq Free directo desde Jarvis, prompt pequeño propio, respaldo: Ollama  │
                        ├─ Carril C (auxiliares) ─ Groq (aprobación, títulos, MCP) como hoy ────────┘
                        └─ Guardia de costo: clave dedicada con límite $0 + free_only + validador
```

- **Carril A [C+I]:** es lo único que cumple 20–310 k tokens, herramientas y costo cero.
- **Carril B [I, requiere diseño y prueba]:** el 51 % de los turnos guardados de Jarvis no usan herramientas (68 de 131) [C], pero hoy pagan el prompt fijo de ~20 k y 134 k de historial. Un turno simple por Groq (prompt de 1–3 k) cabe en 7 k/min a ~2 turnos/min y en 200 k tokens/día (~100 turnos) [I]. Gana latencia, independencia y reduce el 66 % de tokens que genera Jarvis. **Riesgo:** dos memorias que pueden divergir; habría que definir un resumen compartido. Por eso va en una etapa tardía.
- **Cerebras:** no lo recomiendo ahora (cuenta nueva, prueba de duración desconocida, privacidad por verificar). Es el segundo candidato del carril B si Groq se queda corto.

## 4. Distribución de modelos por tarea

| Tarea | Modelo / proveedor | Justificación | Estado |
|---|---|---|---|
| Agente con herramientas, órdenes de Jarvis | Nemotron Ultra · OpenRouter | Único que cabe; mediana 6,5 s | [C] |
| Cron de fondo (reposo, planes) | Igual, con paciencia propia | Toleran reintentos; el 76–82 % cabe en 64 k pero no hay motivo para cambiar | [C] |
| Respaldo 1 | Nemotron Lightning · OpenRouter | 81 llamadas correctas, 99,8 % | [C] |
| Respaldo 2 | Un modelo de 1 M de otro fabricante (`ling-3.2-flash`, `inkling-2-small`, `particle-1`…) | Independencia de NVIDIA | **[P]** velocidad y estabilidad sin medir; exige un banco con cuota |
| Turnos simples de voz | Groq directo desde Jarvis (opcional) | Prompt pequeño, 30/min | **[P]** diseño de memoria |
| Aprobación, títulos, MCP | Groq, como hoy | Prompts pequeños | [C] |
| Resumen de compresión | Hoy hereda el principal; alternativa a estudiar | Ver §8 | **[P]** |
| Visión | Sin ruta hoy (herramientas desactivadas) | Ver §6 | [C] |

## 5. Estrategia de respaldo ante fallos

1. **Modelo → modelo, mismo proveedor, ventana ≥ sesión** (Lightning, luego otro fabricante de 1 M). [C la mecánica: el 29 oct se activó y funcionó]
2. **Plazo total en Jarvis:** si no llegan eventos de trabajo del modelo (herramientas, texto) en N segundos —distintos del latido— Jarvis envía `stop` y pasa al carril de respaldo; si no, responde con su modelo local. [I; hoy no existe]
3. **No depender de un solo origen:** el respaldo 2 debe ser de otro fabricante (hoy ambos son NVIDIA). [P]
4. **Fallo del proveedor entero** (cuota o caída de OpenRouter): Jarvis cae a Ollama local para lo simple y avisa por voz que las tareas con herramientas esperan. [I]
5. **Nunca** poner en la cadena un proveedor de ventana menor que la sesión (Groq, Cerebras).

## 6. Protección verificable contra costos accidentales

Hoy las protecciones **dependen de la configuración de Hermes**; ninguna vive en el proveedor. Propuesta de defensa en capas, de la más fuerte a la más débil:

| Capa | Qué hace | Estado |
|---|---|---|
| **1. Clave de OpenRouter dedicada con límite de crédito de $0** | La enforza **OpenRouter**, no Hermes: al agotarse, las peticiones fallan con 402 `openrouter_key_limit` [C, doc oficial]. **No está documentado si una clave con límite 0 sigue sirviendo modelos `:free`** | **[P]** prueba de una sola petición gratuita con la clave nueva (la hace Walter) |
| 2. Verificación sin llamar a modelos | `GET /api/v1/key` devuelve `usage`, `limit`, `limit_remaining` y `free_model_daily_requests` [C, doc] → **evidencia directa del gasto real de esa clave** | [P] la ejecuta Walter |
| 3. `auxiliary.free_only: true` + `openrouter_model` `:free` | Cierra el carril de reemplazo de OpenRouter | [C código] |
| 4. `model.provider` explícito | Cierra la cadena automática (Nous, DeepSeek, Gemini); el validador da FALLO si pasa a `auto` | [C] |
| 5. Validador v2.3 sobre cada sesión | Detecta rutas fuera de la lista blanca | [C] |
| 6. Retirar claves no usadas (`DEEPSEEK_API_KEY`, claves Gemini/Google) | Elimina el único camino real a un modelo de pago si algo se desconfigura | **Decisión de Walter**; no las toco |
| 7. Fijar `auxiliary.vision` a una ruta gratuita explícita | La ruta de visión salta la barrera 4 y llega a Nous Portal y DeepInfra (`auxiliary_client.py:5653`); hoy está cerrada porque las herramientas de visión están desactivadas y no hay credencial | [C hoy cerrada] [P] decidir |

**Costo real vs estimado:** Hermes estima 0,105 USD (sesión de Jarvis, modelo gratis) y 0,020 USD (una de Gemini); el costo real registrado por Hermes es 0 o vacío. **Eso no confirma el gasto real.** Lo confirman: el panel de OpenRouter (`openrouter.ai/activity` y saldo) y el campo `usage` de la capa 2. **Hasta entonces el costo cero está «no demostrado».**

## 7. Reducir latencia y reintentos

| Palanca | Efecto | Estado |
|---|---|---|
| `providers.openrouter.stale_timeout_seconds` (B13 H2) | Cada espera pasa de 600 s a 300 s (o menos) | [C clave] [P] valor óptimo: 17 llamadas de 1.761 duran >240 s y solo hay 2 cortes por silencio en los registros, así que casi todas son **sanas**; el valor se afina midiendo el primer token |
| `HERMES_STREAM_RETRIES=1` (variable de entorno del servicio) | Quita el multiplicador interno ×3 → ×2 (o ×1 con 0) | [C código] **requiere autorización** (toca el servicio) |
| `agent.api_max_retries` (B13 H4) | **Sin efecto demostrado** en el camino de bloqueo: el respaldo se activa con un 2 fijo ante fallos de transporte | [C código] → **eliminar** |
| Plazo total en Jarvis | Acota lo que oye Walter, sea cual sea el proveedor | [I] código de Jarvis; **requiere autorización** |
| Reducir contexto enviado | Poco efecto en latencia (mediana 4,7 → 7,7 s entre <30 k y >100 k; caché 95 %) | [C] |

Peor caso resultante, **con las tres primeras palancas** (stale 300, flujo ×2, 2 intentos exteriores): ≈ 4 × 300 s = 20 min [I]; con plazo en Jarvis, lo que oye Walter queda acotado (p. ej. 2–3 min) [I].

## 8. Estrategia segura para conservar el contexto

1. **Nunca conmutar a una ventana menor que la sesión** (§5). Esto elimina la causa directa de la pérdida del 13 nov [C].
2. **No activar H3 todavía.** Antes: pruebas aisladas del resumen (§10 etapa 6). Razones: calidad no medida; con `abort_on_summary_failure` el código documenta reinicio total diferido ante fallos sostenidos [C código]; la higiene del gateway espera solo 30 s sin progreso [C código]; sin «deshacer» automático [C].
3. **Rotación controlada de la sesión de Jarvis** [I, propuesta]: en vez de depender de la compactación automática, Jarvis abre una sesión nueva de Hermes al pasar de X tokens, con un resumen propio revisable; la sesión vieja queda intacta en la base. Es reversible y no depende de la calidad del resumen de un modelo razonador.
4. Lo ya compactado **no se pierde**: 520/520 mensajes conservan texto y están indexados para búsqueda [C]; recuperarlos al contexto vivo no es automático [C].
5. El prompt del sistema (identidad, SOUL) y la memoria de Hermes están siempre protegidos [C código].

## 9. Qué haría con B13

| Pieza | Decisión | Por qué |
|---|---|---|
| H1 (Groq fuera del respaldo) | **Conservar** y mejorar | Justificación reforzada: evita el 413 **y la compactación destructiva**; luego añadir respaldo 2 de otro fabricante |
| H2 (stale 300 s) | **Conservar**, valor a afinar | Clave válida; el efecto es una mitad, no un tercio |
| H4 (`api_max_retries: 2`) | **Eliminar** | Sin efecto demostrado |
| H5 (`free_only` + auxiliares) | **Conservar** | Garantía y tiempos de resumen coherentes; añadir fijar la visión |
| H3 (compresión) | **Aplazar y rediseñar** | §8 |
| Validador v2.3 | **Conservar**; v2.4 menor (null, rango, bool) | Cubre las 19 tareas de Hermes |
| `.gitignore` de `respaldos/B13/` | **Añadir** antes de aplicar | Evita subir una copia del config |
| Nuevo: clave OpenRouter con límite $0 | **Añadir** (acción de Walter) | Única protección que no depende de Hermes |
| Nuevo: plazo total y `stop` en Jarvis | **Añadir** (código) | Causa de que Jarvis espere 30 min |
| Nuevo: `HERMES_STREAM_RETRIES` | **Considerar** | Quita el multiplicador interno |

## 10. Plan por etapas

| Etapa | Qué | Requiere | Reversión |
|---|---|---|---|
| 0 | Walter: `GET /key` y panel de OpenRouter; decidir sobre `DEEPSEEK_API_KEY`; B12 (reloj) | Walter | — |
| 1 | Validador v2.3 (`b10.sh`) | Autorización | `b10.sh --revertir` |
| 2 | Clave dedicada de OpenRouter con límite $0 y **una** petición gratuita de prueba | Walter (cuenta) | Volver a la clave anterior en `.env` |
| 3 | B13 mínimo: H1, H2, H5 (sin H3 ni H4) | Autorización + reinicio por Walter | `b13.sh --revertir` + `aceptar_config.py` |
| 4 | Jarvis: plazo total + `stop` + respaldo local | Autorización (toca Jarvis) y prueba aislada | Restaurar `jarvis_voz.py` desde respaldo |
| 5 | `HERMES_STREAM_RETRIES` en el servicio | Autorización (toca el servicio) | Quitar la línea y reiniciar |
| 6 | Banco aislado: resumen de 200 k (primer token, duración, calidad), fallo inducido, y velocidad de 3–4 modelos de 1 M de otros fabricantes | Autorización, red y cuota gratuita (Nivel 2) | Descartable |
| 7 | Según etapa 6: respaldo 2, H3 rediseñado, rotación de sesión y carril B de Groq | Autorización por pieza | Por pieza |

## 11. Riesgos y reversión

| Riesgo | Mitigación | Reversión |
|---|---|---|
| Clave con límite $0 deja sin servicio a los `:free` [P] | Probar con una sola petición y conservar la clave anterior | Reponer la clave anterior |
| Un 2.º respaldo de otro fabricante resulta lento o inestable | Medirlo antes de ponerlo | Quitarlo de la cadena |
| Plazo de Jarvis corta una respuesta lenta pero sana | Distinguir eventos de trabajo de latidos; plazo generoso al inicio | Restaurar la copia de Jarvis |
| Carril B crea dos memorias divergentes | Etapa tardía, con resumen compartido y prueba | Desactivar el carril |
| Activar el ajuste de «no entrenar» de OpenRouter deja sin proveedor a modelos gratis [I] | Probar con una petición tras activarlo | Desactivar el ajuste |
| La cuenta de OpenRouter está en el nivel de 50/día [P] | `free_model_daily_requests` de `GET /key` | — |

## 12. Comandos (no ejecutados)

```bash
# Etapa 0 — lo ejecuta Walter; no imprime la clave. Evidencia del gasto real y de la cuota gratuita.
KEY=$(grep '^OPENROUTER_API_KEY=' ~/.hermes/.env | cut -d= -f2-)
curl -s https://openrouter.ai/api/v1/key -H "Authorization: Bearer $KEY" | python3 -m json.tool
```
```bash
# Etapa 1
FABLE_B10_OK=1 bash ~/fable/propuestas/B10/b10.sh --aplicar
# Etapa 3 (tras corregir el parche: quitar H4 y H3)
FABLE_B13_OK=1 B13_OMITIR="H3 H4" bash ~/fable/propuestas/B13/b13.sh --aplicar
systemctl --user restart hermes-gateway      # Walter, con Hermes ocioso
python3 ~/fable/propuestas/comun/aceptar_config.py
# Etapa 5 (solo con autorización)
systemctl --user edit hermes-gateway         # añadir: [Service]  Environment=HERMES_STREAM_RETRIES=1
```

**Qué comprobaciones no hice y por qué:** velocidad real de Groq y de otros modelos (exige llamadas), calidad del resumen (exige llamadas y un entorno aislado con red), si una clave con límite $0 sirve modelos gratis (exige una petición), y cualquier cosa sobre la cuenta de OpenRouter (exige su panel).

**Detenido. No tengo autorización para aplicar cambios.**
