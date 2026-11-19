# FABLE 5.1 — Informe completo del proyecto y avance (18 nov 2026)

Preparado por FABLE (Claude). Para este informe solo se leyó documentación y estado. Marcas: **[C]** comprobado en real, **[D]** documentado sin prueba real, **[H]** hipótesis o estimación mía, **[P]** pendiente.
Los datos de servicios son de la última revisión real (17 nov, 20:10); hoy no se volvió a medir el sistema.

## 1. Porcentaje de avance: ≈ 77 %

**Aviso:** es una estimación mía **[H]**, no una medida. El proyecto no tiene un «100 %» fijo, porque la Constitución (§9) pide evolución continua. El porcentaje se refiere a lo que el plan del 12 nov y las decisiones posteriores dejaron como alcance. Los pesos los puse yo y Walter puede cambiarlos.

| Área | Peso | Avance | Aporta | Por qué |
|---|---:|---:|---:|---|
| 1. Cimiento: Constitución, memoria en archivos, git, respaldos | 15 % | 95 % | 14,3 | Git con 120+ commits; respaldo diario a disco D y copia privada en GitHub **[C]**. Falta restaurar un respaldo en un equipo limpio **[P]**. |
| 2. Seguridad y encierro (B19, B20, validador, E1, E2, E3) | 25 % | 88 % | 22,0 | Instalados y verificados tras el reinicio real del 16 nov **[C]**. Faltan E0 (claves viejas) y el Hermes sin encierro de la pantalla `:1`. |
| 3. Estabilidad y vigilancia | 15 % | 85 % | 12,8 | Chequeo horario, auditor, parches vigilados, aviso por Telegram **[C]**. Faltan pruebas reales de B22 (sin internet) y B14 (corte a los 5 min). |
| 4. Jarvis: voz, Telegram y puente a Hermes | 15 % | 85 % | 12,8 | Voz en el PC, notas de voz por Telegram, permisos, corrección y parada de tareas **[C]**. Falta probar la visión por voz o Telegram. |
| 5. Costo y motores | 10 % | 85 % | 8,5 | DeepSeek para Jarvis, modelos gratis para cron y subagentes, con respaldo **[C]**. Pendiente recargar OpenRouter (saldo −0,18). |
| 6. Autonomía y subagentes | 15 % | 45 % | 6,8 | Subagentes gratis instalados y usados en real (E5) **[C]**. Falta el laboratorio J1, el «FABLE-operador» y el informe de coordinación. |
| 7. Orquestador propio y trabajo real del negocio (Drive, Canva, diseñador gráfico) | 5 % | 5 % | 0,3 | Solo hay propuestas de noviembre **[D]**. Walter acaba de pedir por Telegram preparar la conexión con Google Drive (17 nov), sin resultado verificado. |
| **Total** | 100 % | | **≈ 77 %** | |

**Lectura honesta:** lo difícil de la base (seguridad, vigilancia, respaldos, voz) está hecho y probado. Lo que falta es lo más visible para el negocio: autonomía real y trabajo de diseño y marketing. Esa parte apenas ha empezado.

## 2. Qué es el proyecto

- **Visión:** FABLE es un cerebro persistente en archivos (`~/fable`). Cualquier modelo lo carga y dirige a **Hermes** (el agente que ejecuta) y a **Jarvis** (la voz y Telegram).
- **Principios (Constitución):** costo cero o muy bajo, el local manda, memoria independiente del modelo, cada cambio con prueba, respaldo y vuelta atrás, y Walter decide lo delicado.
- **No se hizo, por decisión:** reinstalar Hermes o Jarvis, ni construir un agente nuevo. Hermes ya trae subagentes, kanban y tareas programadas, así que se aprovechan **[D]**.

## 3. Arquitectura

```
Walter ─ voz (PC) / Telegram ─► JARVIS (~/.openjarvis/jarvis_voz.py)
                                   │ HTTP 127.0.0.1:8642 (API de runs, SSE)
                                   ▼
                    HERMES gateway (encierro E1, pantalla propia :5)
                      director: DeepSeek flash · subagentes y cron: modelos gratis
                                   │
        Memoria: Hermes + SuperHermes (disco D) + FABLE (~/fable, git, GitHub privado)
        Gobierno: validador, auditor, chequeo horario, reglas fijas; Walter aprueba con SÍ
```
Detalle técnico completo: `docs/INFORME-CONTINUIDAD-JARVIS-HERMES-2026-11-17.md` y `docs/CODIGO-VOZ-TELEGRAM-JARVIS.md`.

## 4. Línea de tiempo

| Fecha | Hito |
|---|---|
| 12 nov | Auditoría inicial y plan en 4 fases; carpeta `~/fable` con git. |
| 13–14 nov | Cron reparados, validador de costo y privacidad, salud cada hora, permisos cerrados, SOUL v3, banco de pruebas B15 (DeepSeek 20/20, Nemotron 18/20). |
| 14–15 nov | Motor de Jarvis conmutable (B16), corte por silencio (B14), caja B20 y reglas B19. |
| 16 nov | E1 encierro, E2 pantalla propia, E5 subagentes, B22 sin internet, B23 audio de Chrome, E6 visión, B24 voz de Hermes. Reinicio real a las 13:15: todo volvió solo. Auditoría general y 5 correcciones. Respaldo diario. |
| 16 nov 18:40 | Copia privada en GitHub con llave propia; se cerró la sesión de `gh` porque Hermes podía leer el llavero. |
| 17 nov | Informe de continuidad. Aparece el lanzador de la pantalla `:1`. |
| 18 nov | Este informe. |

## 5. Qué funciona (comprobado)

- **Arranque solo** tras reinicio: gateway, presencia, pantalla `:5`, Ollama, Jarvis y Telegram **[C]**.
- **Seguridad:** E1 (casa en solo lectura, sin `~/.ssh` ni `~/.claude`), E2 (navegador de Hermes dentro de `:5`), B19/B20, validador con lista blanca sincronizada **[C]**.
- **Jarvis:**
  - Telegram con 1 258 mensajes en la sesión principal.
  - Notas de voz transcritas con Whisper y respondidas con voz.
  - Voz de respaldo sin internet probada en copia **[C]**.
- **Hermes:**
  - DeepSeek responde a Jarvis (mediana 2,65 s).
  - Subagentes gratis con respaldo.
  - Visión (E6) y voz (B24) probadas **[C]**.
- **Vigilancia:** chequeo horario con 0 hallazgos y aviso al buzón de Jarvis, parches vigilados (E1, E2, E5, E6, B22, B23, B24) **[C]**.
- **Respaldos:**
  - `~/fable` con git.
  - Copia fechada en `/mnt/Datos/SuperHermes/respaldos/fable/`.
  - Repositorio privado `github.com/Walas29/fable`.
  - Todo se actualiza solo cada día **[C]**.
- **Costo:** OpenRouter 0,00 USD de gasto desde el 16 oct; DeepSeek unos 3,70 USD de saldo **[C]**.

## 6. Qué no está probado en real [P]

1. Modo sin internet con el wifi apagado (B22). Walter lo pospuso.
2. Corte de Jarvis a los 5 min de silencio (B14): nunca se ha disparado.
3. Pedir por Telegram una tarea con `computer_use` y verla dentro de la pantalla `:5`.
4. Visión pedida por voz o por Telegram.
5. DeepSeek sin saldo → paso al modelo gratis.
6. Recuperación automática de Chrome sin sonido: nunca hizo falta.
7. Restaurar un respaldo completo en un equipo limpio.

## 7. Riesgos abiertos

| Riesgo | Nivel | Nota |
|---|---|---|
| Pantalla `:1` con un Hermes **sin encierro** (lanzador del 17 nov 19:35, no hecho por FABLE) | Alto | Puede leer `~/.ssh`, `~/.claude` y claves viejas. Recomiendo usarlo solo para conversar, o que el lanzador solo muestre `:5`. Decide Walter. |
| Claves viejas en `~/.hermes/.env.bak-*` (E0) | Medio | Hermes no las ve; quizá siguen activas. Borrarlas y rotarlas es irreversible: decide Walter. |
| OpenRouter con saldo −0,18 USD | Medio | Los gratis siguen, con límites bajos. Recargar es decisión de Walter. |
| Una actualización de Hermes (`hermes update`) deshace parches | Medio | Vigilado con `parches.py`. |
| RAM justa (11,7 GB) | Medio | 32 avisos de presión de memoria. |
| Privacidad de DeepSeek y de los modelos gratis | Bajo, aceptado | No usarlos para datos de menores, de clientes ni de la Fundación. |
| Una acción de «riesgo alto» marcada a las 18:00 del 17 nov | A revisar | `python3 ~/fable/fable/salud/auditor_posteriori.py --horas 24` |
| Revalidar precios del validador antes del 13 ene 2027 | Bajo | Si no, dará FALLO en DeepSeek. |

## 8. Pendientes

**Decisiones de Walter:**
1. Qué hacer con la pantalla `:1`.
2. Recargar OpenRouter.
3. E0: borrar y rotar claves viejas.
4. Explicar los 13,21 USD de DeepSeek en 30 días.
5. B6, opcional: `FABLE_B6_OK=1 bash ~/fable/propuestas/B6/b6.sh --aplicar`.

**Trabajo mío, cuando Walter lo autorice:**
1. Informe técnico de cómo crear y coordinar subagentes. **No existe todavía.**
2. Laboratorio J1 (`laboratorio-j1.sh`): lo ejecuta Walter, porque necesita copiar claves.
3. «FABLE-operador»: tarea nocturna que lee `PENDIENTES.md`, mide y propone cambios.
4. Preparar la conexión segura con Google Drive que pidió por Telegram el 17 nov.
5. Las pruebas reales de la sección 6.
6. Opcional: P4, el cron corre antes de que haya red tras cada arranque.

**Calendario:** la vigilancia de siete días sigue hasta el **23 de noviembre**.

## 9. Próximos pasos recomendados, por orden

1. **Ahora, 5 min:** Walter decide sobre `:1`. Es el único punto que debilita lo ya construido.
2. **Esta semana:** prueba real de `computer_use` en `:5` por Telegram y revisión de la alerta de las 18:00.
3. **Después del 23 nov:** J1 y el informe de subagentes. Con eso la autonomía pasa de ≈45 % a ≈70 %.
4. **Cuando Walter decida gastar:** recargar OpenRouter y cerrar E0.
5. **Fase de negocio:** Drive, Canva y diseñador gráfico, partiendo de `~/arquitectura-disenador-grafico-ia.md` y `~/informe-tecnico-disenador-grafico-ia.md` (9 nov).

## 10. Cómo se deshace cada cosa

Ver `docs/CIERRE-2026-11-15.md` §3 y `docs/PENDIENTES.md`. Los respaldos están en `~/.claude/backups/` y cada instalador lleva su vuelta atrás: `motor.sh gratis`, `vision.sh quitar`, `pantalla.sh escritorio`, `voz-hermes.sh revertir`, `aplicar_audio.py quitar`, `instalar-fable.sh --deshacer`.
