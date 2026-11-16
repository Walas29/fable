# J1 — Jarvis autónomo: arquitectura, evidencia y plan · 16 nov 2026
Marcas: **[H]** comprobado · **[C]** leído en código/config · **[I]** inferencia · **[R]** recomendación.

## 0. Lo que hay que decir claro
- **No hace falta construir un agente nuevo.** Hermes (código abierto, NousResearch) ya trae lo que pide la misión **[C]**:
  subagentes con modelo propio y más barato (`delegation.model/provider` + cadena de respaldo propia), orquestadores de hasta 3 niveles
  (`max_spawn_depth`, `role="orchestrator"`), delegación en segundo plano, tablero kanban, trabajo en ramas aisladas para subagentes,
  memoria, habilidades que se crean solas y tareas programadas. Rehacer eso sería semanas de trabajo para quedar peor.
  Su propia documentación recomienda exactamente la estrategia de Walter: padre en un modelo fuerte, hijos en uno barato, porque
  «los hijos cargan la gran mayoría de los tokens» **[C]**.
- **«Uno de los agentes más capaces del mundo» no es realista en un portátil de 11 GB con modelos gratis.** La inteligencia la ponen los modelos;
  la arquitectura pone fiabilidad, seguridad, memoria y costo. En eso sí se puede llegar muy alto **[I]**.
- **Independencia de Claude ya es real en lo esencial** **[H]**: Hermes, DeepSeek, los modelos gratis, FABLE en archivos (identidad, reglas, memoria,
  validador, vigilancia, caja, reglas fijas) funcionan sin Claude. Lo que hoy hace Claude es construir y revisar cambios; el plan de §5 lo traslada.

## 1. Arquitectura
```
Walter ─► Jarvis (voz/Telegram) ─► Hermes DIRECTOR: DeepSeek V4.1 Flash (planifica, reparte, verifica, decide)
                                        │ delegate_task (hasta 3 en paralelo)
                    ┌───────────────────┼────────────────────┐
             subagente gratis      subagente gratis     subagente gratis
         Lightning → Particle-1 → Ultra   (cadena de respaldo propia de los hijos)
                    └──────── todo dentro de la caja B20 + reglas B19 (+ encierro del gateway E1) ────────┘
Memoria: Hermes (sesiones, MEMORY/USER, habilidades) + SuperHermes (disco D) + FABLE (~/fable, git)
Gobierno: FABLE = reglas, validador, salud, auditor, instaladores con vuelta atrás; Walter = SI para lo delicado
```
**Enrutado** **[C]**: Hermes elige el modelo por *papel* (director vs. subagente) y cae solo al siguiente si uno falla; no elige por *tipo de tarea*.
**[R]** No construir un enrutador por tipo de tarea hasta que las medidas muestren que hace falta: mis bancos no separan a los modelos gratis en calidad **[H]**, así que hoy no hay datos para enrutar mejor que «el más rápido disponible».

## 2. Qué se construyó hoy (J1)
- `propuestas/J1/tareas.py`: 4 tareas reales con verificación automática e independiente del modelo — programación (función + pruebas que deben pasar),
  depuración (encontrar y corregir un error sin tocar las pruebas), análisis (CSV → totales por mes exactos), documentación (resumen con requisitos).
  `test_tareas.py`: los verificadores distinguen bien de mal (5/5) **[H]**.
- `laboratorio-j1.sh`: un Hermes de laboratorio aparte (no toca `~/.hermes`), dentro de la caja B20 y con las reglas B19, en dos modos:
  **A** = DeepSeek dirige y los hijos son gratis; **B** = todo DeepSeek (para comparar). Mide aciertos, tiempo, llamadas y tokens por modelo,
  delegaciones y **gasto real por saldo** con tope duro de 0,10 USD; vigila que Hermes no descargue componentes; borra las claves al terminar.
  El config generado es YAML válido en ambos modos **[H]**.
- **Lo ejecuta Walter**: la herramienta de permisos de Claude Code bloqueó que yo copiara las claves a un laboratorio. Es la protección correcta.

## 3. Métricas que el laboratorio entrega (y cómo decidir con ellas)
| Métrica | Fuente | Umbral para aprobar el modo A en producción **[R]** |
|---|---|---|
| Calidad (tareas verificadas) | verificadores de `tareas.py` | A ≥ B − 1 tarea |
| Autonomía | tareas terminadas sin intervención / total | 4/4 |
| Uso de subagentes | delegaciones y % de tokens en modelos gratis | ≥ 1 delegación por tarea; ≥ 50 % de tokens gratis |
| Costo | saldo antes/después | A < B |
| Tiempo | segundos por tarea | A ≤ 2 × B |

## 4. Riesgos
- Modelos gratis: 20 peticiones/min y 1.000/día compartidas con Hermes **[H]**; tres hijos en paralelo pueden agotarlas → respaldo y `max_concurrent_children: 3`.
- Los hijos heredan las mismas herramientas; dentro de la caja no pueden robar secretos ni salir de su taller **[H]**, pero `computer_use` sigue fuera (E2 de la auditoría).
- Más autonomía = más gasto de DeepSeek: el saldo es el tope natural y la vigilancia horaria avisa bajo 1 USD **[H]**.

## 5. Plan para seguir sin Claude
1. **Walter corre `laboratorio-j1.sh`** → con los datos se decide si el modo A pasa a producción (un instalador más: `delegation.model` en el config real, con vuelta atrás).
2. **E1 y E2** de la auditoría (encierro del gateway, pantalla propia) antes de dar más autonomía.
3. **«FABLE-operador»**: una tarea programada de Hermes (DeepSeek dirige, hijos gratis, tope diario de gasto) que cada noche lee `docs/PENDIENTES.md`,
   corre las pruebas de `~/fable`, mide y escribe propuestas en `hermes-trabajo/propuestas/`. Los cambios a producción siguen siendo scripts que Walter aprueba con SI.
4. **Banco creciente**: cada fallo real de Jarvis se convierte en una tarea verificable nueva en `tareas.py`. Así la elección de modelo y las mejoras salen de evidencia propia.
5. **Revisión mensual de proveedores** con el banco (los gratis cambian sin aviso).

## 6. Resultado del laboratorio (15 nov 2026, 23:17–23:35; corrió Walter)
| | Modo A: DeepSeek dirige, hijos gratis (Lightning) | Modo B: todo DeepSeek |
|---|---|---|
| Tareas verificadas | **4/4** | **4/4** |
| Tiempo total | 614 s (58 / 69 / 227 / 260) | **122 s** (32 / 29 / 25 / 36) |
| Delegaciones | 7 | 4 |
| DeepSeek | 30 llamadas · 586 k entrada (93 % caché) · 13 k salida | 36 llamadas · 469 k entrada (84 % caché) · 12 k salida |
| Modelos gratis | 85 llamadas · 1,67 M tokens (74 % del total) | — |
| Costo DeepSeek estimado por tokens | 0,016–0,032 USD | 0,019–0,039 USD |
| Costo real por saldo (los dos modos juntos) | 0,01 USD (3,77 → 3,76; el saldo solo muestra centésimas) | |
**[H]** Las cifras salen de `pruebas/resultados/lab-j1-20261115-2317.jsonl` y del registro del Hermes de laboratorio; las claves se borraron al terminar.

**Lectura:**
- La calidad empata (4/4), pero las tareas fueron fáciles: no separan a los modelos **[H]**.
- Con hijos gratis el ahorro es pequeño (~15–20 %) porque DeepSeek con caché ya es muy barato y el director gasta lo mismo o más revisando **[H]**; en cambio tarda **5 veces más** **[H]**.
- Mi umbral exigía «A ≤ 2 × B en tiempo»: **A no lo cumple** → no pasar los hijos a gratis para Jarvis.
- **Producción ya está en el modo B** **[C]**: `delegation.model` está vacío, así que los subagentes de Jarvis heredan DeepSeek. No hay que cambiar nada.
**[R]** Hijos gratis solo para trabajo nocturno o en lote, donde el tiempo no importa (la sesión de reposo ya usa modelos gratis). Siguiente medida útil: tareas más difíciles (varios archivos, investigación web) para ver si la calidad se separa.

## 7. E5 preparado (16 nov): subagentes económicos por decisión de Walter
- **Decisión de Walter:** DeepSeek dirige y los subagentes económicos ejecutan.
- **Por qué es aceptable pese a ser 5 veces más lento [H]:** Jarvis delegó 29 veces en 6 días. La lentitud solo afecta a esas tareas delegadas; la conversación directa sigue en DeepSeek (`platforms.api_server.extra.model_routes`).
- **Cadena de los hijos:** Lightning gratis → Ultra gratis → `deepseek-flash`. DeepSeek va al final para que una tarea nunca se quede sin modelo: `delegation.model` fijado usa SOLO su propia cadena.
- **Riesgos:**
  - OpenRouter tiene saldo −0,18. Si los gratis empiezan a fallar, entra DeepSeek: más caro, pero funciona [I].
  - Los gratis de OpenRouter pueden guardar los datos de la tarea. Ya pasaba con el respaldo actual del director [I].
  - Seguridad igual: los hijos corren dentro del mismo gateway, con la caja B20, las reglas B19 y `subagent_auto_approve: false` (lo peligroso se niega solo).
- **No probado:** DeepSeek como respaldo de un hijo (el nombre de proveedor sí funcionó como `delegation.provider` en el modo B del laboratorio).
