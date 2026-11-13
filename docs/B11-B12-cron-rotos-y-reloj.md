# B11 y B12 — cron de vigilancia rotos y reloj adelantado (13 nov 2026)

## B11 — `auditor`, `revision-diaria` (y pronto `autoevaluacion-semanal`) fallan por `import yaml`

**Hecho comprobado:**
- Las 21 salidas guardadas de `auditor` desde el **12 nov 12:40** fallan con `ModuleNotFoundError: No module named 'yaml'`; las 29 anteriores, hasta las 12:30, están bien.
- `revision-diaria` también da error con `yaml`. `resumen_semanal.py` (`autoevaluacion-semanal`) importa `yaml`: fallará el 15 nov.
- Hermes lanza los scripts de cron con el Python de su venv seleccionada (`cron/scheduler_script.py::_posix_cron_script_argv` → `project_python`). Ni ese Python, ni el empaquetado, ni ninguna de las 3 venv traen PyYAML.
- Consecuencia: **desde el 12 nov a las 12:40 el auditor no vigila nada** (gasto, cambios de config/.env, puertos, servicios, uso desbocado).

**Causa (inferencia fuerte, por correlación de fechas y por el mapa de rutas del 12 nov 13:14):**
- La prueba A6 de FABLE (12 nov, 12:34:46–56) hizo que Hermes **re-materializara** su Python empaquetado en `~/.hermes/tools/python-3.14.7…`. Las fechas de `bin/`, `lib/`, `share/` y `facts.json` caen en ese intervalo.
- La copia anterior quedó como `~/.hermes/tools/.previous-python-…`: aparece en el PATH del gateway viejo (PID 1655) en `fable/salud/informes/mapa-rutas-hermes-2026-11-12_1314.md` y hoy ya no existe.
- Esa copia anterior tenía PyYAML instalado a mano; la limpia, no.
- **Error de FABLE:** lo causé yo con A6; no lo detecté hasta hoy (ya figuraba en la trampa #22, pero no lo relacioné con los cron).

**Arreglo propuesto (`propuestas/B11/b11.sh`):**
- En los 3 scripts, `import yaml` pasa a: si existe PyYAML lo usa; si no, usa `hermes_yaml`, el cargador del propio Hermes.
- Comprobado: sobre `config.yaml` da **exactamente el mismo resultado** que PyYAML (5 614 bytes idénticos en JSON).
- No instala nada. Instalar PyYAML en el Python de Hermes se perdería en la próxima re-materialización, y sería instalar una dependencia.
- Restaura `congelado: true` en `auditor_state.json` mientras `sesion-reposo` siga pausada. El `--aceptar` de B9 borró esa marca, y sin ella el auditor revivido daría una alarma falsa ("sesion-reposo está pausada") y repetiría la pausa. Con `--sin-congelado` se omite esta restauración.

**Pruebas sobre copias (13 nov):**
- Sin autorización → código 2. Reaplicar → código 3 (no duplica).
- Aplicar: 7/7 comprobaciones bien, con compilación en el Python real de los cron.
- **Control negativo:** el auditor original, con el Python de los cron y el `sys.path` del bootstrap de Hermes, da `No module named 'yaml'`, igual que en producción.
- **Reparado:** corre en silencio y sin llamadas a `hermes`, porque no hay riesgo de gasto ni cambios.
- Revertir: los 3 scripts y el estado quedan idénticos en contenido y permisos.
- Producción intacta durante todas las pruebas (sha256).

```bash
bash ~/fable/propuestas/B11/b11.sh --analizar
FABLE_B11_OK=1 bash ~/fable/propuestas/B11/b11.sh --aplicar
bash ~/fable/propuestas/B11/b11.sh --revertir ~/.claude/backups/scripts-hermes.<fecha>.pre-B11.tar.gz
```

- No requiere reiniciar nada.
- Confirmación final: la siguiente ejecución del cron `auditor` debe quedar `last_status: ok`. **Ojo con B12:** hoy esa ejecución no llega hasta las 10:20.
- Para no esperar, se puede forzar una ejecución en el próximo ciclo del planificador:
  ```bash
  hermes cron run d35fc1f2ca80
  ```
  Después, `hermes cron list` (o `jobs.json`) debe mostrar `last_status: ok` para `auditor`.

## B12 — El equipo arranca con el reloj 5 h adelantado (no lo puede hacer FABLE)

**Hecho comprobado:**
- `timedatectl` muestra `RTC time` = hora UTC, pero `RTC in local TZ: yes`. Cada arranque lee la hora UTC como si fuera la de Bogotá, así que empieza 5 h adelantado.
- El NTP lo corrige minutos después, hacia atrás. Hoy: arranque a las "10:13", corrección a las 05:13.
- Ocurre en los últimos 3 arranques: en `journalctl --list-boots` cada uno empieza a una hora posterior a la de su fin.

**Efecto en Hermes:**
- Comprobado: los cron que corren al arrancar quedan con `last_run` y `next_run` en la hora falsa. Hoy `auditor` y `limpiar-navegadores` tienen `next_run = 10:20` y eran las 07:21.
- Inferencia, pendiente de confirmar a las 10:20: hasta esa hora no correrán. Tras cada arranque, unas 5 h sin auditor y sin limpieza de navegadores.
- La hora falsa también se cuela en registros y nombres de archivo.

**Arreglo (lo hace Walter; es configuración del sistema):**
```bash
timedatectl set-local-rtc 0
```
- Debe aparecer: `RTC in local TZ: no` y la hora local correcta. No hace falta reiniciar.
- **Riesgo:** si en este equipo también arranca **Windows**, Windows quiere el reloj de hardware en hora local, y su hora quedaría 5 h corrida. En ese caso, avisar antes: hay un ajuste equivalente en Windows (`RealTimeIsUniversal`). En el arranque no se ve ninguna entrada de Windows; el disco D tiene `$RECYCLE.BIN`, lo que puede ser de otro equipo.
- **Verificar en el próximo arranque:** `journalctl --list-boots` debe mostrar inicio < fin, y no debe aparecer "Clock change detected" con salto hacia atrás.

## Estado de B11: APLICADO (13 nov 2026, 07:49) — autorización de Walter: "Sí, aplica B11"
- **Primer intento (v1, 07:44) FALLÓ:** el import de respaldo era `hermes_yaml` y la ejecución real dio `No module named 'hermes_yaml'`. **Error de método mío:** probé con el Python de la venv (lo que sugiere el código de Hermes), pero en este equipo Hermes lanza los cron con su Python **base** (`~/.hermes/tools/python-…/bin/python3`), que no tiene `hermes_yaml` ni `ruamel`. Mi "control negativo" daba el mismo mensaje con el intérprete equivocado. Producción quedó como estaba (mismo fallo), sin daño nuevo.
- **v2 (07:49):** revertí con el respaldo y apliqué el arreglo corregido: `yaml_compat.py` junto a los scripts (PyYAML → hermes_yaml → `/usr/bin/python3` con el `python3-yaml` del sistema, vía JSON). Probado antes sobre copias con el Python base: control v1 reproduce el error exacto de producción; v2 corre en silencio; resultado idéntico a PyYAML (5 614 bytes).
- **Prueba real:** el planificador del gateway ejecutó `auditor` a las **07:50:06 → `last_status: ok`**, salida en silencio (sin riesgos), sin aviso en el buzón, `congelado: true` conservado, `sesion-reposo` sigue pausada. Próxima ejecución 08:00 (el `hermes cron run` de la v1 además re-encarriló el horario, que estaba en 10:20 por B12).
- **Pendiente de ver:** `revision-diaria` corre mañana 14 nov 08:00 y `autoevaluacion-semanal` el 15 nov 09:00; usan el mismo import (comprobado que cargan), pero su ejecución completa aún no se ha visto.
- **Rollback:** `bash ~/fable/propuestas/B11/b11.sh --revertir ~/.claude/backups/scripts-hermes.20261113-074945.pre-B11.tar.gz`
- Dependencia nueva a vigilar: el paquete `python3-yaml` del sistema (si se desinstalara, vuelve el fallo; el chequeo de salud lo detectaría como CRÍTICO).
