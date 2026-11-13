# Dictamen actualizado — config-validator v2 (Groq, bloqueo real y pruebas negativas)

Fecha: 13 nov 2026 · FABLE 5.1 · Estado: **CORREGIDO, PENDIENTE DE AUTORIZACIÓN** (nada instalado; B1 no ejecutada; producción, `~/.hermes`, Jarvis, credenciales y cuentas sin tocar).
Commit anterior: `74a944b` (v2 inicial). Este dictamen corrige un error de ese informe y responde a los 11 puntos de Walter.

## 1. Corrección: Groq SÍ tiene plan Free con `qwen/qwen3.8-27b` y Whisper — mi error

**Lo que dije el 12 nov:** "ninguna página pública de Groq documenta un plan Free". **Falso.** La página `console.groq.com/docs/rate-limits` tiene dos pestañas renderizadas por JavaScript; mi lector de páginas (WebFetch) devolvió solo una tabla con la nota "base limits for the Developer plan" y la di por única. Al leer el DOM con el navegador integrado el 13 nov, pulsando cada pestaña:

| Modelo | **Free Plan** (RPM / RPD / TPM / TPD / ASH / ASD) | **Developer Plan** |
|---|---|---|
| `qwen/qwen3.8-27b` | 30 / 1 000 / 8 000 / 200 000 / – / – | 1 000 / 500 000 / 250 000 / – / – / – |
| `whisper-large-v3` | 20 / 2 000 / – / – / 7 200 / 28 800 | 300 / 200 000 / – / – / 200 000 / 4 000 000 |
| `whisper-large-v3-turbo` | 20 / 2 000 / – / – / 7 200 / 28 800 | 400 / 200 000 / – / – / 400 000 / 4 000 000 |
| `openai/gpt-oss-120b`, `gpt-oss-20b` | 30 / 1 000 / 8 000 / 200 000 | (mayores) |
| `llama-3.3-70b-versatile`, `llama-3.1-8b-instant` | **no aparecen** en Free (en `docs/models`: Enterprise / contact sales) | — |

Los precios por token de `docs/models` ($0,80/$4,00 por 1M para qwen; $0,04/h whisper-turbo) aplican al **plan Developer** (pago por uso), no al Free. **Clasificación corregida: Groq = gratis-verificado en plan Free**, modelo a modelo, con fecha 13 nov 2026 (`lista-blanca.json`).

## 2. Free vs Developer, facturación automática y plan de la cuenta (fuentes oficiales, 13 nov 2026)
- **Pasar a Developer no es automático:** `docs/billing-faqs`: "To upgrade from the Free tier to the Developer tier, you'll need to provide a valid payment method (credit card, US bank account, or SEPA debit account)". El cambio lo hace el dueño de la organización; no existe subida de plan por agotar límites. Al superar el límite Free la API devuelve **429**, no cobra.
- **Sin método de pago no hay cobro posible:** la facturación (progresiva $1/$10/$100/$500/$1 000 o mensual) solo existe en Developer con un método de pago conectado.
- **Spend Limits** (`docs/spend-limits`): solo en planes de pago ("not free tier accounts"); en Free no hacen falta porque no hay facturación.
- **Model Permissions** (`docs/model-permissions`): a nivel de organización, "Only Allow" devuelve **403 `model_permission_blocked_org`** para cualquier otro modelo. Es un **bloqueo real en el proveedor**, disponible en Free (lo configura el Owner en Settings → Organization → Limits).
- **Plan de la cuenta de Walter: NO VERIFICADO.** Intenté leer `console.groq.com/settings/limits` con Claude in Chrome (la extensión no respondió) y con el navegador integrado (pide inicio de sesión; no inicio sesión ni pido credenciales). Hasta que Walter mire **Settings → Billing** y confirme "Free tier" sin método de pago, el validador deja **AVISO** (no FALLO) en las rutas de Groq: `requiere_cuenta: true`, `cuenta_confirmada: false`. En plan Free el cobro es imposible, así que el riesgo residual es solo que la cuenta ya fuera Developer con tarjeta.
- **Límites gratuitos, ZDR y privacidad son tres cosas distintas** y así están en la lista: `limites_free`/`limites_developer` (capacidad), `privacidad: contrato-no-entrena` (Services Agreement §4.2) y `ZDR` como ajuste de cuenta pendiente (retención), cada uno con su campo y su fuente.

## 3. ¿El config-validator v2 BLOQUEA una inferencia no autorizada? — **NO. Solo avisa.** (evidencia en el código de Hermes)
- Los hooks de shell solo pueden bloquear `pre_tool_call` (`agent/shell_hooks.py` l. 44: `_BLOCKING_EVENTS = {"pre_tool_call"}`); `on_session_start` no es bloqueante: su stdout JSON `{"context"}` se inyecta en la sesión y nada más.
- `pre_llm_call` (plugin Python) solo recolecta `context` para el mensaje del usuario (`agent/turn_context.py` l. 790-830): **no puede abortar** la llamada.
- `pre_api_request` (plugin) es **observabilidad**: su resultado se ignora y cualquier excepción se traga (`agent/turn_api_request.py` l. 50-95, `except Exception: pass`).
- El firewall de egreso `iron-proxy` (`hermes egress`) sí podría impedir que una petición salga sin credencial autorizada, pero está **deshabilitado y no instalado** (`hermes egress status`: Enabled no, Binary missing). Instalarlo es Nivel 3.

Conclusión honesta: en Hermes, hoy, **ninguna pieza de software bloquea** una ruta no autorizada. Lo que existe es: (1) el validador (alerta), (2) las claves disponibles en `~/.hermes/.env` (nombres: `OPENROUTER_API_KEY`, `GEMINI_API_KEY`/`GOOGLE_API_KEY`, `GROQ_API_KEY`, **`DEEPSEEK_API_KEY`**, `TELEGRAM_BOT_TOKEN`, `META_*`), (3) los controles del proveedor (Groq Model Permissions; OpenRouter bloquea con saldo negativo; Gemini Free sin facturación), (4) el sandbox (sin red).

**Hallazgo nuevo:** existe `DEEPSEEK_API_KEY` en `~/.hermes/.env`. DeepSeek es una API de pago; no está en ninguna ruta de la configuración actual, pero la clave está disponible para Hermes. Recomendación (decisión de Walter): retirarla del `.env` o confirmar que la cuenta no tiene saldo ni método de pago.

## 4. Capas de bloqueo propuestas (de más fuerte a más débil)
| Capa | Qué bloquea | Estado | Nivel |
|---|---|---|---|
| Groq **Model Permissions · Only Allow** `qwen/qwen3.8-27b`, `whisper-large-v3-turbo` | cualquier otro modelo → 403 en el proveedor | Walter, en su consola (5 min) | cuenta 🔒 |
| Claves solo de proveedores autorizados en `.env` | un proveedor sin clave no puede recibir petición autenticada | retirar `DEEPSEEK_API_KEY` | Nivel 3 |
| `guardia.py` en el router de FABLE | la petición no se construye si la política no permite | **implementado y probado** (12 pruebas negativas) | hecho en `~/fable` |
| `iron-proxy` (egreso) | sale solo lo que tiene credencial inyectada para hosts permitidos | no instalado | Nivel 3 (instalación) |
| Sandbox bwrap | nada sale a la red | **implementado y probado** (78 pruebas) | hecho |
| config-validator v2 | avisa en cada sesión (contexto + buzón + log) | listo (B10) | Nivel 3 (copiar a `~/.hermes`) |

## 5. Pruebas negativas (ejecutadas el 13 nov 2026, sin red)
- `test_bloqueo.py` — **12/12 OK**: proveedor desconocido, host `custom` desconocido, proveedor de pago, modelo no listado en OpenRouter, modelo de Groq fuera del plan Free (`llama-3.3-70b-versatile`) y evidencia vencida → el cliente **no recibe ninguna llamada** (`PeticionBloqueada`). Gratis verificados y local → sí la reciben.
- **Costo y datos sensibles por separado:** Gemini `gemini-3.8-flash` se permite para contenido no sensible y se **bloquea** para sensible con motivo PRIVACIDAD y sin motivo de costo; OpenAI se bloquea por COSTO sin motivo de privacidad; OpenRouter con privacidad desconocida se permite con AVISO; Groq (contrato no entrena) se permite para sensible.
- `test_validate.py` — **26/26 OK** (nuevas: Groq del plan Free pasa con aviso de cuenta; Groq con modelo fuera del Free falla; cuenta confirmada quita el aviso).
- `fable/router/test_router.py` — 10/10 OK.

## 6. Resultado contra la configuración REAL (13 nov, solo lectura; `propuestas/config-validator/evidencia/*2026-11-13*`)
Código **1** · **2 FALLOS**: `fallback_providers[0]` (Gemini entrena, primer fallback) y `tts.provider` (Gemini TTS) · **8 AVISOS**: 6 rutas de Groq pendientes de confirmar el plan de la cuenta; 2 de OpenRouter con privacidad desconocida. Sin secretos en la salida. Diferencia con el 12 nov: las 6 rutas de Groq pasan de FALLO a AVISO por la corrección de §1.

## 7. Clasificación de resultados
| Punto | Estado |
|---|---|
| 1-2 Groq Free vs Developer corregido con límites y fecha | **APROBADO** |
| 3 Plan de la cuenta | **BLOQUEADO** (requiere sesión de Walter) → AVISO en el validador hasta `cuenta_confirmada` |
| 4 Vía de facturación automática | **APROBADO**: no existe sin método de pago (fuente oficial) |
| 5 Límites gratuitos publicados con fecha | **APROBADO** (`lista-blanca.json`) |
| 6 Límites ≠ ZDR ≠ privacidad | **APROBADO** (campos separados) |
| 7 ¿Bloquea el validador? | **NO** — documentado con líneas de código; bloqueo real = capas de §4 |
| 8 Pruebas negativas de no recepción | **APROBADO** para el router de FABLE (`guardia.py`); para Hermes: **PENDIENTE DE AUTORIZACIÓN** (Model Permissions en Groq, retirar clave DeepSeek, iron-proxy) |
| 9 Costo y sensibles por separado | **APROBADO** (pruebas) |
| 10-11 Sin tocar producción; pruebas conservadas; commit | **APROBADO** |

## 8. Lo que Walter decide
1. Confirmar en `console.groq.com → Settings → Billing` que la organización está en **Free tier sin método de pago**; entonces `cuenta_confirmada: true` en `lista-blanca.json` (una línea).
2. Activar en Groq **Model Permissions → Only Allow** los dos modelos usados (bloqueo real, gratis, 5 min).
3. Decidir qué hacer con `DEEPSEEK_API_KEY`.
4. B9 (Gemini fuera de rutas sensibles) sigue siendo el único FALLO activo.
5. B10 (instalar el validador v2) cuando quiera que Hermes avise solo.

## 9. Evidencia adicional del journal de Hermes (leída el 13 nov 2026, 01:05)
- **El validador v1 falló en producción:** `journalctl --user -u hermes-gateway` del 12 nov registra `shell hook exited 1 (event=on_session_start command=~/.hermes/skills/config-validator/validate.py)` con `ModuleNotFoundError: No module named 'yaml'` (línea 2 del script). En ese arranque el hook se ejecutó con un Python sin PyYAML y **no validó nada**; como falla "abierto" (`fail_closed` solo aplica a `pre_tool_call`), la sesión siguió sin aviso. Esto confirma los puntos 6 (dependencias) y 8 (entrega): la v2 resuelve ambos (cargador alternativo `hermes_yaml`, código 2 con mensaje, entrega por `{"context"}` + buzón).
- Ocurrencias desde el 30 oct: 1 fallo por `yaml`; 0 avisos "stdout was not valid JSON" (nunca llegó a imprimir).
- **Reinicios:** la lista de arranques muestra que el equipo se apagó y reinició (último arranque 13 nov 00:56; el reloj del sistema arranca ~5 h adelantado y NTP lo corrige, por eso algunos sellos del journal se cruzan). Los PIDs 3347 (Jarvis) y 1655 (gateway) que figuran en documentos anteriores pertenecen al arranque del 12 nov; los actuales son Jarvis 4026 y gateway 1628. El ledger de Hermes anota que el gateway 1655 terminó "UNCLEANLY" (último latido 15:25 del 12 nov); mi última acción sobre procesos fue la batería del sandbox a las 13:46, cuya prueba PROD02 verificó el gateway vivo al terminar. Lo señalo para que Walter lo tenga en cuenta (posible OOM con 1,8 GB libres), sin atribuirlo a nada en concreto.
- Ambos servicios están `active` tras el reinicio; `~/.hermes` sin cambios de configuración ni código por mi parte (solo salidas de los propios cron de Hermes).

## 10. Plan de la cuenta de Groq — CONFIRMADO (13 nov 2026, cuenta real de Walter, solo lectura)
Leído en `console.groq.com` con la sesión de Walter (Claude in Chrome; no se modificó nada):
- **`settings/billing/plans`: "Free · Current Plan".** El upgrade a Developer aparece "temporarily unavailable due to high demand" (hoy ni siquiera es posible subir de plan).
- **`settings/billing/manage` redirige a `plans`:** no hay panel de método de pago que gestionar → sin tarjeta conectada → sin facturación posible.
- **`settings/limits` (límites reales de la organización) coinciden con la tabla Free:** `qwen/qwen3.8-27b` 30 RPM / 1K RPD / 8K TPM / 200K TPD; `whisper-large-v3` y `-turbo` 20 RPM / 2K RPD / 7.2K ASH / 28.8K ASD. (También `allam-2-7b` y los `gpt-oss`; Hermes solo usa qwen y whisper.)
- **Model Permissions** ("Allow or Block Models") está disponible y **sin restricción activa** — el bloqueo real recomendado aún no está puesto.

**Efecto en la lista blanca:** `groq.cuenta_confirmada = true` (13 nov). Las 6 rutas de Groq pasan de AVISO a limpias. **Resultado del validador contra la config real: 2 FALLOS (Gemini en `fallback_providers[0]` y `tts.provider`) + 2 AVISOS (OpenRouter, privacidad desconocida).** Groq ya no genera ninguna alerta.

**Conclusión:** Groq es, hoy, costo cero verificado y confirmado para Walter, con contrato que prohíbe entrenar (SA §4.2). Queda, como mejora opcional, activar Model Permissions → Only Allow (bloqueo real) y, por privacidad, el ajuste ZDR. El único FALLO de costo-cero/privacidad activo en toda la configuración es **Gemini como fallback y TTS (B9)**.
