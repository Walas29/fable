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
