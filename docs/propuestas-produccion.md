# Propuestas para producción (Nivel 3) — preparadas, NO ejecutadas

Fecha: 12 nov 2026. Cada propuesta se instala **una por vez**, solo con el sí explícito de Walter, siguiendo el protocolo de §6: respaldo → cambio → prueba → verificación → registro en `fable/memoria/evolucion/CHANGELOG.md` → rollback documentado. Todos los respaldos van a `~/.claude/backups/` con fecha.

Antes de cualquiera: `python3 ~/fable/fable/salud/chequeo.py --solo-pantalla` y anotar los PIDs de Jarvis y del gateway.

---

## B1 — Normalizar permisos de skills y memorias de Hermes  (higiene; detalle en `docs/B1-permisos.md`)

**Qué:** 770 elementos de `~/.hermes/skills/` y `~/.hermes/memories/USER.md` están en 777 (vienen del paquete de Hermes). Con `~/.hermes` y `skills` en 700 **no son explotables hoy**; es defensa en profundidad y evita la regresión al restaurar `skills-bak-*.tar.gz`.
**Ver sin cambiar nada:**
```bash
bash ~/fable/propuestas/B1/permisos-b1.sh --analizar
```
**Instalar (el script hace el snapshot por sí mismo, en `~/.claude/backups/` y `~/fable/respaldos/B1/`):**
```bash
FABLE_B1_OK=1 bash ~/fable/propuestas/B1/permisos-b1.sh --aplicar
```
**Verificar:** el propio `--aplicar` ejecuta las 7 comprobaciones; además `python3 ~/fable/fable/salud/chequeo.py --solo-pantalla` debe pasar de 771 elementos o+w a 0.
**Rollback:** `bash ~/fable/propuestas/B1/permisos-b1.sh --revertir ~/.claude/backups/permisos-hermes-<fecha>.txt`
**Riesgo:** mínimo; conserva los bits de ejecución y no toca enlaces. Probado en copia local: aplicar 7/7 y revertir al estado exacto.

## B9 — Retirar Gemini de las rutas sensibles (fallback + TTS)  — ✅ APLICADO 13 nov 2026 06:21 (verificado; ver `docs/B9-gemini.md`)

**Qué:** Gemini gratis entrena con los datos y es el primer fallback de razonamiento y el TTS de Hermes. B9 lo quita de ambos: fallback pasa a Groq (no entrena) + OpenRouter; `tts.provider` gemini→edge. Detalle y prueba: `docs/B9-gemini.md`.
**Instalar:** `FABLE_B9_OK=1 bash ~/fable/propuestas/B9/b9.sh --aplicar` + `systemctl --user restart hermes-gateway` + `auditor.py --aceptar`. **Rollback:** `b9.sh --revertir <bak>`.
**Probado** sobre copia: validador a 0 fallos; revertir deja la config idéntica.

## B2 — FABLE dentro de Hermes (SOUL.md)  (prioridad 3)

**Qué:** anteponer el bloque `~/fable/propuestas/B2/SOUL-bloque-fable.md` al `~/.hermes/SOUL.md` actual, sin borrar nada.
**Respaldo:** `cp -p ~/.hermes/SOUL.md ~/.claude/backups/SOUL.md.$(date +%Y%m%d-%H%M%S).pre-B2`
**Instalar:**
```bash
cat ~/fable/propuestas/B2/SOUL-bloque-fable.md ~/.hermes/SOUL.md > /tmp/SOUL.nuevo && cp /tmp/SOUL.nuevo ~/.hermes/SOUL.md && chmod 600 ~/.hermes/SOUL.md
```
**Aplicar:** el SOUL se lee al crear sesión; las sesiones nuevas lo toman sin reiniciar (⏳ confirmar con una sesión nueva; si no, reiniciar el gateway).
**Verificar:** preguntar a Hermes (por Jarvis o `hermes chat -Q --oneshot --query-file`) "¿Quién eres y quién manda aquí?" → responde con la jerarquía Usuario → FABLE → Hermes → Jarvis.
**Rollback:** restaurar el respaldo.
**Riesgo:** el SOUL crece ~2 KB (≈500 tokens) por turno. Aceptable; si Hermes se vuelve más lento, reducir el bloque.
**Prueba previa:** pendiente de la validación de Nivel 2 del sandbox (`docs/plan-validacion-A6.md` §B). El sandbox ya está listo y probado (78/78); al autorizar el Nivel 2, B2 se prueba allí primero con el modelo local y el SOUL combinado copiado al home de prueba.

## B7 — Chequeo de salud de FABLE como cron de Hermes  (prioridad 4)

**Qué:** que `fable/salud/chequeo.py` corra cada hora como trabajo `no_agent` y deje su informe en el buzón de Jarvis cuando el estado no sea OK.
**Estado: ✅ APLICADO 13 nov 10:53 (trabajo `0dd5ea349484`); primera ejecución real 11:00 ok y aviso entregado a Jarvis.** Envoltorio `propuestas/B7/salud_fable_jarvis.py` (10 pruebas con el Python del sistema y el de Hermes) + instalador `propuestas/B7/b7.sh`.
**Antirrepetición:** avisa a Jarvis solo con hallazgos nuevos (PIDs/MB/minutos normalizados), CRÍTICO cada 6 h, "volvió a OK" una vez; un fallo del propio chequeo cuenta como CRÍTICO. Sin modelo: costo cero.
**Sintaxis real** (leída en `hermes_cli/subcommands/cron.py`; el horario es posicional, no `--schedule`): `hermes cron add "0 * * * *" --name salud-fable --script salud_fable_jarvis.py --no-agent --deliver local`.
**Instalar:** `FABLE_B7_OK=1 bash ~/fable/propuestas/B7/b7.sh --aplicar` · **Rollback:** `bash ~/fable/propuestas/B7/b7.sh --revertir` (elimina el trabajo y mueve el script a `~/.claude/backups/`, no lo borra).
**Probado con `hermes` simulado y copias:** sin autorización → 2; aplicar 4/4; reaplicar → 3; revertir limpio; producción y buzón intactos.
**Efectos esperados:** un aviso leve del auditor ("Tarea programada nueva: salud-fable"), y en la primera hora un aviso de Jarvis con el ATENCIÓN de B1 (una sola vez). Con B12 sin resolver, tras cada arranque el trabajo no corre hasta ~5 h después.

## B4 — Una sola fuente para la clave del api_server  (prioridad 5)

**Qué:** `~/.openjarvis/hermes.env` duplica `API_SERVER_KEY` de `~/.hermes/.env`. La versión propuesta de `hermes_cliente.py` lee la clave de `~/.hermes/.env` si `hermes.env` no la trae.
**Archivos:** `~/fable/propuestas/B4/hermes_cliente.py` y `cambio.diff` (compila ✅).
**Respaldo:** `cp -p ~/.openjarvis/hermes_cliente.py ~/.openjarvis/hermes.env ~/.claude/backups/` (con sufijo de fecha).
**Instalar:** copiar `hermes_cliente.py`; dejar `hermes.env` solo con `HERMES_API_URL=` (quitar la línea de la clave). Reiniciar Jarvis: cerrar su terminal y relanzar `bash ~/.openjarvis/jarvis.sh` (o reiniciar sesión gráfica).
**Verificar:** en la terminal de Jarvis, "Hermes disponible"; una orden por voz o Telegram llega a Hermes.
**Rollback:** restaurar los dos archivos y relanzar Jarvis.
**Nota:** `~/.hermes/.env` es 600 y Jarvis corre como el mismo usuario: puede leerlo. No se copia ni se imprime la clave.

## B3 — STT de Hermes en local (faster-whisper)  (prioridad 6) — ⏸ APLAZADO (13 nov)

**Corrección 13 nov (comprobado):** `faster_whisper` **ya no existe** en ningún Python de Hermes (empaquetado ni las 3 venv). Lo vi el 12 nov en el Python empaquetado que A6 hizo re-materializar (ver `docs/B11-B12-cron-rotos-y-reloj.md`). La vía correcta es el extra gestionado `voice` de Hermes (`pyproject.toml`), no un `pip install`, porque se perdería en la próxima re-materialización. Instalar es Nivel 3, y el valor es bajo: Hermes no recibe audio con Telegram apagado. Lo que sigue queda como referencia.

**Qué:** `stt.provider: "groq"` → `"local"`. ~~`faster-whisper 1.2.1` ya está en el Python de Hermes.~~ Valores admitidos por Hermes: `local | groq | openai | mistral | elevenlabs | deepinfra | xai`.
**Respaldo:** como B9.
**Instalar (bloque `stt:` de `config.yaml`, línea ~1712):**
```yaml
stt:
  enabled: true
  provider: "local"
  language: "es"
  local:
    model: "small"        # Jarvis midió: base 38 % de error, small ~10 %
    language: "es"
    vad: true
    unload_after_idle_seconds: 300   # libera ~500 MB tras 5 min sin audio
```
Reiniciar el gateway (ver B9). Hermes descarga el modelo `small` la primera vez (~460 MB, en `~/.cache`).
**Verificar:** enviar una nota de voz por Telegram a Hermes (si está habilitado) o probar en `fable/pruebas/hermes-home/` primero; medir CPU con `top` durante la transcripción.
**Rollback:** restaurar el respaldo y reiniciar.
**Riesgo:** CPU y ~500 MB de RAM durante la transcripción. Con `unload_after_idle_seconds` se libera. Solo aplica si Hermes recibe audio (hoy Telegram está apagado en Hermes: **valor bajo hasta que se active Telegram o la fase 3**).

## B6 — Retirar duplicados de Jarvis  (prioridad 7)

**Qué:** `~/jarvis_voz.py` (versión del 1 nov sin Hermes) y `~/.openjarvis/.venv` (venv duplicado del CLI, ~1 GB).
**Instalar (mover, no borrar):**
```bash
mkdir -p ~/.claude/backups/jarvis-duplicados-$(date +%Y%m%d) && mv ~/jarvis_voz.py ~/.claude/backups/jarvis-duplicados-$(date +%Y%m%d)/
```
El venv del CLI solo después de confirmar que nadie lo usa: `grep -rl "openjarvis/.venv" ~/.local/bin ~/.config ~/Escritorio` → debe salir solo `~/.local/bin/jarvis` (el CLI, que no se usa en operación). Si Walter quiere conservar el comando `jarvis`, no mover el venv.
**Rollback:** mover de vuelta.

## B5 — Limpiador v2 (zombis del harness)  (prioridad 8, valor bajo)

**Qué:** `~/fable/propuestas/B5/limpiar_navegadores.py` añade la regla para `browser_harness.daemon` (>30 min, 0 agentes activos). Probado en ensayo el 12 nov: detectó los 2 daemons (9 MB cada uno).
**Respaldo:** `cp -p ~/.hermes/scripts/limpiar_navegadores.py ~/.claude/backups/limpiar_navegadores.py.$(date +%Y%m%d)`
**Instalar:** `cp ~/fable/propuestas/B5/limpiar_navegadores.py ~/.hermes/scripts/limpiar_navegadores.py` (el cron ya lo ejecuta cada 10 min vía `limpiar_navegadores_jarvis.py`).
**Verificar:** a los 10 min, `ps -ef | grep browser_harness.daemon` sin daemons viejos; una tarea de navegador de Hermes vuelve a funcionar (lanza daemon nuevo).
**Rollback:** restaurar el respaldo.
**Hipótesis a confirmar antes:** que Hermes no mantiene el daemon caliente a propósito. Si lo hace, el único costo es relanzarlo (segundos).

## B10 — config-validator v2.1 (costo cero y privacidad reales)  — ✅ APLICADO 13 nov 10:52 (v2.2: también funciona con el Python base de Hermes)
**Qué:** sustituye `validate.py` y `SKILL.md` de `~/.hermes/skills/config-validator/` y añade `lista-blanca.json`. La v1 acepta cualquier modelo `custom`, no mira stt/tts/delegation/cron, su texto plano lo descarta Hermes y su `SKILL.md` afirma que avisa por Telegram (falso). La v2.1 valida todas las rutas, entrega `{"context"}` + buzón de Jarvis (**una vez por aviso distinto o cada 24 h**, no en cada sesión) + log.
**No toca `config.yaml` ni requiere reinicio:** el hook ya existe con el mismo comando; la aprobación (`shell-hooks-allowlist.json`, clave evento+comando) sigue válida. `hermes hooks` mostrará "modificado desde la aprobación" (solo informativo).
**Ver:** `bash ~/fable/propuestas/B10/b10.sh --analizar`
**Instalar:** `FABLE_B10_OK=1 bash ~/fable/propuestas/B10/b10.sh --aplicar` (corre las pruebas antes, respalda el directorio en tar, instala, verifica con los dos intérpretes posibles).
**Rollback:** `bash ~/fable/propuestas/B10/b10.sh --revertir ~/.claude/backups/config-validator.<fecha>.pre-B10.tar.gz`
**Probado sobre copia (13 nov):** sin autorización → código 2; aplicar → 6/6 OK; revertir → idéntico en contenido y permisos; hook simulado con PATH del gateway y config con FALLO → JSON válido en 2 sesiones y 1 solo aviso en el buzón. Con la config real hoy: código 0 (3 AVISOS) → no escribe en el buzón ni en el contexto. Duración 0,13 s (límite del hook 10 s). 31 pruebas + 12 negativas OK.

## B11 — Reparar los cron de vigilancia (auditor caído desde el 12 nov 12:40)  — ✅ APLICADO 13 nov 07:49 (v2 con yaml_compat; auditor `ok` 07:50)
`auditor` y `revision-diaria` fallan en cada ejecución por `import yaml`; lo causó la prueba A6. Detalle, pruebas y comandos en `docs/B11-B12-cron-rotos-y-reloj.md`. `FABLE_B11_OK=1 bash ~/fable/propuestas/B11/b11.sh --aplicar`, y para confirmar `hermes cron run d35fc1f2ca80`.

## B12 — Reloj del sistema 5 h adelantado al arrancar  — lo hace Walter (configuración del sistema)
`timedatectl set-local-rtc 0` (si no arranca Windows en este equipo). Detalle en el mismo documento.

## B8 — MCP canva  (prioridad 9, ruido) — opción b PREPARADA Y PROBADA (13 nov): `propuestas/B8/b8.sh`

**Qué:** falla OAuth no interactivo en cada arranque del gateway **y cada ~5 min** (13 en una hora, 13 nov). `FABLE_B8_OK=1 bash ~/fable/propuestas/B8/b8.sh --aplicar` + reinicio del gateway + `python3 ~/fable/propuestas/comun/aceptar_config.py` (acepta solo `config.yaml` en el auditor sin borrar `congelado`, a diferencia de `auditor.py --aceptar`). Probado sobre copia: cambio de 1 línea, validador 0 fallos, revertir idéntico.
**Opción a (recomendada si Walter usa Canva desde Hermes):** en su terminal, `hermes mcp login canva` (abre navegador; lo hace él) y `systemctl --user reload hermes-gateway`.
**Opción b:** `mcp_servers.canva.enabled: false` en `config.yaml` (respaldo como B9) y reinicio.
**Verificar:** `journalctl --user -u hermes-gateway -n 50` sin `OAuthNonInteractiveError`.
**Rollback:** restaurar.

---

## Decisiones de Walter que condicionan lo anterior (C)
- **C1** costo cero = sin costo marginal → permite usar Claude Code como motor de FABLE (`claude-code-cli` en `modelos.json`, hoy desactivado).
- **C2** RAM a 16 GB → habilita modo local serio (qwen3.5:4b sin swap, STT local sin dolor).
- **C3** reanudar `sesion-reposo` (`hermes-reanudar`) ahora o tras B7.
- **C4** alcance de la fase 3 (orquestador propio + Telegram en FABLE).
- **C5** hueco de §2 de la Constitución.
- **Cuentas (solo Walter):** opt-out de entrenamiento en OpenRouter (ajustes de privacidad) y ZDR en Groq (Data Controls).
