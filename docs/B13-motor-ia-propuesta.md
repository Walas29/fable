# B13 — Propuesta de configuración del motor de IA de Hermes

> **SUSTITUIDO (14 nov 2026).** Vigente: `docs/ESTADO-Y-RUTA.md` y `docs/estrategia-proveedores-2026-11-13.md`. Aquí quedan desfasados: H4 (eliminado, sin efecto demostrado), «30 → 10 min» (falso), H3 (aplazado), «`openrouter_model` por defecto de pago» (ya era gratis), tiempos de resumen (600 s) y el orden de instalación (ahora `instalar-fable.sh`).


Fecha: 13 nov 2026 · **ESTADO: PROPUESTA. Nada aplicado, nada reiniciado, ningún archivo de producción modificado.**
Todo está en `~/fable/propuestas/B13/`; las pruebas trabajan solo sobre copias. Espera su autorización expresa.

> **ACTUALIZACIÓN TRAS LA AUDITORÍA (13 nov, noche).** Ver `docs/B13-auditoria-seguridad.md`. Cambios al parche: **H3** añade
> `abort_on_summary_failure: true`; **H5** sube el tiempo del resumen a **600 s** y su texto de `free_only` se corrige (hoy no cierra una vía abierta,
> es garantía); el validador pasa a v2.3 con **11 tareas más**; se instala **por etapas** (`B13_OMITIR=H3`, luego `B13_SOLO=H3`).
> Las pruebas «con el código real de Hermes» **sí preparaban un entorno con descargas**: ya no se ejecutan por defecto.
> **Recomendación vigente: etapa 0 (validador) → etapa 1 (sin compresión) → observar → etapa 2 (compresión) tras una prueba aislada.**

Etiquetas: **[medido]** en los registros de Hermes · **[código]** leído en el código de Hermes · **[probado]** ejecutado en una copia ·
**[inferencia]** deducción mía · **[no verificado]**.

## 0. Dos correcciones mías antes de empezar

1. **Paciencia: propongo 300 s, no 240 s.** En el informe de la Fase 4 dije que «solo 3 llamadas superaron 240 s». Era el subconjunto de
   salidas largas. Contando todas: **17 de 1.731 (1,0 %)** y 10 de ellas están entre 247 y 262 s. Si eran sanas pero silenciosas, 240 s las
   cortaría y duplicaría su tiempo; los registros no permiten distinguirlo. 300 s es el escalón que Hermes ya usa para contextos de más de
   100 mil tokens. La cifra ya está corregida en `docs/fase-4-motor-ia.md`.
2. **Un hallazgo nuevo que el validador B10 detectó al probar:** el validador instalado (v2.2) rechaza `auxiliary.free_only` como «tarea
   desconocida». B13 incluye por eso un validador v2.3 que **debe instalarse antes**. Son dos archivos de producción, no uno.

## 1. Archivos que se modificarían

| # | Archivo de producción | Cómo | Quién lo hace |
|---|---|---|---|
| 1 | `~/.hermes/skills/config-validator/validate.py` | Sustituir v2.2 por v2.3 (`b10.sh --aplicar`, con respaldo y vuelta atrás). Solo hace al validador **más estricto y más completo**: entiende los ajustes del auxiliar, y avisa si `free_only` no está activo | FABLE, con su sí |
| 2 | `~/.hermes/config.yaml` | 5 bloques exactos (`b13.sh --aplicar`, con respaldo). Si un bloque no está tal cual, aborta sin escribir | FABLE, con su sí |
| — | Efecto indirecto: `~/.hermes/cron/auditor_state.json` | El auditor ve `config.yaml` distinto; se acepta con `comun/aceptar_config.py` (conserva `congelado`) | FABLE |
| — | Reinicio del gateway | Hermes solo relee `config.yaml` al arrancar | **Usted**, con Hermes ocioso |

**No se toca:** claves y `.env`, `cron/jobs.json`, `presencia.py`, Jarvis, SOUL, skills, el modelo principal, STT/TTS, cuentas.

Para revisar sin instalar: `propuestas/B13/B13.diff` (68 líneas, el parche exacto), `propuestas/B13/validador-v2.3.diff` (33 líneas),
`b13_parche.py` (fuente única de los cambios), `b13.sh`, `test_b13.py`.

## 2. Los cinco cambios: ANTES y DESPUÉS, con su justificación

### H1 — Orden del respaldo (puntos 2, 5 y 6)

| | Antes | Después |
|---|---|---|
| `fallback_providers` | 1) Groq qwen3.8-27b · 2) OpenRouter Nemotron Lightning | 1) OpenRouter Nemotron Lightning |

- **Por qué** [medido, 13 nov 11:11:52]: Groq respondió `413 … ITPM: Limit 7000, Requested 38557`. Hermes envía 21 mil–230 mil tokens por
  llamada; solo su prompt de sistema con herramientas ronda los 20 mil. Con un límite de 7.000, Groq **no puede** contestar al agente principal.
  Quitarlo ahorra ~3 s por conmutación y un intento fallido.
- **Se conserva Groq donde sí encaja:** `auxiliary.approval`, `title_generation` y `mcp`, que ya usan Groq con prompts pequeños (35 usos
  registrados). Si una supera el límite, Hermes ya la desvía al modelo principal (ocurrió una vez, 30 oct).
- **Nemotron Lightning como respaldo — evaluación** [medido, 81 llamadas]: mediana 9,6 s, media 22,3 s, p90 62,9 s, máximo 132 s; sin bloqueos
  de 10 min en la muestra. *Ventajas:* otro modelo, gratis, ventana de 1 M, con herramientas; el código le da 300 s de paciencia (ya ajustado).
  *Limitaciones:* **mismo proveedor, misma cuota (20/min, 1.000/día) y el mismo origen físico**: ambos modelos salen con `upstream=Nvidia` en los
  registros. Un fallo del lado de NVIDIA o de OpenRouter los afecta a los dos. La muestra es pequeña (81 llamadas).
- **Riesgo que queda abierto:** la cadena pasa a depender de un solo proveedor. Hoy ya era así en la práctica (Groq nunca contestaba). La cura es un
  segundo proveedor (Cerebras, opción A de la Fase 4): **no está en este parche** porque exige una cuenta y una clave que son suyas.

### H2 — Paciencia ante un flujo mudo (punto 1)

| | Antes | Después |
|---|---|---|
| Espera sin recibir datos (`nemotron-3-ultra`) | **600 s**, mínimo fijo del código [probado con el código de Hermes] | **300 s** (`providers.openrouter.stale_timeout_seconds`) |
| Lightning | 300 s | 300 s (sin cambio) |

**Evaluación 240 s frente a 300 s frente a 600 s** [medido, 1.731 llamadas; la duración total es un tope superior de lo que se cortaría]:

| Paciencia | Llamadas que pasan de ese tiempo | Peor caso antes del respaldo (con 2 intentos) | Riesgo |
|---|---|---|---|
| 600 s (hoy, con 3 intentos) | 2 (0,1 %) | **30 min** | El 13 nov costó 31 min |
| 300 s (propuesto) | 7 (0,4 %) | **10 min** | Podría cortar alguna llamada sana silenciosa de 300+ s |
| 240 s | 17 (1,0 %) | 8 min | 10 llamadas sanas-lentas entre 247–262 s en riesgo; en un modelo razonador es probable que duplique su tiempo |

Elegí 300 s porque reduce el peor caso a un tercio sin tocar el grupo de 247–262 s. Es **un** valor de un archivo: puede bajarse a 240 s después, midiendo.
[código] Un valor explícito por proveedor gana al mínimo de 600 s y también fija el tiempo de lectura del flujo; **no** es un tope de duración total.
[probado] `providers.openrouter` con solo tiempos **no** se interpreta como un proveedor personalizado (sin URL, Hermes lo ignora y no avisa).

### H4 — Reintentos antes del respaldo (punto 2)

| | Antes | Después |
|---|---|---|
| `agent.api_max_retries` | 3 (por defecto) | 2 |

Peor caso = reintentos × paciencia: **30 min → 10 min**. Con 1 serían 5 min, pero un solo corte de red ya conmutaría; el 13 nov el 3.er intento
sí terminó, así que no conviene cortar del todo los reintentos. Efecto secundario: más conmutaciones a Lightning ante cortes breves; Hermes vuelve
al principal en el turno siguiente.

### H3 — Compresión de contexto (punto 3)

| | Antes | Después |
|---|---|---|
| Umbral con ventana de 1 M | 0,50 → **500.000 tokens** [probado con el código de Hermes] | `compression.threshold_tokens: 200000` → **200.000** [probado] |

- **Quién lo notaría** [medido]: no los trabajos autónomos. **Jarvis** hace 869 de 2.177 llamadas, con 134 mil tokens de media y el 66 % de toda la
  entrada; el reposo/cron usa 35 mil de media y solo el 6 % de sus llamadas pasa de 60 mil. Con tope de 200 mil el ahorro **mínimo** es el 11 % de la entrada de
  Jarvis y el 7 % del total; con 150 mil, 25 % y 16 %.
- **Por qué no más agresivo** [medido]: (a) el proveedor sirve el **95 %** de la entrada desde caché, así que recortar tokens ahorra poco tiempo real;
  (b) la latencia casi no depende del tamaño de entrada (mediana 4,7 s por debajo de 30 mil y 7,7 s por encima de 100 mil); (c) cada compresión rompe
  esa caché una vez.
- **No incluí** `proactive_prune_tokens` (poda sin modelo de resultados viejos de herramientas): reescribe el historial en cada confirmación y rompería la
  caché del 95 %. Queda como opción posterior, a medir.
- **Riesgo real** [medido]: el resumen lo hace el modelo principal (razonador). Si se corta, Hermes recorta sin resumir: el 13 nov a las 11:11
  descartó **507 de 583 mensajes** de la sesión de Jarvis. Por eso H5 amplía la paciencia del resumen. Efecto visible: Jarvis pierde detalle de
  conversaciones muy largas antes de lo que hoy ocurre (hoy no comprime nunca).

### H5 — Auxiliares: costo cero garantizado y resumen con paciencia (puntos 4 y 6)

| | Antes | Después |
|---|---|---|
| `auxiliary.free_only` | falso (por defecto) | **verdadero** |
| `auxiliary.openrouter_model` | vacío → por defecto un modelo **de pago** de Hermes | `nvidia/nemotron-3-ultra-550b-a55b:free` |
| `auxiliary.compression` | tiempo total 120 s; corte a los 60 s sin datos | 300 s total; corte a los 180 s sin datos |

- **Por qué** [medido, 15 oct 2026]: Hermes ya activó una vez la «PAID lane» para un auxiliar («`anthropic/claude-3.5-sonnet`… may incur real spend»).
  Con `free_only` solo se admiten modelos `:free`. Es la única pieza de B13 que protege directamente la regla de **costo cero**, y hoy el
  validador no la vigilaba (por eso v2.3 avisa si falta).
- Aviso honesto: no sé si su cuenta de OpenRouter tiene saldo; el uso de más de 50 peticiones/día sugiere que sí compró créditos alguna vez.
  Con saldo, la ruta de pago existe de verdad.

## 3. Separación por tipo de tarea (punto 4)

Con un solo modelo gratuito rápido medido, **no hay evidencia para repartir modelos distintos** por tarea; lo que sí hay es separar los ajustes:

| Clase | Qué es | Hoy | Con B13 | Palanca posterior (no incluida) |
|---|---|---|---|---|
| **Rutinaria** | `sesion-reposo`, planes de Facebook, revisión | Nemotron Ultra, razonamiento «medium» global | Igual, con paciencia de 300 s y respaldo Lightning | `hermes cron edit <id> --reasoning-effort low`: es un cambio de **cron**, prohibido ahora; tampoco hay medición de su efecto |
| **Compleja** | Conversación y órdenes de Jarvis, subagentes | Igual | Igual, con compresión a 200 mil | No hay un modelo gratuito más fuerte medido. Subir esfuerzo de razonamiento por tarea, no cambiar de modelo |
| **Auxiliar** | Aprobaciones, títulos, MCP, resumen de compresión | Groq (3 tareas) y el resumen hereda el principal | Groq solo en las 3 pequeñas; resumen con más paciencia; reemplazo siempre `:free` | — |

Para decidir modelos por clase hace falta el banco de pruebas en el sandbox (Fase 4, §5).

## 4. Riesgos y efectos secundarios

| Riesgo | Probabilidad / evidencia | Mitigación |
|---|---|---|
| 300 s corta una llamada sana silenciosa | ≤ 0,4 % (7 de 1.731 llamadas pasan de 300 s) | Un solo valor revierte; subir a 600 s o bajar a 240 s |
| El resumen de compresión falla y se pierde historial | Ocurrió el 13 nov (507 mensajes) con 120 s/60 s | H5 triplica la paciencia; si persiste, subir `threshold_tokens` a 300.000 o quitar H3 |
| Cadena de respaldo en un solo proveedor | Ya ocurría de hecho | Segundo proveedor (Cerebras) como paso aparte, con su cuenta |
| Ambos modelos comparten origen NVIDIA | Los registros muestran `upstream=Nvidia` en los dos | Idem |
| `free_only` deja un auxiliar sin respaldo si Groq y el principal fallan | Baja | Es el compromiso de costo cero elegido |
| Reiniciar el gateway corta lo que esté en curso | Segundos; sin sesión de reposo ni agentes activos no hay pérdida | Comprobar `active_agents = 0` antes (el instalador lo muestra) |
| El auditor avisa «config cambió» | Seguro | `aceptar_config.py` |
| Validador v2.3 avisa de `free_only` aunque B13 no se aplique | Intencionado | Instalar v2.3 y B13 juntos |

## 5. Pruebas de validación

**Ya ejecutadas sobre copias** (producción no se tocó):

| Qué | Resultado |
|---|---|
| `test_b13.py` (17): aplicar, comparación profunda del YAML (solo cambian las 7 rutas previstas), idempotencia, bloque distinto aborta sin escribir, sin secretos en el diff, `patch(1)` del diff da el mismo resultado, instalador con y sin permiso, aplicar→verificar→revertir devuelve el archivo idéntico, exige el validador v2.3 antes, producción intacta | **17 / 17 OK** |
| Con el **código real de Hermes** (venv, solo lectura): paciencia antes **600 s** → después **300 s**; umbral de compresión antes **500.000** → después **200.000**; las 6 claves nuevas existen en esta versión; `providers.openrouter` no se toma por proveedor propio | OK |
| `test_validate.py` v2.3 (40; +6 nuevas) con el Python del sistema y con el **Python base de Hermes** | **40 / 40 OK** en ambos |
| El config parcheado frente al validador v2.3, ambos intérpretes | 0 fallos |
| YAML parcheado leído con el Python base de Hermes (sin PyYAML) | OK |

**Después de aplicar** (con su sí): `b13.sh --verificar` · `curl :8642/health` = 200 · `hermes cron doctor` · una orden corta de prueba · vigilar 24 h:
cuántos `Stream drop`, si aparece `method=deterministic_fallback` en compresión, estado `last_status` de los cron y avisos de Jarvis.
**Criterio de reversión:** más de 2 compresiones con `deterministic_fallback` en 24 h, o cualquier cron en `error`.

## 6. Reversión

```bash
bash ~/fable/propuestas/B13/b13.sh --revertir ~/.claude/backups/config.yaml.<fecha>.pre-B13   # restaura config.yaml
systemctl --user restart hermes-gateway                                                        # solo con Hermes ocioso
python3 ~/fable/propuestas/comun/aceptar_config.py                                              # el auditor acepta el config anterior
```

El validador v2.3 puede quedarse aunque se revierta B13 (solo acepta más ajustes). Si se quiere volver al v2.2, `b10.sh --aplicar` deja su propio
respaldo `~/.claude/backups/config-validator.<fecha>.pre-B10.tar.gz` y se restaura con `b10.sh --revertir <ese archivo>`.

## 7. Impacto estimado en velocidad y consumo

Base [medido]: Nemotron Ultra, 1.731 llamadas, mediana 6,5 s, media 15,2 s, p90 23,7 s, p99 223 s, máximo 1.856 s.

| Medida | Estimación | Nivel de confianza |
|---|---|---|
| Mediana y p90 | **Sin cambio** (6,5 s / 23,7 s) | Alta: B13 no toca el camino normal |
| Peor caso de un bloqueo antes de pasar al respaldo | **30 min → 10 min** | Alta (cálculo del código) |
| Latencia media | ≈ −1 s por llamada (≈ −7 % de 15,2 s), concentrada en la cola | Media [inferencia: supone que las llamadas bloqueadas se cortan a 300 s y el respaldo responde] |
| p99 | Sin cambio apreciable (223 s) | Media |
| Tokens de entrada | −7 % del total, −11 % de Jarvis, 0 % en cron (mínimo, con tope 200 mil). Con 95 % de caché, el ahorro de cómputo real es menor | Media |
| Peticiones diarias | Igual o menos (menos reintentos); el máximo observado fue 355/día de 1.000 | Alta |
| **Costo** | **$0**. `free_only` cierra la única vía de pago conocida | Alta |

Lo que B13 **no** mejora: la lentitud de fondo de un modelo razonador de 550 B (6,5 s de mediana), ni el riesgo de caída del proveedor.
Ganancias mayores requieren otro modelo o proveedor, medido en el banco de pruebas.

## 8. Lo que deliberadamente NO está en el parche

| Cosa | Por qué |
|---|---|
| `hermes cron edit … --reasoning-effort/--model` por trabajo | Prohibido tocar cron ahora; y sin medición |
| `proactive_prune_tokens` | Rompe la caché del 95 % |
| Cerebras u otro segundo proveedor | Exige cuenta y clave suyas |
| `provider_routing: sort: throughput`, `data_collection: deny` | Existen en Hermes y podrían ayudar a velocidad y privacidad, pero con modelos `:free` pueden dejar **sin proveedor** al modelo; hay que medirlo |
| `delegation.model` para subagentes | Sin un modelo alternativo medido |
| Cambiar `agent.reasoning_effort` (hoy «medium») | Afecta a toda la conversación; sin datos |

## 9. Si autoriza, el orden sería

1. **Respaldo y punto de recuperación** (ya existen los mecanismos; commit actual).
2. `FABLE_B10_OK=1 bash propuestas/B10/b10.sh --aplicar` → validador v2.3 (no reinicia nada).
3. `FABLE_B13_OK=1 bash propuestas/B13/b13.sh --aplicar` → `config.yaml` (no reinicia nada).
4. **Usted** reinicia el gateway con Hermes ocioso y no en una sesión de reposo.
5. `python3 propuestas/comun/aceptar_config.py` → el auditor acepta el cambio de config.
6. Verificación y vigilancia de 24 h; informe.

**Detenido. No aplico nada sin su autorización expresa.**
