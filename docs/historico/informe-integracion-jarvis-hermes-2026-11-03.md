# Informe: integración OpenJarvis + Hermes Agent
**Fecha:** 3 de noviembre de 2026 · **Modo:** solo lectura (no se modificó nada)
**Equipo:** Lenovo IdeaPad S145, Intel i5-1035G4, 7,6 GB RAM, Linux Mint

---

## 0. Resumen en tres frases

1. Hoy **ya hay dos bots de Telegram vivos y separados**: uno de Jarvis y uno de Hermes. Son tokens distintos, así que no se pelean (no hay error 409), pero sí tienes dos asistentes contestándote por caminos distintos.
2. El punto de integración es **una sola función** de un solo archivo: `responder()` en `~/.openjarvis/jarvis_voz.py` (línea 100). Ahí nace toda respuesta de Jarvis, venga de la voz del PC o de Telegram.
3. Hermes **sí tiene una API HTTP real** (OpenAI-compatible, puerto 8642) que hoy está apagada. Encenderla es la forma más estable y ligera de conectarlos, porque reusa el gateway que ya está corriendo en lugar de lanzar un proceso de Hermes por cada mensaje.

---

## 1. Cómo funciona actualmente Jarvis

**Instalación**
- Raíz: `/home/walas/.openjarvis` (4,2 GB). Código fuente editable en `/home/walas/.openjarvis/src/src/openjarvis`.
- Versión: OpenJarvis `1.0.5.dev163+g45504ac`.
- Hay **dos entornos virtuales** (`~/.openjarvis/.venv` y `~/.openjarvis/src/.venv`) y ambos apuntan al mismo código fuente. El CLI `jarvis` usa el primero; el asistente de voz usa el segundo.

**Cerebro**
- `~/.openjarvis/config.toml`: motor `ollama`, modelo `qwen3.5:4b`, agente por defecto `orchestrator`, herramientas `think, calculator, web_search, memory_manage, user_profile_manage`.
- Ollama corre en `127.0.0.1:11434` (PID 1997). Modelos descargados: `qwen3.5:4b` (3,3 GB) y `qwen3.5:2b` (2,7 GB).
- Es decir: **Jarvis razona en local**. Ese es el gran consumidor de RAM del equipo.

**Lo que realmente está corriendo**
- PID 3195: `/home/walas/.openjarvis/src/.venv/bin/python /home/walas/.openjarvis/jarvis_voz.py` (RSS ~269 MB, sin contar el modelo dentro de Ollama).
- Lo lanza `~/.openjarvis/jarvis.sh`, que a su vez lo lanza `~/.config/autostart/jarvis.desktop` al iniciar sesión gráfica (con 30 s de retardo, `Terminal=true`).

**Qué hace `jarvis_voz.py` (296 líneas)**
Es un programa **propio tuyo**, no parte del framework de OpenJarvis:
- STT: `faster-whisper` modelo `base`, CPU, int8, español.
- TTS: Kokoro, voz `ef_dora`.
- Bucle en el PC: `[Enter]` → graba hasta silencio → transcribe → responde → habla por HDMI.
- Hilo aparte de Telegram (ver §3).
- Un `LOCK` global (línea 28): **una sola petición a la vez**, para no saturar la RAM.
- Atajo de enrutado: si el texto contiene `busca, internet, noticia, precio, clima, dólar, trm` usa el agente `orchestrator` con `web_search`; si no, el agente `simple`.

⚠️ Nota importante: existen **dos copias** de este archivo. `~/jarvis_voz.py` es una versión vieja **sin Telegram**; la que corre de verdad es `~/.openjarvis/jarvis_voz.py`, con Telegram. Cualquier cambio va en la segunda.

---

## 2. Cómo funciona actualmente Hermes

**Instalación**
- `HERMES_HOME=/home/walas/.hermes` (11 GB). Código en `~/.hermes/hermes-agent`. Versión `0.21.7` (`code_sha 3b63f7b0`).
- Runtime propio aislado: `~/.hermes/tools/python-3.14.7+20260901-linux-x64`.
- Configuración: `~/.hermes/config.yaml` (127 KB, `_config_version: 50`) y secretos en `~/.hermes/.env`.

**Cerebro**
- Modelo por defecto: `thinkingmachines/inkling:free`, proveedor `openrouter` (`hermes status` reporta provider `custom` con OpenRouter, Nous Portal, Google AI Studio, GitHub Copilot ACP, Anthropic, groq y DeepSeek disponibles).
- **Hermes razona en la nube.** No carga modelos en tu RAM. Esto es clave para el plan: Hermes es barato en memoria, Jarvis es caro.

**Servicios (systemd de usuario, ambos `enabled`)**
| Servicio | Qué hace | Estado |
|---|---|---|
| `hermes-gateway.service` | `hermes gateway run` — el bot de mensajería | activo, PID 1717, RSS 271 MB (pico 942 MB), `Restart=always` |
| `hermes-presencia.service` | `~/.hermes/scripts/presencia.py` — congela la sesión de Hermes cuando usas el PC | activo, PID 1722, RSS 10 MB, `MemoryMax=80M` |

**Estado operativo**
- Plataformas conectadas: **solo Telegram** (`gateway_state.json`: `telegram: connected`).
- Directorio de canales (`channel_directory.json`): un único chat, DM con "Walter E. Franco P." (`5761730896`).
- Trabajos internos: 3 activos, 4 totales (cron + kanban propios de Hermes).
- El gateway está avisando repetidamente en el journal: *"kanban dispatch: system memory pressure is elevated; limiting to at most 1 new worker this tick"*. **Hermes ya está detectando que el equipo va justo de RAM.**
- `gateway.scale_to_zero.idle_timeout_minutes: 2` → tras 2 minutos sin actividad se desarma; la primera consulta después tiene arranque en frío.

---

## 3. Qué archivo recibe los mensajes de Telegram

Hay **dos receptores independientes**, uno por cada bot:

### 3.1 Receptor de Jarvis
**Archivo:** `/home/walas/.openjarvis/jarvis_voz.py`

| Línea | Elemento | Función |
|---|---|---|
| 126 | `class Telegram` | cliente propio sobre `httpx` |
| 209 | `bucle()` | **recibe**: `getUpdates` con long polling de 50 s |
| 156 | `atender(msg)` | filtra chat autorizado, transcribe notas de voz, orquesta |
| **100** | **`responder(texto)`** | **genera la respuesta — ÚNICO punto de integración** |
| 133 | `texto(chat, contenido)` | devuelve texto (trocea a 4000 caracteres) |
| 144 | `nota_de_voz(chat, contenido)` | devuelve audio OGG/Opus con la voz de Jarvis |
| 243 | `iniciar_telegram()` | arranca el hilo si hay token |

- Configuración: `~/.openjarvis/telegram.env` → `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
- Bot de Jarvis: id **9045535428** (token no se reproduce aquí).
- Seguridad: el **primer** chat que escribe queda vinculado y guardado; los demás se ignoran.
- Ya detecta el conflicto 409 (línea ~215) y avisa: *"otro programa usa este mismo bot (¿Hermes?)"*.

### 3.2 Receptor de Hermes
- Lo recibe el **servicio** `hermes-gateway.service` → `hermes gateway run`, con el adaptador de Telegram en `~/.hermes/hermes-agent/gateway/platforms/` (registrado vía `gateway/platform_registry.py`).
- Configuración: `~/.hermes/.env` → `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_USERS`, `TELEGRAM_HOME_CHANNEL`.
- Bot de Hermes: id **8893818327** (`@hermesvideo277_bot`).

### 3.3 El canal "oficial" de OpenJarvis que NO se usa
Existe y funciona, pero no está en uso:
- `~/.openjarvis/src/src/openjarvis/channels/telegram.py` (456 líneas) — adaptador con `python-telegram-bot 22.8` (instalado en ambos venvs).
- `JarvisSystem.wire_channel()` en `src/openjarvis/system/core.py:194` — conecta un canal al agente y responde automáticamente. Este sí es el camino "de fábrica".
- ⚠️ **`jarvis gateway start` sin `--install` es un stub**: `cli/gateway_cmd.py:56` solo imprime "Gateway started" y no arranca nada. No cuentes con ese comando.

### 3.4 Conclusión
**Los dos bots están vivos ahora mismo y son distintos.** Tokens diferentes ⇒ no hay error 409, pero tienes dos asistentes. Esto es exactamente lo que pides evitar.

---

## 4. Qué mecanismo real ofrece Hermes para recibir solicitudes

Todo lo siguiente está verificado en la instalación, no supuesto:

### a) CLI de un disparo — **existe y es el que ya usas**
```
hermes chat --query-file <archivo> --oneshot -Q
```
Opciones útiles confirmadas en `hermes chat --help`:
- `--query-file PATH` — lee la consulta de un archivo; nada se interpreta por el shell (seguro para texto arbitrario).
- `--oneshot` / `-Q` — responde y sale, sin banner ni spinner.
- `--format stream-json` — eventos JSONL en lugar de texto.
- `-c <nombre> --create-if-missing` — "manda a este hilo con nombre, créalo si no existe" → **así se conserva el contexto entre mensajes**.
- `-t <toolsets>`, `--max-turns N`, `--run-budget SEGUNDOS`, `--in DIR`, `--reasoning LEVEL`.

**Coste:** lanza un proceso Python nuevo por consulta (arranque de varios segundos, ~250–400 MB).

### b) API HTTP OpenAI-compatible — **existe, hoy APAGADA. Es la mejor opción.**
- Adaptador: `~/.hermes/hermes-agent/gateway/platforms/api_server.py` (`Platform.API_SERVER = "api_server"`).
- Puerto por defecto: **8642** (`DEFAULT_PORT = 8642`, línea 217). Configurable con `API_SERVER_PORT` / `API_SERVER_HOST` o `platforms.api_server.extra.{port,host}`.
- Se activa con **`API_SERVER_KEY`** en `~/.hermes/.env` (mínimo 16 caracteres — lo exige `_has_usable_api_server_key`) o con `platforms.api_server.enabled: true`.
- Rutas reales (tabla `_http_route_table`):
  `/v1/chat/completions`, `/v1/responses`, `/v1/models`, `/v1/capabilities`, `/v1/toolsets`, `/v1/skills`, `/v1/artifacts/*`, `/api/sessions`, `/api/sessions/{id}/chat`, `/api/sessions/{id}/chat/stream`, `/api/sessions/{id}/fork`, `/health`, `/health/detailed`.
- **Ejecuta el agente completo con herramientas** (`api_server_openai_routes.py` invoca `_run_agent`), no es un simple proxy al modelo.
- Lo sirve el mismo proceso del gateway ⇒ **no hay proceso nuevo por mensaje**.
- **Estado actual: nada escucha en 8642** (`ss -lnt` solo muestra 631 CUPS, 11434 Ollama, 7070 y DNS). Confirmado apagada.

### c) Envío de solo salida — útil para notificaciones
```
hermes send --to telegram "texto"        # o telegram:<chat_id>
```
Sin LLM, sin bucle de agente, reusa las credenciales del gateway. Funciona incluso con el gateway apagado.

### d) Webhooks
`hermes webhook subscribe | list | remove | test` — activación del agente por eventos HTTP.

### e) Socket de control local
`/home/walas/.hermes/gateway.sock` (`gateway/control_socket.py`). Es **IPC interno del gateway**, no una API pensada para terceros. **No recomiendo usarla.**

---

## 5. Qué archivos habría que modificar

| Archivo | Cambio | Tipo |
|---|---|---|
| `~/.hermes/.env` | añadir `API_SERVER_KEY`, `API_SERVER_HOST=127.0.0.1`; neutralizar `TELEGRAM_BOT_TOKEN` para que Hermes deje de hablar por Telegram | editar |
| `~/.openjarvis/jarvis_voz.py` | reescribir `responder()` (línea 100) para delegar en Hermes; sacar esa llamada del `LOCK` | editar |
| `~/.openjarvis/hermes_cliente.py` | cliente HTTP a Hermes (función `preguntar_a_hermes`) | **nuevo** |
| `~/.openjarvis/hermes.env` | la `API_SERVER_KEY` del lado de Jarvis, permisos 600 | **nuevo** |
| `~/.hermes/config.yaml` | opcional: `platform_toolsets.api_server` para limitar qué puede hacer Hermes vía API | editar |
| `~/.openjarvis/config.toml` | opcional: bajar a `qwen3.5:2b` o dejar el modelo local solo como respaldo | editar |

**No hace falta tocar:** las unidades systemd de Hermes (el api_server vive dentro del gateway ya existente), ni `~/.config/autostart/jarvis.desktop`, ni el framework de canales de OpenJarvis.

---

## 6. Cambios específicos que propongo

### Arquitectura recomendada (Opción A)

```
Telegram  ──►  jarvis_voz.py (bot de Jarvis, único bot)
                   │  responder()
                   ▼
              HTTP 127.0.0.1:8642/v1/chat/completions   (Hermes api_server)
                   │
                   ▼
              Hermes agent  ──►  Linux Mint (archivos, programas, automatizaciones)
                   │
                   ▼
              respuesta  ──►  jarvis_voz.py  ──►  texto / nota de voz  ──►  Telegram
```

**Por qué esta y no otra:**
- Reusa el proceso del gateway que ya está encendido ⇒ **0 MB adicionales por mensaje** (vs. ~250–400 MB del CLI).
- Hermes razona en la nube ⇒ se puede **apagar o reducir el modelo local de Jarvis** y liberar ~3 GB.
- Jarvis conserva lo que hace bien: voz (Whisper + Kokoro), vinculación de un solo chat, troceado de mensajes, notas de voz.
- Un solo bot ⇒ una sola conversación.

**Cambio concreto en `responder()`:** hoy devuelve `j.ask(...)` contra el modelo local. Pasaría a: llamar a Hermes por HTTP con `Authorization: Bearer <API_SERVER_KEY>` y timeout largo; si Hermes falla o no hay internet, caer al `j.ask(...)` local y avisarte de que respondió el respaldo. Además hay que **sacar esa llamada del `LOCK`**: el `LOCK` existe para proteger STT/TTS/modelo local, y bloquear 2 minutos la voz del PC esperando una respuesta HTTP sería un error.

**Quién habla por Telegram:** recomiendo conservar el **bot de Jarvis (9045535428)**, porque ya tiene la voz y la vinculación hechas, y desconectar Telegram en Hermes. Alternativa igual de válida: mover el token de `@hermesvideo277_bot` al `telegram.env` de Jarvis para no cambiar de bot en tu celular (en ese caso hay que quitarlo del `.env` de Hermes **primero**, o sí aparecerá el 409).

### Opción B (respaldo, sin tocar el gateway)
`responder()` ejecuta `hermes chat --query-file <tmp> --oneshot -Q -c jarvis --create-if-missing`. Más simple, no exige `API_SERVER_KEY` ni reiniciar el gateway. Cuesta un proceso nuevo y varios segundos por mensaje. Viable solo si Jarvis deja de cargar el modelo local.

### Opción C (la descarto)
Usar el api_server de Hermes como "motor" de Jarvis (`engine.default = "lmstudio"` con `LMSTUDIO_HOST=http://localhost:8642`). Técnicamente funciona — `engine/_openai_compat.py` lee `<ENGINE>_HOST` y `<ENGINE>_API_KEY` — pero Jarvis envolvería las respuestas de Hermes en su propio bucle de agente: doble razonamiento, doble latencia, menos control. No la recomiendo.

---

## 7. Riesgos y posibles conflictos

**RAM (el riesgo principal).** Ahora mismo: 7,6 GB totales, **5,1 GB en uso, 2,4 GB disponibles**, y la zram ya tiene 2,5 GB ocupados. El propio gateway de Hermes está registrando presión de memoria en el journal. Añadir procesos de Hermes por cada mensaje puede provocar OOM o congelar el escritorio. Mitigación: Opción A (sin procesos nuevos) + no cargar `qwen3.5:4b` si Hermes es el que razona.

**Doble bot.** Si no desconectas Telegram en Hermes, los dos bots seguirán respondiendo. Al ser tokens distintos no habrá error, simplemente dos conversaciones.

**Conflicto 409.** Solo aparecería si pusieras el mismo token en ambos. `jarvis_voz.py` ya lo detecta y espera en lugar de romperse.

**`hermes-presencia.service`.** Congela la sesión de Hermes cuando usas el PC. Una pregunta desde Telegram podría quedarse colgada mientras estás frente al equipo. **Hay que leer `~/.hermes/scripts/presencia.py` antes de implementar** para saber si afecta también al api_server.

**Arranque en frío.** `scale_to_zero: 2 minutos` ⇒ la primera consulta tras un rato tarda más. Conviene mandar `sendChatAction typing` periódico para que no parezca colgado.

**El `LOCK` global de `jarvis_voz.py`.** Una petición a la vez. Si Hermes tarda, la voz del PC queda muerta. Ya cubierto en §6.

**Seguridad — poder de Hermes.** Hermes con el toolset completo **puede ejecutar comandos en Linux Mint**. Si Telegram pasa directo a Hermes, cualquiera con acceso a ese chat tiene una terminal en tu equipo. Además, `platform_toolsets` **no tiene entrada para `api_server`**, así que usaría su toolset por defecto: hay que fijarlo explícitamente con `hermes tools` y revisar `/v1/toolsets`. Y mantener la vinculación de un solo `chat_id` en Jarvis.

**Seguridad — la clave.** `API_SERVER_KEY` queda en texto plano en dos archivos: ambos con permisos 600, y el api_server escuchando **solo en 127.0.0.1** (nunca 0.0.0.0).

**Dependencia de internet.** Hermes razona vía OpenRouter. Sin red, Jarvis debe responder con el modelo local o avisar claramente.

**Fragilidad de `jarvis_voz.py`.** Es un archivo tuyo, fuera del paquete. Una reinstalación de OpenJarvis no lo borra (está en `~/.openjarvis/`, no en `src/`), pero conviene copia de respaldo igual.

**Las dos copias del archivo.** `~/jarvis_voz.py` (vieja, sin Telegram) vs `~/.openjarvis/jarvis_voz.py` (la que corre). Riesgo real de editar la equivocada.

---

## 8. Cómo mantener la integración tras reiniciar Linux

**Hermes: ya resuelto.** `hermes-gateway.service` y `hermes-presencia.service` están `enabled` en systemd de usuario con `Restart=always`. El api_server vive **dentro** del gateway: al activarlo no hace falta ninguna unidad nueva, se levanta con el servicio que ya arranca solo.

**Jarvis: parcialmente resuelto.** Hoy arranca por `~/.config/autostart/jarvis.desktop` (sesión gráfica, `Terminal=true`, 30 s de retardo). Eso significa que **si no inicias sesión gráfica, el bot de Telegram no existe**, y que depende de una ventana de terminal abierta.

Para que el puente de Telegram sea realmente robusto habría que **separarlo de la voz**: un proceso solo-Telegram como servicio systemd de usuario, más `loginctl enable-linger walas` para que sobreviva sin sesión abierta, dejando `jarvis_voz.py` únicamente para la voz del PC. Es un cambio de mayor alcance: lo propongo como **fase 2**, después de que la integración básica funcione.

---

## 9. Plan de implementación paso a paso

**Paso 0 — Respaldos.** Copiar `~/.openjarvis/jarvis_voz.py`, `~/.hermes/.env` y `~/.openjarvis/config.toml` con fecha. *(No hecho: modo solo lectura.)*

**Paso 1 — Decidir el bot único.** Bot de Jarvis (9045535428, recomendado) o mover el token de `@hermesvideo277_bot` a Jarvis. **Esto lo decides tú.**

**Paso 2 — Encender el api_server de Hermes.** `API_SERVER_KEY` (≥16 caracteres, generada localmente) y `API_SERVER_HOST=127.0.0.1` en `~/.hermes/.env`; `systemctl --user restart hermes-gateway`. Verificar con `ss -lnt | grep 8642` y `curl -s -H "Authorization: Bearer …" 127.0.0.1:8642/v1/models`.

**Paso 3 — Limitar lo que Hermes puede hacer por la API.** `hermes tools`, revisar `/v1/toolsets` y `/v1/capabilities`. Aquí confirmo también el formato exacto de sesión/contexto.

**Paso 4 — Desconectar Telegram en Hermes.** Y confirmar con `hermes status` que `Platforms` ya no lista Telegram.

**Paso 5 — Lado Jarvis.** Crear `~/.openjarvis/hermes.env` (600) y `~/.openjarvis/hermes_cliente.py`.

**Paso 6 — Modificar `responder()`.** Hermes primero, modelo local como respaldo, fuera del `LOCK`, con `typing` periódico.

**Paso 7 — Pruebas.** (a) texto desde Telegram, (b) nota de voz, (c) voz en el PC, (d) Hermes apagado → respaldo, (e) sin internet.

**Paso 8 — Medir RAM.** `free -h` y `systemctl --user status hermes-gateway` antes/después. Decidir si se baja a `qwen3.5:2b` o se quita el modelo local.

**Paso 9 — Reiniciar el PC** y verificar que todo vuelve solo.

**Paso 10 — Fase 2 (opcional).** Separar el puente de Telegram en su propio servicio systemd con linger.

---

## 10. Lo que falta verificar antes de tocar código

Lo digo explícitamente para no inventar nada:

1. **Formato exacto de sesión/contexto** en `/v1/chat/completions` de Hermes (campo `user` vs. crear sesión por `/api/sessions`). Se confirma con `/v1/capabilities` una vez encendido el api_server.
2. **Qué hace exactamente `~/.hermes/scripts/presencia.py`** con las sesiones, y si congela también las que entran por el api_server.
3. **Qué toolset recibe `api_server` por defecto**, al no tener entrada en `platform_toolsets`.

Ninguno de los tres bloquea el plan; los tres se resuelven leyendo en el paso 2–3, antes de escribir código.

---

## Anexo — Datos medidos (3 nov 2026, ~19:30)

| Concepto | Valor |
|---|---|
| RAM total / usada / disponible | 7,6 GB / 5,1 GB / 2,4 GB |
| Swap | `/swapfile` 24 GB (446 MB usados), `zram0` 3,8 GB (**2,5 GB usados**) |
| `hermes-gateway` | PID 1717, RSS 271 MB, pico 942 MB |
| `hermes-presencia` | PID 1722, RSS 10 MB, límite 80 MB |
| `jarvis_voz.py` | PID 3195, RSS 269 MB |
| `ollama serve` | PID 1997, RSS 19 MB en reposo (+3,3 GB al cargar `qwen3.5:4b`) |
| Puertos escuchando | 631 (CUPS), 11434 (Ollama), 7070, 53 (DNS) — **8642 libre** |
| Bot Telegram Jarvis | id 9045535428 |
| Bot Telegram Hermes | id 8893818327 (`@hermesvideo277_bot`) |
| Chat autorizado | 5761730896 |

*Ningún token, clave ni credencial se reproduce en este informe.*

---
---

# ANEXO B — Implementación realizada (3 nov 2026, 16:40–17:00)

Decisión de Walter: **bot de Jarvis (9045535428) como único bot**, Telegram desconectado en Hermes, Opción A.

## B.1 Lo que quedó instalado y verificado

**Respaldos** en `~/respaldos-integracion-2026-11-03/`: `jarvis_voz.py.orig`, `hermes.env.orig`, `config.toml.orig`, `telegram.env.orig`, `hermes-config.yaml.orig` (todos 600).

| Cambio | Archivo | Estado |
|---|---|---|
| `API_SERVER_KEY` (64 caracteres), `API_SERVER_HOST=127.0.0.1`, `API_SERVER_PORT=8642` | `~/.hermes/.env` | ✓ |
| `platforms.telegram.enabled: false` | `~/.hermes/config.yaml` | ✓ |
| Credenciales del lado Jarvis | `~/.openjarvis/hermes.env` (nuevo, 600) | ✓ |
| Cliente HTTP a Hermes | `~/.openjarvis/hermes_cliente.py` (nuevo) | ✓ |
| `responder()` delega en Hermes, modelo local como respaldo | `~/.openjarvis/jarvis_voz.py` | ✓ |
| `tecleando()`: mantiene "escribiendo…" mientras Hermes trabaja | `~/.openjarvis/jarvis_voz.py` | ✓ |
| Llamada a Hermes **fuera** del `LOCK` | `~/.openjarvis/jarvis_voz.py` | ✓ |

## B.2 Pruebas que pasaron

| Prueba | Resultado |
|---|---|
| `GET /health` | `{"status":"ok","platform":"hermes-agent","version":"0.21.7"}` |
| `GET /v1/models` | modelo `hermes-agent` |
| Puerto 8642 | escuchando **solo en 127.0.0.1** |
| `POST /v1/chat/completions` con herramienta de terminal | respondió en 6,6 s usando la terminal real |
| Continuidad de sesión (`X-Hermes-Session-Id`) | ✓ recordó el contexto en la pregunta de seguimiento |
| `responder()` camino Hermes | `origen = hermes`, hora real del sistema |
| `responder()` respaldo local (Hermes simulado caído) | `origen = local` + aviso a Walter |
| Plataformas del gateway | `api_server` únicamente — Telegram desconectado |

## B.3 Incógnitas del informe original, ya resueltas

1. **Sesión/contexto:** Hermes expone `session_continuity_header: X-Hermes-Session-Id`. Jarvis manda `jarvis-telegram-<chat_id>` para Telegram y `jarvis-pc` para la voz, así cada canal tiene su hilo.
2. **`presencia.py`:** solo congela la *sesión de reposo* (`PREFIJO = "hermes-worker-cron-a1f90b93afa0-"`). **No afecta al api_server.** Riesgo descartado.
3. **Toolset del api_server:** 14 de 27 habilitados, incluidos `terminal`, `file`, `code_execution`, `web`, `browser`, `memory`, `cronjob`, `delegation`. Hermes **sí** puede trabajar con archivos, programas y automatizaciones en Linux Mint, como pedías.

## B.4 Mejora sobre el plan original

El informe proponía quitar `TELEGRAM_BOT_TOKEN` del `.env` de Hermes. En su lugar usé
`platforms.telegram.enabled: false` **conservando el token**, que es reversible con una línea.

## B.5 Problema encontrado y PENDIENTE DE DECISIÓN

Al desconectar Telegram en Hermes, **sus 3 cron jobs perdieron la vía de notificación**:

| Job | Horario | Entrega |
|---|---|---|
| `revision-diaria` | 08:00 diario | `telegram` |
| `autoevaluacion-semanal` | domingos 09:00 | `telegram` |
| `auditor` | cada 10 min | `telegram` |

Verifiqué en el código (`tools/send_message_tool.py:319`) que el envío exige
`platforms.<plataforma>.enabled: true`. Con `enabled: false`, `hermes send --to telegram`
responde *"no targets found"*. Y `hermes cron --deliver` solo acepta
`origin, local, telegram, discord, signal, platform:chat_id, bot-chat` — **ninguno puede
apuntar al bot de Jarvis**. No hay forma de enrutar esas notificaciones por Jarvis sin más piezas.

Nada se está perdiendo de forma destructiva: los fallos de entrega se registran en
`last_delivery_error` y los jobs siguen corriendo (`autoevaluacion-semanal` ya traía un error
de entrega por DNS de antes de tocar nada). El estado queda visible en `hermes cron list`.

**Las tres salidas posibles:**

1. **Dejarlo como está (pull en vez de push).** Un solo bot, 78 MB menos. Las notificaciones
   dejan de llegar solas; Walter le pregunta a Jarvis ("¿qué dijo el auditor?") y Hermes lo
   consulta. Es la más coherente con "un solo punto de comunicación", pero pierde el aviso
   proactivo de las 08:00.
2. **Reactivar Telegram en Hermes con la lista de usuarios bloqueada.** Las notificaciones
   vuelven; el bot de Hermes sigue sondeando (+78 MB) pero ignora los mensajes de Walter, así
   que solo Jarvis responde. Hay que verificar que el *pairing store* no le deje pasar.
3. **Cambiar los cron a `--deliver local`.** Los informes quedan guardados en Hermes sin
   notificación; se consultan con `hermes cron list` o preguntándole a Jarvis.

## B.6 Limitaciones conocidas que quedan

- **`bucle()` es sincrónico:** mientras Hermes responde un mensaje, Jarvis no lee nuevos
  mensajes de Telegram. Era igual antes con el modelo local. Techo de 300 s por el `read timeout`.
- **Jarvis sigue arrancando por sesión gráfica** (`autostart`, ventana de terminal). La fase 2
  del plan (servicio systemd + `linger`) sigue pendiente.
- **El proceso de Jarvis en memoria tiene el código viejo.** Hay que reiniciarlo para que el
  puente entre en servicio.
- **Calidad del modelo de Hermes:** en una prueba preguntando cuántos `.md` hay en
  `~/hermes-trabajo`, respondió "1" (los del nivel superior) cuando hay 28 contando
  subcarpetas. El puente funciona; la respuesta superficial es del modelo gratuito
  `thinkingmachines/inkling:free`. Vale considerar un modelo mejor para tareas que importen.
- **`max_concurrent_runs: 10`** sigue en su valor por defecto. No lo bajé porque Jarvis ya
  serializa: `atender()` corre en el hilo del sondeo, así que nunca manda más de una petición
  a la vez.

## B.7 RAM medida después del cambio

| Momento | Gateway de Hermes | RAM disponible |
|---|---|---|
| Antes (Telegram, sin api_server) | 271 MB | ~2,4 GB |
| Arranque en frío con api_server | 193 MB | — |
| Justo después de 4 consultas de prueba | 868 MB | 2,2 GB |
| +1 min (actúa `scale_to_zero`) | 705 MB | 2,6 GB |
| +2 a +6 min (estable, 5 medidas) | 705–706 MB | 2,35–2,6 GB |

| +50 min (medida posterior) | **275 MB** | 2,0 GB |

**Interpretación (corregida).** La primera lectura sugería que el proceso se quedaba en
~705 MB. Con una ventana más larga resultó falso: a los ~50 minutos había vuelto a **275 MB**,
prácticamente el mismo valor que usaba antes con Telegram (271 MB). Los 705 MB eran memoria
que aún no se había devuelto, no un coste permanente. **El api_server no cuesta RAM extra en
reposo**; la ventana de 6 minutos con la que concluí lo contrario era demasiado corta.

En un equipo de 8 GB con 2,5 GB disponibles es viable, pero es el mayor coste de esta
integración y conviene vigilarlo. Si llega a molestar, un `systemctl --user restart
hermes-gateway` lo devuelve a ~193 MB en 4 segundos y no pierde nada (las sesiones quedan
en disco). Compensación a favor: Hermes razona en la nube, así que el modelo local de Jarvis
(`qwen3.5:4b`, 3,3 GB) ya solo se carga si Hermes falla — Ollama ahora mismo tiene **0 modelos
cargados**, que es ~3 GB que antes se usaban en cada pregunta.


## B.8 Verificación final con tráfico real (17:33–17:36)

Walter reinició Jarvis. Proceso nuevo **PID 41032**, arrancado 17:33:14, cargando el código
modificado a las 16:47. El proceso viejo (3195) ya no existe.

**Prueba definitiva** — en `~/.hermes/state.db`, tabla `session_model_usage`, la sesión
`jarvis-telegram-5761730896` registra:

| Dato | Valor |
|---|---|
| Llamadas al modelo | 17 (+2 de generación de títulos) |
| Tokens de entrada | 88.079 |
| Primera actividad | 16:45:13 (mis pruebas) |
| **Última actividad** | **17:35:10 — después del reinicio de las 17:33:14** |

Es decir: un mensaje real de Telegram entró por el Jarvis nuevo y llegó hasta Hermes.
**El puente está en servicio.** La sesión `jarvis-pc` aún no tiene actividad: la voz del PC
no se ha usado desde el reinicio.

### Estado del equipo con todo en marcha

| Componente | RAM |
|---|---|
| `jarvis_voz.py` (PID 41032, Whisper + Kokoro) | 663 MB |
| `hermes-gateway` (api_server) | 275 MB |
| `hermes-presencia` | 9 MB |
| `ollama serve` | 17 MB — **0 modelos cargados** |
| **Total de la integración** | **~964 MB** |
| RAM disponible | 2,0 GB |

El dato que más importa: **Ollama no tiene ningún modelo cargado.** Los 3,3 GB de
`qwen3.5:4b` ya no se levantan en cada pregunta, porque Hermes razona en la nube. Antes de la
integración, cada consulta a Jarvis cargaba ese modelo. En el balance de memoria, el cambio
sale ganando.

Plataformas del gateway: `telegram: disconnected`, `api_server: connected`. Un solo bot.
