# B13 — Auditoría de seguridad previa a la instalación

> **ERRATA (14 nov 2026).** R5 y §7 decían que con `abort_on_summary_failure` el peor caso era «como hoy». No se sostiene: con fallos sostenidos el código de Hermes documenta un reinicio total de sesión diferido. H3 sigue aplazado. H4 se eliminó. Vigente: `docs/ESTADO-Y-RUTA.md`.


Fecha: 13 nov 2026 · **ESTADO: auditoría terminada. Nada aplicado, nada reiniciado; cron, presencia, Jarvis y Hermes sin tocar.**
Método: lectura del código de Hermes (solo lectura), registros reales, una **copia** de la base de sesiones y copias del config, del validador y del
estado del auditor. Etiquetas: **[medido]** en registros o en la copia de la base · **[código]** leído en el código de Hermes ·
**[probado]** ejecutado sobre una copia · **[inferencia]** · **[no verificado]**.

## 0. Antes que nada: un efecto secundario que causé

Al intentar simular los auxiliares con el código de Hermes, comprobé que **ejecutar el Python de Hermes con un `HERMES_HOME` nuevo hace que su lanzador
prepare un entorno aislado: descarga e instala dependencias con `uv` (~290–400 MB por ejecución, con red)**. Es la trampa ya anotada en memoria; no
la tuve presente. Qué pasó y cómo quedó:

| Hecho | Estado |
|---|---|
| Se crearon 34 directorios temporales, **11 GB**, todos dentro de mi carpeta temporal de sesión | **Borrados** (solo los míos; comprobé que ninguno estaba fuera) |
| Producción | **Sin cambios**: `config.yaml`, validador, `presencia.py`, `auditor.py` y `auditor_state.json` conservan su suma de control (5 de 5, comprobado varias veces); `tools/facts.json` sigue con fecha del 12 nov |
| Ficheros de `~/.hermes` con fecha nueva (cachés, `kanban.db-wal`, `.leases`, `gateway_state.json`) | Los escribe el gateway en marcha cada pocos minutos; **no puedo probar que ninguno fuera mío**, pero ninguno es de configuración |
| Mis afirmaciones anteriores de «sin red» para las 4 pruebas «con el código real de Hermes» de B13 | **Eran inexactas**: esas pruebas también preparaban un entorno con descargas. Ahora están **desactivadas por defecto** (`B13_PRUEBAS_HERMES=1` para activarlas) |

Desde ahí, el resto de la auditoría se hizo **sin ejecutar Hermes**: lectura de código, `ast`, `sqlite3` sobre una copia y los scripts del validador.

## 1. Veredicto por punto

| # | Pregunta | Veredicto |
|---|---|---|
| 1 | ¿`free_only` impide todo consumo de pago, también en auxiliares y respaldos? | **SÍ, con matices**: es una garantía útil, pero no es la única barrera ni la que hoy cierra la vía |
| 2 | ¿El validador v2.3 es compatible con todas las tareas y configuraciones de Hermes? | **NO tal como estaba; CORREGIDO**: le faltaban 11 tareas auxiliares de esta versión |
| 3 | ¿200.000 tokens pierde memoria, instrucciones o continuidad de Jarvis? | **Instrucciones y memoria, NO. Continuidad, PARCIALMENTE, y con un modo de fallo grave que ya ocurrió → CORREGIDO con `abort_on_summary_failure`, y recomiendo aplazar este bloque** |
| 4 | ¿Se puede recuperar o revertir la compresión? | **Los datos sí; deshacerla en el contexto vivo, no automáticamente** |
| 5 | ¿Lightning sirve como respaldo? | **SÍ**, con la salvedad de que no es independiente del principal |
| 6 | ¿Respaldo y reversión comprobables en los dos cambios de producción? | **SÍ, probados sobre copias, exactos** |

## 2. Punto 1 — Costo cero: todas las vías

| Vía | ¿Puede ser de pago hoy? | Barrera | Fuente |
|---|---|---|---|
| Modelo principal | No | slug `:free`; el validador lo evalúa | [código] [medido: en los registros no hay ninguna llamada del agente a un modelo que no sea `:free`; las únicas de otro proveedor fueron 3 a Gemini, ya retirado por B9] |
| Respaldo del agente principal | No | solo Lightning `:free`; el validador evalúa cada entrada | [probado] |
| Auxiliares con proveedor explícito (Groq: aprobaciones, títulos, MCP) | No | plan Free de Groq sin método de pago (confirmado en su cuenta el 13 nov) | [memoria] |
| Auxiliares «auto» (compresión, visión…) | No | heredan el modelo principal `:free` | [código] |
| **Auxiliar → carril de reemplazo en OpenRouter** | **No hoy**: el modelo por defecto de **esta** versión ya es `:free` (`auxiliary_client.py:958`, con comentario «MUST stay a :free SKU»). La documentación del propio config dice lo contrario | `free_only: true` lo garantiza también tras una actualización | [código] |
| **Cadena automática (Nous → DeepSeek → Gemini…)** | **Cerrada solo mientras `model.provider` sea explícito** (hoy `"openrouter"`). Tres puntos del código la rechazan salvo `auto` o vacío (`_discovery_chain_allowed`) | `free_only` **no** la cubre; la cubre esa condición y el validador, que da **FALLO si `model.provider` es `auto` o está vacío** | [código] [probado] |
| Subagentes | heredan el principal | validador | [código] |
| Trabajos cron | 8 de 8 sin modelo propio | validador lee `jobs.json` | [probado] |
| Visión | **sin ruta**: 4 errores «No LLM provider configured for task=vision» en los registros | no cambia con B13. Existe `nvidia/nemotron-3.5-super-vl:free` (imagen y vídeo, precio 0) si se quiere visión gratis | [medido] |

**Hallazgos**
- **R1 (media) — Claves de pago alcanzables en `.env`:** hay `DEEPSEEK_API_KEY`, `GEMINI_API_KEY` y `GOOGLE_API_KEY` (y dos credenciales Gemini en el conjunto de credenciales). Nada las usa hoy, pero son el único camino real a un modelo de pago si alguien pone `model.provider: auto`. Recomiendo que **usted** retire `DEEPSEEK_API_KEY` (la regla del propio reposo es «nunca DeepSeek»). Yo no toco claves.
- **R2 (media) — La cifra de costo de Hermes no es cero:** su contabilidad interna asigna **0,105 USD estimados** a la sesión larga de Jarvis (modelo `:free`, estado `unknown`, fuente `provider_models_api`) y **0,020 USD** a una sesión Gemini del 30 oct (ya retirada). El costo **real** registrado es 0 o vacío en las 79 sesiones. Lo más probable es un precio heredado de un modelo anterior; **no puedo confirmarlo**. La autoridad es el panel de OpenRouter: `openrouter.ai/activity` y su saldo. **Le pido que lo mire antes de dar B13 por cerrado.**
- **R3 (baja):** `free_only` confía en el nombre (`:free`). Si OpenRouter convirtiera un `:free` en de pago, la petición falla con 404 (como pasó con `inkling:free` el 4 nov), no cobra.
- El único aviso histórico de «vía de pago» (15 oct) terminó en **404, sin cargo**.

## 3. Punto 2 — Validador v2.3

- **R4 (media, corregido):** Hermes trae **11 tareas auxiliares** que el validador no conocía: `curator`, `goal_judge`, `kanban_decomposer`, `memory_query_rewrite`, `moa_aggregator`, `moa_reference`, `monitor`, `profile_describer`, `skills_hub`, `triage_specifier`, `voice_chat`. Hoy el config no las usa, pero con una de ellas el v2.2 y el primer v2.3 daban un **FALLO falso** en cada sesión. Añadidas, y la prueba ahora lee los valores por defecto de Hermes con `ast` y **falla si Hermes añade otra** (señal para revisar, no error en producción).
- **[probado]** 44 / 44 pruebas, con el Python del sistema y con el Python base de Hermes (el de los cron). Config real y config parcheada, con la lista real de 8 trabajos cron y ambos intérpretes: 0 fallos, código 0. Una tarea nueva con modelo de pago, un `free_only` con tipo erróneo y `model.provider: auto` **sí** dan FALLO.
- El validador **instalado hoy es el v2.2**: da FALLO falso con `free_only`. Por eso B13 se niega a aplicarse sin el v2.3 ya instalado [probado].

## 4. Puntos 3 y 4 — Compresión a 200.000

**Qué se conserva** [código]: el prompt del sistema (incluye SOUL, la identidad y las instrucciones) está siempre protegido y se reconstruye; se mantienen los 3 primeros mensajes; los mensajes del usuario del tramo comprimido se copian **literalmente** (más nuevos primero); la cola reciente se conserva (10–25 mil tokens); lo demás pasa a un resumen con Objetivo, Preferencias, Acciones hechas, Estado activo, Bloqueos y Decisiones. La memoria de Hermes (`MEMORY.md`, `USER.md`) va en el prompt del sistema; la memoria propia de Jarvis (`~/.openjarvis/memory.db`) está fuera del contexto de Hermes [inferencia razonable].

**Qué se pierde** (continuidad): el detalle del tramo intermedio. El resumen lo escribe Nemotron Ultra; **su calidad con 200 mil tokens no está medida** [no verificado].

**R5 (ALTA, corregido) — el modo de fallo ya ocurrió.** Si el resumen falla, Hermes usa un resumen **determinista** cuyo texto dice «Estado activo: desconocido», «Decisiones clave: ninguna recuperable» [código]. El 13 nov a las 11:11 descartó 507 de 583 mensajes de Jarvis así [medido]. **Corrección: `compression.abort_on_summary_failure: true`** (opción oficial de Hermes): si el resumen falla, no se recorta nada y la sesión queda como está. Coste: no se vuelve a compactar hasta `/compress` o `/new`; peor caso = como hoy (hoy nunca compacta).

**R6 (media, corregido) — tiempo del resumen.** El resumen puede llegar a 10.000 tokens de salida; Nemotron genera **20–51 tokens/s** [medido] = 200–500 s. Los 300 s que había propuesto los habría cortado. **Corrección: `auxiliary.compression.timeout: 600`**.

**Recuperación (punto 4)** [medido, en una copia de la base de sesiones]:
- Los mensajes compactados **no se borran**: quedan marcados (`compacted = 1`, `active = 0`). Hay 520: **327 conservan su texto** y los 193 «vacíos» son turnos de herramientas (202 conservan sus llamadas). Los **520 están en el índice de búsqueda**, así que `session_search` puede encontrarlos.
- Revertir la **configuración** (quitar `threshold_tokens`) detiene futuras compactaciones; **no restaura** el contexto vivo de una sesión ya compactada. No hay un «deshacer compresión» automático; hay `/undo` (retrocede turnos de usuario) y `/compress --preview` (muestra qué haría) [código], pero **no verifiqué** que `/undo` restaure lo compactado, y Jarvis no usa comandos con barra.
- Conclusión: **datos recuperables, contexto no revertible automáticamente.** Es la razón principal para **aplazar este bloque** (§7).

## 5. Punto 5 — Nemotron Lightning como respaldo

| Hecho | Dato |
|---|---|
| Llamadas exitosas registradas | **81** en 7 días; 4 intentos fallidos, todos `APIConnectionError` (red, no del modelo) |
| Ha servido contextos grandes | 23 llamadas de Jarvis con ~231 mil tokens de entrada [medido] |
| Activación real como respaldo | 29 oct 10:17:59, «Fallback activated … → nemotron-3.5-lightning:free» [medido] |
| Capacidades | herramientas, `tool_choice`, razonamiento, ventana 1 M, salida 65 k, precio 0 [fuente: API pública de OpenRouter] |
| Disponibilidad (último día / 30 min) | **99,8 % / 100 %**, frente a **96,4 % / 100 %** del principal [fuente: API pública] |
| Latencia | mediana 9,6 s, p90 62,9 s, máximo 132 s (81 llamadas) [medido] |

**R7 (media):** ambos modelos salen del **mismo proveedor (NVIDIA) y la misma cuota de OpenRouter**: un fallo de ese lado los afecta a los dos. **Observación:** Lightning tuvo mejor disponibilidad que el principal; si los bloqueos persisten tras B13, conviene medir **intercambiar el orden** (Lightning principal, Ultra respaldo). No lo propongo ahora: Lightning es más lento en mediana y con 81 llamadas la muestra es corta.

## 6. Punto 6 — Respaldo y reversión comprobables

| Cambio | Prueba sobre copia | Resultado |
|---|---|---|
| `config.yaml` (B13) | aplicar → verificar → revertir con `b13.sh`; se prueba también **etapa 1** | archivo **idéntico** byte a byte; permisos 600 conservados; respaldo en dos sitios |
| Validador v2.3 (`b10.sh`) | copia del directorio instalado; aplicar → verificar (3 intérpretes) → revertir | **sumas idénticas** a las de antes; el respaldo `.tar.gz` se lista completo (11 entradas) |
| Auditor (`aceptar_config.py`) | copia de `auditor_state.json`; aceptar el config nuevo y luego el original | la suma guardada **coincide con la función propia del auditor**; `congelado` y `avisados` intactos; estado final **idéntico** al inicial |
| Sin autorización | `b13.sh --aplicar` sin `FABLE_B13_OK=1` | código 2, no escribe |
| Orden equivocado | B13 sin el validador v2.3 | código 3, no escribe |

**R8 (baja):** el orden de reversión importa. Si se deshace el validador **antes** que el config, da FALLO falso. Orden correcto: **primero el config, luego (si se quiere) el validador**. El v2.3 puede quedarse siempre.
**R9 (baja):** `b10.sh --verificar` lanza también el Python de la venv de Hermes con `HERMES_HOME` por defecto (producción); solo toca los ficheros `.leases`, y ya lo hizo al instalar B10.

## 7. Correcciones hechas al parche (v2) y recomendación

| Cambio | Antes | Ahora |
|---|---|---|
| H3 | solo `threshold_tokens: 200000` | + `abort_on_summary_failure: true` |
| H5 | resumen: 300 s / 180 s | **600 s** / 180 s; texto de `free_only` corregido (no cierra una vía abierta hoy; es garantía y protege de actualizaciones) |
| Instalador | todo o nada | **por etapas**: `B13_OMITIR=H3` (etapa 1) y `B13_SOLO=H3` (etapa 2) |
| Validador | v2.3 con 6 pruebas nuevas | + 11 tareas, + prueba que lee los valores por defecto de Hermes, + regla ya comprobada de `provider: auto`; **44 / 44** |
| Pruebas «con código de Hermes» | activas | **desactivadas por defecto** (preparan un entorno con descargas) |

**RECOMENDACIÓN FINAL: APLICAR POR ETAPAS, no todo a la vez.**

1. **Etapa 0 — validador v2.3** (`b10.sh --aplicar`; no reinicia nada).
2. **Etapa 1 — B13 sin compresión** (`B13_OMITIR=H3`): H1 respaldo, H2 paciencia 300 s, H4 reintentos, H5 auxiliares gratis. Es lo que ataca el problema real (bloqueos de 30 min) y el costo cero; el riesgo es bajo y la reversión, exacta. Usted reinicia el gateway con Hermes ocioso; después el auditor acepta el cambio.
3. **Observar 24–48 h** y mirar el panel de OpenRouter (R2).
4. **Etapa 2 — compresión** (`B13_SOLO=H3`), **solo después** de una prueba de calidad del resumen en un entorno aislado, que necesita su autorización por usar red. Su beneficio medido es pequeño (−7 % de tokens, casi nada de latencia por la caché del 95 %) frente a un riesgo de continuidad que ya se materializó una vez.

**Lo que no pude verificar:** la calidad del resumen con Ultra; que `/undo` restaure lo compactado; el saldo y la actividad reales de su cuenta de OpenRouter; el comportamiento real de una conmutación a Lightning con contexto grande en vivo (solo hay precedentes en los registros).

## 8. Ficheros de esta auditoría

`propuestas/B13/` → `B13.diff` (5 bloques), `B13-etapa1.diff`, `B13-etapa2.diff`, `validador-v2.3.diff`, `b13_parche.py`, `b13.sh`, `test_b13.py` (21 pruebas activas + 4 desactivadas), `auditoria/aux_estatico.py`.
`propuestas/config-validator/` → `validate.py` v2.3 y `test_validate.py` (44).

**Detenido. No aplico nada sin su autorización expresa.**
