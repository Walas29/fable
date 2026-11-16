# Auditoría general de Jarvis — fase 1 (solo lectura)

Fecha: 16 nov 2026, 13:00–13:35. Realizada por FABLE (Claude). **No se modificó nada del sistema ni se hizo ninguna limpieza**: solo se leyeron estados, registros y archivos.
Coincidencia útil: el equipo se reinició a las 13:15 (apagado limpio). Eso permitió comprobar en real el arranque automático completo.

## 1. Correcto y comprobado

| Área | Evidencia |
|---|---|
| Arranque tras reinicio | Equipo arriba 13:16. Gateway 13:16:33 (/health 200, 0 reinicios), presencia, pantalla :5, Ollama y Jarvis (autostart 13:18) arrancaron solos. |
| E1 encierro | Tras el reinicio: NoNewPrivs 1, casa en solo lectura, invisibles .claude, .ssh, navegadores personales, llaveros, telegram.env y .env.bak. |
| E2 pantalla propia | Gateway con DISPLAY=:5; hermes-pantalla activa. |
| B19 / B20 | Marcas B19 en config.yaml (inicio y fin); drop-in b20-caja.conf presente. |
| Vigilante de Hermes | No congelado; parche de crontab (E1) puesto; validador de producción rc=0 (lista blanca sincronizada). |
| Permisos y red | .env, config.yaml, auth.json, hermes.env, telegram.env en 600; .hermes, .openjarvis y vault en 700; 0 skills/memorias escribibles por otros. Todos los puertos solo en 127.0.0.1 (8642 Hermes, 11434 Ollama). |
| Secretos | Ninguna clave real en git, en avisos de Jarvis ni en informes. La única coincidencia es una clave falsa a propósito en una prueba. |
| Modelos | Jarvis → DeepSeek (saldo 3,70 USD). Cron gratis. Cadena de respaldo usada en real (07:53 y 13:00 ante caídas del proveedor). |
| Subagentes (E5) | Lightning gratis → Ultra gratis → DeepSeek, resuelto con el código real de Hermes; usados en real. |
| Voz de Jarvis | Edge en línea; sin red, Kokoro + Whisper (probado sin micrófono). |
| Micrófono y Chrome (B23) | Prueba real de Walter: correcta. Chrome guardado como «con sonido»; vigilancia horaria activa. |
| Voz de Hermes (B24) | text_to_speech real: MP3 generado sin error. |
| Visión (E6) | 2 usos reales correctos; 0 avisos «visión desactivada» desde la activación. |
| Telegram | Jarvis conectado a Telegram tras el reinicio; 133 mensajes en la sesión de Telegram hoy. |
| Automatizaciones | 8 tareas en «ok». Chequeo horario 13:00: OK, 0 hallazgos (incluye seguridad E3 y audio de Chrome). Buzón → Jarvis funcionando. |
| Modelo local | Responde por la vía de Jarvis (36 s en CPU). |
| Git de FABLE | Limpio, 110 commits. |

## 2. Correcto, pero pendiente de prueba real

| Qué | Por qué falta |
|---|---|
| B22 modo sin internet | Probado en copia (8/8). La prueba con el wifi apagado la pospuso Walter. |
| B14 corte a los 5 min | Nunca se disparó en real. |
| DeepSeek como respaldo de subagentes | Configurado y verificado en código; nunca hizo falta. |
| Recuperación automática de Chrome | El vigilante nunca tuvo que actuar (B23 evita el fallo). |
| Visión pedida por voz o Telegram | Solo hay prueba técnica por la API. |
| DeepSeek sin saldo → modelo gratis | No ha ocurrido. |

## 3. Problemas encontrados

| # | Problema | Efecto |
|---|---|---|
| P1 | **Respaldo incompleto y desactualizado.** La copia de Jarvis en `~/fable/jarvis/` es del 12 nov: le faltan B14, B22 y B23 (`jarvis_voz.py` y `hermes_runs.py` difieren; `jarvis_red.py` no está). La copia de scripts de Hermes tampoco tiene el auditor parcheado ni 3 scripts nuevos. El respaldo al disco D es manual (último: 15 nov 18:14, sin nada de hoy). El repositorio no tiene copia remota. | Si se daña `~/.openjarvis` o el disco, se pierde el trabajo de hoy. Solo quedan respaldos sueltos en `~/.claude/backups`, en el mismo disco. |
| P2 | Desde que se puso B20 (15 nov 22:36), Hermes no puede abrir terminal «de inicio de sesión» y usa una normal (16 veces). | Sin daño visto (0 «orden no encontrada»), pero es un efecto lateral de B20 no documentado. |
| P3 | Ruido en registros: 428 avisos diarios por un campo inútil del hook del validador y ~100 por el proveedor Nous (no configurado). | Tapa los avisos importantes y hace más difícil diagnosticar. |
| P4 | Tras cada arranque, el cron corre antes de que haya red (7 errores de conexión a las 07:53). | El respaldo lo resolvió, pero gasta reintentos y ensucia el registro. |

## 4. Riesgos potenciales

| # | Riesgo | Nivel |
|---|---|---|
| R1 | RAM justa (11,7 GB; ~3 GB libres): 32 avisos de presión de memoria; la sesión de reposo se detiene casi siempre para liberar RAM. | Medio |
| R2 | OpenRouter con saldo −0,18 USD: los modelos gratis siguen, pero con límites bajos sin créditos. Hubo errores 503 a las 13:00. Afecta a cron, subagentes, visión y al respaldo. | Medio |
| R3 | `hermes update` puede deshacer B24 (fija edge-tts 7.2.7) y pisar parches (auditor.py, bloques E5/E6/B19 en config). Hoy nada vigila eso. | Medio |
| R4 | Claves viejas en `~/.hermes/.env.bak-*` (E0). Hermes no las ve gracias a E1, pero existen y quizá siguen activas. | Medio |
| R5 | DeepSeek 3,70 USD: al agotarse, Jarvis cae al gratis (más lento). | Bajo |
| R6 | Privacidad: los modelos gratis (Nvidia vía OpenRouter) no publican su política; la visión les envía imágenes de la pantalla :5. | Bajo (aceptado) |
| R7 | Micrófono interno al 27 %. Funcionó en la prueba, pero tiene poco margen con ruido. | Bajo |

## 5. Mejoras recomendadas

| # | Mejora | Resuelve |
|---|---|---|
| M1 | Respaldo completo y diario: actualizar en git la copia del código de Jarvis y de los scripts de Hermes (sin secretos) y copiar al disco D automáticamente. | P1, R7 del disco único |
| M2 | Vigilar los parches: el chequeo horario comprueba que E5, E6, B22, B23 y B24 y el parche del auditor siguen puestos, y avisa si una actualización los quitó. | R3 |
| M3 | Limpiar el ruido: quitar el campo inútil del hook del validador y apagar las consultas a Nous. | P3 |
| M4 | Documentar P2 como efecto conocido de B20 y vigilarlo («orden no encontrada» en el chequeo). | P2 |
| M5 | Decisiones de Walter: recargar OpenRouter (R2), E0 (R4), copia remota privada del repositorio (P1). | R2, R4 |

## Plan de corrección priorizado (espera autorización)

| Orden | Acción | Riesgo del cambio | Toca producción |
|---|---|---|---|
| 1 | **M1a** — Actualizar en git la copia de Jarvis y de los scripts de Hermes (solo dentro de `~/fable`) + respaldo inmediato al disco D. | Ninguno | No |
| 2 | **M2** — Vigilancia de parches en el chequeo horario (solo código de FABLE; con pruebas). | Bajo | No (solo el chequeo de FABLE) |
| 3 | **M1b** — Respaldo diario automático al disco D: una línea en el crontab de Walter. El encierro de Hermes no puede escribir en D. | Bajo | Sí (crontab, con su sí) |
| 4 | **M3** — Limpiar el ruido de registros (2 cambios en config.yaml, con respaldo, validador y vuelta atrás). | Bajo | Sí (config de Hermes) |
| 5 | **M4** — Documentar y vigilar el efecto de B20. | Ninguno | No |
| 6 | **M5** — Decisiones de Walter: OpenRouter, E0 y copia remota. | — | Lo decide Walter |
| 7 | Pruebas reales pendientes (sección 2), cuando Walter lo decida. | — | — |

La vigilancia de siete días sigue hasta el 23 nov, independiente de esta auditoría.

## Avance de la corrección (autorizado por Walter: pasos 1 y 2)

- **Paso 1 — HECHO 13:33.** `respaldos/sincronizar-copias.sh` (solo lee producción, escribe solo en ~/fable, se niega si ve algo con forma de clave; probado con una clave simulada). 16 archivos puestos al día: Jarvis con B14/B22/B23 y `jarvis_red.py`, scripts y config.yaml de Hermes (sin secretos), unidades y drop-ins. Respaldo al disco D `2026-11-16_1333`: 259 archivos, huellas verificadas. El detector del respaldo marcaba 4 falsos positivos (archivos con los propios patrones o claves falsas de prueba): registrados.
- **Paso 2 — HECHO 13:45.** `fable/salud/parches.py` + `chequear_parches` en el chequeo horario: avisa si falta E1, E2, E5, E6, B22, B23, B24 o el parche del vigilante, con el comando para reponerla. Probado: 7/7 simulando cada pérdida, 19/19 del chequeo, en real (todo puesto) y dentro del encierro E1 (lee la versión de edge-tts por `facts.json`).
- **Paso 3 — HECHO 13:37 (autorizado).** `respaldos/respaldo-diario.sh` en el crontab de Walter (`17 * * * *`; solo trabaja si el último respaldo tiene más de 20 h, así funciona aunque el portátil se apague de noche). Sincroniza la copia de producción, la guarda en git y respalda en D con verificación de huellas. Probado: sin forzar no hace nada; forzado → `2026-11-16_1336` íntegro. `chequear_respaldo` en el chequeo horario avisa si el último respaldo pasa de 48 h o si el respaldo falló (probado también dentro de E1). Respaldo del crontab: `~/.claude/backups/crontab.20261116-133649.pre-respaldo-diario`.
- **Paso 4 — HECHO 13:40 (autorizado).** El ruido de Nous ya había desaparecido solo con E6 (0 avisos desde las 12:33), así que no se tocó. B25 quitó la línea `matcher` del hook del validador (Hermes la ignoraba). Comprobado con el código de Hermes: el mismo hook, y 0 avisos en lugar de 1. En real: sesión 13:40 → validador ejecutado 13:40:12, 0 avisos; encierro, pantalla :5 y vigilante intactos. Vuelta atrás: `python3 -I ~/fable/propuestas/B25/hook_parche.py quitar ~/.hermes/config.yaml` + aceptar_config + reiniciar gateway (respaldo `config.yaml.20261116-133953.pre-B25`).
- **Paso 5 — HECHO 13:50.** Efecto de B20 medido: inofensivo. La terminal de Hermes hereda el PATH del servicio, con node, npm, python3, git, uv y hermes; hubo 0 «orden no encontrada» en 48 h. Documentado en trampas-conocidas. `chequear_ordenes` en el chequeo horario avisa si a Hermes le falta alguna orden; probado en real, simulado y dentro del encierro E1.
- **Paso 6, copia remota — HECHO 18:40 (autorizado).** Repositorio privado `github.com/Walas29/fable`. Se sube con una llave SSH propia (`~/.ssh/fable_github`, *deploy key* que solo sirve para ese repositorio). Hermes no la ve porque E1 oculta `~/.ssh`. Se detectó que la sesión de `gh` (clave en el llavero, con acceso a todos los repositorios) sí era legible desde el encierro E1 por D-Bus: se cerró tras crear el repositorio y se comprobó desde E1 que ya no hay clave que leer. Verificado: un clon nuevo es idéntico archivo por archivo (261) y tiene 119 commits. `respaldo-diario.sh` sube después del respaldo en D. Si la subida falla, el respaldo en D vale igual, queda PROBLEMA (lo avisa el chequeo horario) y se reintenta cada hora. Probado con la subida rota a propósito y con el reintento.
- Pendiente del plan: 6 (decisiones de Walter: OpenRouter, E0) y 7 (pruebas reales cuando Walter quiera).
