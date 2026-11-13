# Auditoría y corrección del config-validator de Hermes

> **Actualizado el 13 nov 2026:** la clasificación de Groq de este documento ("no verificado como gratuito") era un **error mío**: la página oficial tiene una pestaña *Free Plan Limits* que cubre `qwen/qwen3.8-27b` y Whisper. Corrección, límites Free/Developer, análisis de bloqueo real y pruebas negativas en **`docs/config-validator-dictamen-2.md`**. Las cifras de §4 (8 fallos) pasan a 2 fallos + 8 avisos.

Fecha: 12 nov 2026 · Auditor: FABLE 5.1 (Claude Code) · Estado: **CORREGIDO, PENDIENTE DE AUTORIZACIÓN** (instalar en `~/.hermes` es Nivel 3).
Entregables: `propuestas/config-validator/validate.py` (v2), `lista-blanca.json`, `test_validate.py` (24 pruebas), `evidencia/` (ejecución contra la configuración real). Original conservado en `hermes/skills/config-validator/validate.py`.

## 1. Qué hace mal el validador actual (v1, 30 oct 2026) — hechos comprobados

| # | Punto de Walter | Fallo en v1 (línea) | Corrección en v2 |
|---|---|---|---|
| 1 | No aceptar cualquier modelo de Groq por ser `custom` | `FREE_PROVIDERS = {"custom:groq","groq"}` acepta **cualquier** modelo (l. 13, 22-23). Página oficial de modelos: `qwen/qwen3.8-27b` es **preview con precio $0,80/$4,00 por 1M tokens**; Whisper $0,04/h. Ninguna página pública de Groq documenta un plan Free ni qué modelos cubre | Groq = `costo: no-verificado` → **FALLO** en las 6 rutas que lo usan hasta que Walter aporte evidencia de su cuenta |
| 2 | Listas blancas explícitas con evidencia y fecha | Listas en el código, sin fuente por modelo; Gemini "verificado 30-oct" sin cita; OpenRouter por sufijo `:free` sin lista | `lista-blanca.json`: 16 proveedores, modelo a modelo, con `costo`, `privacidad`, `verificado`, `fuente`; evidencia vence a los 60 días (FALLO "revalidar") |
| 3 | Validar `model.default` y `model.provider` juntos | Solo mira `model.default`; ignora `model.provider` y `model.base_url` (l. 39-41) | Resuelve proveedor + host + modelo conjuntamente; `gemini-3.8-flash` declarado en `openrouter` falla (prueba `test_proveedor_y_modelo_se_validan_juntos`) |
| 4 | Todas las rutas de inferencia | Solo principal, fallbacks y 9 auxiliares. **No mira** `stt` (Groq), `tts` (Gemini), `delegation` (subagentes), `cron`, `memory`, `moa`, `providers.*.default_model`, `jobs.json` | 11 rutas auditadas en la config real (ver §4) + rastreo genérico de cualquier `model`/`provider` fuera de las rutas conocidas |
| 5 | Configuraciones desconocidas → fallar seguro | Proveedor desconocido con modelo `:free` **pasa**; auxiliar desconocida se ignora | Proveedor/host desconocido → FALLO "NO AUTORIZADO"; `auxiliary.<x>` desconocida → FALLO; clave `model` en sitio no previsto → FALLO "ruta DESCONOCIDA" |
| 6 | YAML inválido, archivo ausente, dependencias | `open()` + `yaml.safe_load` sin manejo → traza; `import yaml` falla con el Python de Hermes (sin PyYAML en el venv ni en el empaquetado: comprobado) | Código 2 con mensaje sin contenido del archivo; PyYAML → `hermes_yaml` (ruamel, sí está en el venv) → error de entorno |
| 7 | No imprimir claves | No las imprime hoy, pero una traza de YAML inválido incluiría la línea problemática | Redactor sobre toda salida (patrones de claves + tokens largos); prueba con claves en config y en entorno: no aparecen en stdout, stderr, buzón ni log |
| 8 | Ruta real de notificación | Asume "stdout va a Telegram" (l. 70, 79). **Falso**: `agent/shell_hooks.py::_parse_response` parsea stdout **como JSON**; texto plano → `logger.warning("shell hook stdout was not valid JSON")` y se descarta. Además `platforms.telegram.enabled: false`. La alerta solo llegaba al log | Devuelve `{"context": "..."}` (Hermes lo inyecta en la sesión: el modelo lo ve), escribe en el buzón de Jarvis `~/.openjarvis/avisos/` (voz + Telegram, vía probada) y en el log; stderr legible en el journal |
| 9 | Separar costo de privacidad | Un solo criterio ("gratis") | Dos veredictos por ruta: COSTO (gratis-verificado/local/no-verificado/pago) y PRIVACIDAD (local/contrato-no-entrena/entrena/desconocida) |
| 10 | Proveedor no autorizado no recibe datos sensibles | Nada | Rutas marcadas sensibles (principal, fallbacks, auxiliares, subagentes, cron, stt, tts, memoria, moa): `entrena` → FALLO; `desconocida` → AVISO hasta `confirmado_por_walter: true` |
| 11 | Pruebas negativas | Ninguna | 24 pruebas: proveedor desconocido, host custom desconocido, modelo de pago, Groq por custom, `:free` no listado, evidencia vencida, auxiliar desconocida, ruta no prevista, config incompleta, YAML inválido, archivo ausente, dependencia faltante, claves no impresas, entrega JSON/buzón/log, OK silencioso |
| 12 | Costo cero absoluto | Depende de suposiciones (Groq) | Todo lo no demostrado es NO VERIFICADO y falla |

## 2. Matriz de proveedores y modelos permitidos (resumen de `lista-blanca.json`)

| Proveedor | Costo | Privacidad | Modelos permitidos | Evidencia (12 nov 2026) |
|---|---|---|---|---|
| `local` (127.0.0.1: Ollama, llama.cpp, faster-whisper, Kokoro) | local (0) | local | cualquiera | no sale del equipo; licencias Apache-2.0/MIT |
| `openrouter` | gratis-verificado | **desconocida** (aviso) | `nvidia/nemotron-3-ultra-550b-a55b:free`, `nvidia/nemotron-3.5-lightning:free` | `/api/v1/models/<id>/endpoints`: prompt 0, completion 0; docs/limits 20 rpm, 50 rpd |
| `gemini` | gratis-verificado | **entrena** (fallo en rutas sensibles) | 13 modelos "Free of charge" de la página de precios (3.8-flash, 3.6-flash, 3.5-flash-lite, 3.1-flash-lite, 3-flash-preview, 2.5-flash*, 3.8-flash-tts, 3.8-flash-lite-tts, 3.1-flash-tts-preview, 2.5-flash-preview-tts, 3.5-transcribe, 4-hydrogen) | aistudio.google.com/docs/pricing; docs/terms |
| `groq` | **no-verificado** (fallo) | contrato-no-entrena (SA §4.2) | ninguno hasta evidencia de la cuenta | console.groq.com/docs/models: qwen3.8-27b $0,80/$4,00 preview; rate-limits solo "Developer plan"; groq.com/pricing sin plan Free |
| `edge` (edge-tts) | no-verificado | desconocida | — | README oficial: sin coste, límites ni términos documentados |
| `kokoro`, `kittentts`, `neutts`, `openwakeword` | local | local | cualquiera | motores locales |
| `openai`, `anthropic`, `mistral`, `xai`, `deepinfra`, `elevenlabs`, `minimax` | **pago** (fallo) | desconocida | ninguno | APIs de pago |

Hosts reconocidos para `custom:<nombre>` / `base_url`: `openrouter.ai`, `api.groq.com`, `generativelanguage.googleapis.com`, `api.openai.com`, `api.anthropic.com`, `api.mistral.ai`, `api.x.ai`, `api.deepinfra.com`, `127.0.0.1`/`localhost`/`::1`. Cualquier otro → NO AUTORIZADO.

## 3. Ruta real de notificación (verificada en el código de Hermes)
- `hooks.on_session_start[].command` se ejecuta con `subprocess.Popen` (`agent/shell_hooks.py` l. 339) tras consentimiento en `~/.hermes/shell-hooks-allowlist.json` (hay una aprobación para `validate.py` del 30 oct con `script_mtime_at_approval`).
- stdout → `_parse_response` (l. 502): **JSON o nada**. `{"context": "..."}` se inyecta como contexto de la sesión (l. 495).
- Por tanto la v2 imprime JSON solo cuando hay fallos (en éxito, silencio) y además deja el aviso en el buzón de Jarvis, que es la vía que ya usan los cron (`buzon_jarvis.py`).
- ⏳ Al instalar: la aprobación registra el `mtime` del script; si Hermes exige re-aprobar al cambiar, el log dirá "not allowlisted — skipped" y hay que aprobarlo de nuevo (`hermes` con `--accept-hooks` o editar la allowlist). Se comprueba en la instalación, no se asume.
- Intérprete: `#!/usr/bin/env python3` → con el PATH del gateway resuelve a `/usr/bin/python3` (3.12, con PyYAML 6.0.1). La v2 ya no depende de eso.

## 4. Resultado contra la configuración REAL de producción (solo lectura; `evidencia/`)
Código de salida **1** · 11 rutas auditadas · **8 FALLOS, 2 AVISOS**:
- Groq (no verificado como gratis): `fallback_providers[2]`, `auxiliary.approval`, `auxiliary.title_generation`, `auxiliary.mcp`, `stt.provider`, `providers.groq.default_model` → **6 rutas**.
- Gemini (entrena con los datos) en rutas sensibles: `fallback_providers[0]`, `tts.provider` → **2 rutas**.
- Avisos: OpenRouter con privacidad desconocida en `model.default` y `fallback_providers[1]` (pendiente opt-out en la cuenta).
- Sin secretos en la salida (comprobado con grep). `delegation` y los 7 cron jobs heredan del modelo principal (sin modelo propio).

Lectura honesta: **el validador v1 llevaba desde el 30 oct declarando "OK" una configuración con 6 rutas hacia un proveedor cuyo plan gratis no está demostrado.** Que no haya habido cargos no prueba que sea gratis: prueba que la cuenta de Walter no tiene método de pago o está en un plan que no conocemos. Solo él puede verlo en `console.groq.com → Settings → Limits/Billing`.

## 5. Decisiones que tomé y por qué
- **Groq = NO VERIFICADO, no "pago"**: hay indicios de un plan Free (pestaña en la consola), pero ninguna evidencia pública; la regla de Walter obliga a rechazar hasta demostrarlo. Con una captura de su página de límites se cambia a `gratis-verificado` en una línea.
- **Local acepta cualquier modelo**: no hay tercero que cobre; es la única "regla" sin lista, y está justificada.
- **Privacidad desconocida = AVISO, no FALLO**: fallar en cada sesión por algo que solo Walter puede confirmar sería ruido; `entrena` sí es FALLO porque es daño cierto.
- **Vencimiento a 60 días**: las condiciones de los planes gratis cambian (ya pasó con `inkling:free`).
- **Silencio en éxito**: el hook solo inyecta contexto cuando hay algo que decir; evita gastar tokens del modelo principal en cada sesión.
- Conservé las comprobaciones de la v1 (`approvals.mode`, `timeout`, `guard_agent_created`) y añadí `hooks_auto_accept`.

## 6. Instalación (Nivel 3, cuando Walter autorice) — propuesta B10
```bash
cp -p ~/.hermes/skills/config-validator/validate.py ~/.claude/backups/validate.py.$(date +%Y%m%d-%H%M%S).pre-B10
cp ~/fable/propuestas/config-validator/validate.py ~/fable/propuestas/config-validator/lista-blanca.json ~/.hermes/skills/config-validator/
chmod 700 ~/.hermes/skills/config-validator/validate.py
# prueba manual con la config real (escribe log y buzón reales):
~/.hermes/skills/config-validator/validate.py; echo "código $?"
```
Verificar: en la siguiente sesión de Hermes aparece el contexto `[config-validator] …` y un aviso en `~/.openjarvis/avisos/`; `journalctl --user -u hermes-gateway` sin "stdout was not valid JSON". Rollback: restaurar el `.pre-B10`.
**Efecto esperado al instalar hoy:** avisará en cada sesión hasta que se resuelvan B9 (Gemini) y la evidencia de Groq. Es el comportamiento correcto bajo §3.

## 7. Lo que NO pude verificar
- Límites y modelos del plan Free de Groq (solo visibles en la cuenta de Walter).
- Si Hermes exige re-aprobar el hook al cambiar el `mtime` del script (se comprueba al instalar).
- El comportamiento del hook con `HERMES_HOME` distinto (no se ejecutó Hermes real).
