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

## B9 — Gemini gratis fuera del primer fallback  (prioridad 2, privacidad)

**Qué:** `fallback_providers` de `~/.hermes/config.yaml` (línea ~2400) pone `gemini-3.8-flash` primero. Términos oficiales del nivel gratis: Google usa prompts/respuestas para mejorar productos y pueden revisarlos humanos. Hermes maneja datos de negocio y una bóveda con acceso a dinero real.
**Respaldo:** `cp -p ~/.hermes/config.yaml ~/.claude/backups/config.yaml.$(date +%Y%m%d-%H%M%S).pre-B9`
**Instalar (edición manual del bloque, dejando Groq primero y Gemini último):**
```yaml
fallback_providers:
  - provider: custom:groq
    model: qwen/qwen3.8-27b
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
  - provider: gemini
    model: gemini-3.8-flash
```
Antes, Walter activa **Zero Data Retention** en console.groq.com → Data Controls (ajuste de su cuenta; FABLE no puede hacerlo).
**Aplicar:** Hermes relee `config.yaml` al reiniciar el gateway: `systemctl --user restart hermes-gateway` (corta turnos en curso; hacerlo con Hermes ocioso). El `auditor` avisará "config.yaml cambió" y congelará `sesion-reposo` si no está ya congelada: después, `hermes-reanudar` o `python3 ~/.hermes/scripts/auditor.py --aceptar` para aceptar el nuevo estado como bueno.
**Verificar:** `hermes status` muestra el modelo principal; `grep -n -A6 '^fallback_providers' ~/.hermes/config.yaml` muestra el orden nuevo; una pregunta por Jarvis responde.
**Rollback:** restaurar el respaldo y reiniciar el gateway.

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
**Preparación (Nivel 0, ya hecha):** `chequeo.py` probado; salida en `fable/salud/informes/`.
**Instalar:** los scripts de cron deben vivir en `~/.hermes/scripts/` y no aceptan argumentos → crear un envoltorio ahí, con respaldo del directorio:
```bash
cp -p ~/fable/propuestas/B7/salud_fable_jarvis.py ~/.hermes/scripts/
hermes cron add --name salud-fable --schedule "0 * * * *" --script salud_fable_jarvis.py --deliver local --no-agent
```
(sintaxis exacta de `hermes cron add` ⏳ confirmar con `hermes cron add --help` antes de ejecutar; el envoltorio se escribe en la fase 2 sobre el patrón de `buzon_jarvis.py`).
**Verificar:** `hermes status` → "7 active"; a la hora, aparece un aviso en `~/.openjarvis/avisos/` solo si hay ATENCIÓN/CRÍTICO.
**Rollback:** `hermes cron remove <id>` y borrar el envoltorio.

## B4 — Una sola fuente para la clave del api_server  (prioridad 5)

**Qué:** `~/.openjarvis/hermes.env` duplica `API_SERVER_KEY` de `~/.hermes/.env`. La versión propuesta de `hermes_cliente.py` lee la clave de `~/.hermes/.env` si `hermes.env` no la trae.
**Archivos:** `~/fable/propuestas/B4/hermes_cliente.py` y `cambio.diff` (compila ✅).
**Respaldo:** `cp -p ~/.openjarvis/hermes_cliente.py ~/.openjarvis/hermes.env ~/.claude/backups/` (con sufijo de fecha).
**Instalar:** copiar `hermes_cliente.py`; dejar `hermes.env` solo con `HERMES_API_URL=` (quitar la línea de la clave). Reiniciar Jarvis: cerrar su terminal y relanzar `bash ~/.openjarvis/jarvis.sh` (o reiniciar sesión gráfica).
**Verificar:** en la terminal de Jarvis, "Hermes disponible"; una orden por voz o Telegram llega a Hermes.
**Rollback:** restaurar los dos archivos y relanzar Jarvis.
**Nota:** `~/.hermes/.env` es 600 y Jarvis corre como el mismo usuario: puede leerlo. No se copia ni se imprime la clave.

## B3 — STT de Hermes en local (faster-whisper)  (prioridad 6)

**Qué:** `stt.provider: "groq"` → `"local"`. `faster-whisper 1.2.1` ya está en el Python de Hermes. Valores admitidos por Hermes: `local | groq | openai | mistral | elevenlabs | deepinfra | xai`.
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

## B10 — config-validator v2 (costo cero y privacidad reales)  (prioridad 2, junto a B9)

**Qué:** el validador actual acepta cualquier modelo de Groq por ser `custom`, no mira `stt`/`tts`/`delegation`/`cron`, y su alerta no llega a nadie (Hermes parsea el stdout del hook como JSON). La v2 valida 11 rutas contra `lista-blanca.json` con evidencia fechada, separa costo de privacidad y entrega por `{"context"}` + buzón de Jarvis + log. 24 pruebas. Contra la config real: 8 fallos (6 Groq no verificado, 2 Gemini entrena).
**Detalle e instalación:** `docs/config-validator-auditoria.md` §6. **Rollback:** restaurar `validate.py.pre-B10`.

## B8 — MCP canva  (prioridad 9, ruido)

**Qué:** falla OAuth no interactivo en cada arranque del gateway.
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
