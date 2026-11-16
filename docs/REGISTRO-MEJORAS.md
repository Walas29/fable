# Registro de mejoras de FABLE

Metodología permanente (directriz de Walter, 16 nov 2026): CONSERVAR → INVESTIGAR → MEJORAR → PROBAR → IMPLEMENTAR → VERIFICAR.
Sin permiso: lo rutinario, probado, reversible y con respaldo. Con permiso: lo irreversible, borrar datos o respaldos, claves,
bajar la seguridad, gastos, acciones externas, cambios grandes en el equipo.
Estados: **identificada** → **probada** → **implementada** (o **revertida**).

| Fecha | Mejora | Estado | Resultado / evidencia | Reversión |
|---|---|---|---|---|
| 16 nov | Subagentes gratis (E5) | implementada | hijo en Lightning gratis, ~20 s, resultado correcto | `subagentes.sh deepseek` |
| 16 nov | Modo sin internet en Jarvis (B22) | implementada | 8/8 pruebas, Jarvis reabierto con el código nuevo; sin probar con el wifi apagado | `modo-sin-red.sh revertir <respaldo>` |
| 16 nov | Vigilancia de seguridad cada hora | implementada | pasada real de las 10:00 avisó; falso positivo corregido | `git revert` en ~/fable |
| 16 nov | Encierro del gateway (E1) | implementada | vigilante, reposo, navegador y chequeo de las 11:00 (OK, 0 hallazgos) funcionan encerrados | `encierro.sh quitar` |
| 16 nov | Pantalla propia (E2) | implementada | gateway en :5 y encerrado; cua-driver ve solo esa pantalla; vigilante 11:11 sin alarma | `pantalla.sh escritorio` |
| 16 nov | Revisión fase 2 de Jarvis (7 frentes) | probada | voz sin red, modelo local, integración y cron OK; muertes -15 = diseño de presencia; nada que cambiar | — |

| 16 nov | B23: Jarvis devuelve el sonido por nombre de programa | implementada | causa raíz del Chrome mudo; 6/6 con pactl simulado (el original falla el caso real); Jarvis reabierto 12:19 | `python3 propuestas/B23/aplicar_audio.py quitar` + reabrir Jarvis (respaldo `~/.claude/backups/jarvis_voz.py.20261116-121851.pre-B23`) |
| 16 nov | Vigilante del audio de Chrome (cada hora, en el chequeo) | implementada | 6/6 pruebas, 19/19 del chequeo; pactl conecta dentro del encierro E1 | quitar `chequear_audio` de la lista en chequeo.py (respaldo `~/.claude/backups/chequeo.py.*.pre-audio`) |
| 16 nov | E6: visión de Hermes con modelo gratis (nemotron-3.5-super-vl:free) | implementada 12:33 (autorizada) | prueba real por la vía de Jarvis: Hermes usó vision_analyze y describió bien la imagen (43 s); encierro, pantalla :5 y vigilante intactos. lista blanca de producción sincronizada 12:37, validador rc=0 | `bash ~/fable/vision.sh quitar` |
| 16 nov | B24: voz propia de Hermes (edge-tts 7.2.7 → 7.3.1) | implementada 12:42 (autorizada) | prueba real: text_to_speech de Hermes devolvió success y un MP3 de 20 KB con Edge; encierro y pantalla :5 intactos; causa del 403: Microsoft cambió el token («1-» → «2-»); 7.3.1 da voz con el Python de Hermes; instalador probado en entorno temporal (actualizar/repetir/revertir; revertir reproduce el 403); sin internet, desde la caché de uv | `bash ~/fable/voz-hermes.sh revertir` |
| 16 nov | Cierre de pendientes: E3 horario, respaldo de subagentes, H3, reintentos, B4 | cerradas | E3 ya integrado en el chequeo horario (13:00 OK); cadena de subagentes resuelta con el código real; H3/reintentos/B4 sin necesidad demostrada | — |
| 16 nov | Auditoría pasos 1–2: copia de producción al día + respaldo D; vigilancia de correcciones cada hora | implementada | sincronizador probado (rechaza claves); D 2026-11-16_1333 íntegro; parches 7/7, chequeo 19/19, funciona dentro de E1 | quitar `chequear_parches` de la lista en chequeo.py (respaldo `~/.claude/backups/chequeo.py.*.pre-parches`) |
| 16 nov | Auditoría paso 3: respaldo diario automático + aviso si se detiene | implementada | forzado → D 2026-11-16_1336 íntegro; aviso probado (viejo, fallo, sin disco) y dentro de E1 | quitar la línea de `crontab -e` (respaldo `crontab.20261116-133649.pre-respaldo-diario`) |
| 16 nov | Auditoría paso 4 / B25: ruido de registros | implementada | Nous: 0 desde E6 (sin cambio); hook: 0 avisos y el validador sigue corriendo (13:40:12) | `hook_parche.py quitar` (respaldo `config.yaml.20261116-133953.pre-B25`) |
| 16 nov | Auditoría paso 5: efecto de B20 documentado y vigilado | implementada | terminal sin login inofensiva (PATH completo, 0 órdenes faltantes en 48 h); aviso probado en real, simulado y dentro de E1 | quitar `chequear_ordenes` de la lista (respaldo `chequeo.py.*.pre-ordenes`) |

## Revertidas
- 16 nov 10:40 — primer intento de E1: vuelta atrás automática por un fallo de mi comprobación del cron (no del encierro). Corregido y reinstalado a las 10:42.

- 16 nov 18:40 — Copia remota privada (autorizada): repo `Walas29/fable`, deploy key SSH solo para ese repo, subida dentro del respaldo diario con reintento horario. Se cerró la sesión amplia de gh porque E1 la dejaba leer por D-Bus. Verificado con un clon y desde E1.

## Próximas oportunidades (identificadas, sin empezar)
- Apagar la telemetría de cua-driver (privacidad; un comando, reversible).
- El vigilante de Hermes está en solo lectura dentro del encierro: revisar si conviene vigilar también los drop-ins (hoy solo vigila servicios nuevos).
