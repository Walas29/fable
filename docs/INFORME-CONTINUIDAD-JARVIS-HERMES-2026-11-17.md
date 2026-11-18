# Informe técnico de continuidad — Jarvis + Hermes (Linux Mint)

Fecha: 17 nov 2026, 20:10. Lo preparó FABLE (Claude) para pasar el proyecto a otro asistente.
Para este informe **solo se leyó** el sistema: servicios, /proc, sockets, código y `state.db` en modo solo lectura. No se cambió nada; el único archivo nuevo es este informe. No contiene claves, tokens ni contraseñas. El id del chat de Telegram aparece como `<CHAT_ID>`.

Marcas usadas:
- **[C]** = comprobado hoy en el equipo o en una prueba registrada.
- **[D]** = dicho en documentación o código, sin prueba real.
- **[H]** = hipótesis o inferencia.
- **[P]** = pendiente de probar.

---

## 0. Resumen en 6 líneas

1. Walter habla con **Jarvis** por voz en el PC o por Telegram. Jarvis delega casi todo en **Hermes** por HTTP a `127.0.0.1:8642` (API de *runs* con eventos SSE) **[C]**.
2. El gateway de Hermes es un servicio systemd de usuario. Está **encerrado** (E1: casa en solo lectura, sin `~/.ssh` ni `~/.claude`) y dibuja en su **pantalla propia `:5`** (Xephyr, E2) **[C]**.
3. Las tareas de Telegram **ya llegan a Hermes y se ejecutan**. Hoy hubo mensajes hasta las 17:43, y una tarea lanzó un subagente que usó el navegador a las 12:51 **[C]**.
4. **Nuevo hoy (19:35, no hecho por FABLE):** un lanzador del escritorio abre **otro Hermes en `:1`** (Xephyr + openbox + `xterm -e hermes`). Ese Hermes **no** está encerrado y **no** recibe las tareas de Telegram **[C]**.
5. Respuesta corta al punto 10: las tareas de Telegram **ya** las ejecuta Hermes en su pantalla independiente y visible (`:5`). Lo que falta es una **prueba real de `computer_use` en `:5`** pedida por Telegram **[P]**. No hace falta construir nada nuevo.
6. Respaldo: `~/fable` (git) más disco D a diario y GitHub privado `Walas29/fable` **[C]**.

---

## 1. Arquitectura actual

```
Walter ─┬─ voz (micrófono PC) ─────────────┐
        └─ Telegram (texto / nota de voz) ─┤
                                           ▼
        JARVIS  ~/.openjarvis/jarvis_voz.py  (PID 263381, arrancado 17 nov 19:46, sesión gráfica de Walter, DISPLAY :0)
          · responder(texto, sesion, decir, preguntar)
          · sin internet (B22) → modelo local Ollama 127.0.0.1:11434
                                           │ HTTP + Bearer   (hermes_runs.py; respaldo hermes_cliente.py)
                                           ▼
        HERMES gateway  127.0.0.1:8642  (hermes-gateway.service, PID 1648)
          · encierro E1 · caja B20 · DISPLAY=:5 (E2)
          · modelo del api_server: deepseek-flash (proveedor deepseek); subagentes gratis (E5)
          · herramientas: terminal, archivos, browser_* (Chromium headed), computer_use (cua-driver), vision_analyze (E6)
                                           │
                                           ▼
        Pantalla :5  = Xephyr «Hermes — pantalla propia» (hermes-pantalla.service), ventana visible en el escritorio :0

        Retorno asíncrono: cron de Hermes → ~/.openjarvis/avisos/ → Jarvis (vigilar_avisos) → voz / Telegram
```

- **[C]** Jarvis es un solo proceso: `~/.openjarvis/src/.venv/bin/python ~/.openjarvis/jarvis_voz.py`. Lo lanza `~/.config/autostart/jarvis.desktop` a través de `~/.openjarvis/jarvis.sh`, que exporta `JARVIS_NUM_CTX=4096`.
- **[C]** El Telegram propio del gateway de Hermes está **apagado** (`platforms.telegram.enabled: False` en `~/.hermes/config.yaml`). Telegram lo atiende **Jarvis**. Dentro de Hermes, las conversaciones de Telegram aparecen con `source = api_server`.
- **[C]** Puertos: solo `127.0.0.1:8642` (hermes, PID 1648) y `127.0.0.1:11434` (Ollama). Nada escucha hacia fuera.

## 2. Telegram (todo en `~/.openjarvis/jarvis_voz.py`)

| Paso | Función o línea | Detalle |
|---|---|---|
| Arranque | `iniciar_telegram()` (≈l.774) | Lee `~/.openjarvis/telegram.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) y lanza `Telegram.bucle` en un hilo. |
| Recepción | `Telegram.bucle` (≈l.722) | *Long polling* `GET https://api.telegram.org/bot…/getUpdates?timeout=50&offset=…`. Cada mensaje se atiende en su propio hilo con `_atender_seguro`. |
| Autorización | `_atender` | El primer chat que escribe queda vinculado (`guardar_chat_id`). Mensajes de cualquier otro chat se ignoran. |
| Sesión | — | `sesion = f"jarvis-telegram-v2-{chat}"`, que se envía a Hermes como `session_id` y en la cabecera `X-Hermes-Session-Id`. Hermes conserva el hilo de la conversación. |
| Nota de voz | `descargar(file_id)` → `ogg_a_array()` → `transcribir_array()` | `getFile` y descarga del OGG. faster-whisper `small` en CPU con VAD Silero (`MODELO_STT="small"`, `CONFIANZA_MIN=-0.5`, filtro `ALUCINACIONES`). Responde «🎙️ Entendí: …». |
| Permiso pendiente | `PERMISOS[sesion]` | Si Hermes espera una autorización, el mensaje siguiente se toma como la respuesta (`es_si`). |
| Tarea en curso | `hermes_runs.run_activo(sesion)` | Palabras de `DETENER` → `run.parar()` (POST stop). Cualquier otro texto → `run.guiar(texto)` (POST steer). |
| Orden nueva | `responder(...)` | Ver §4. Durante la tarea se envía «typing» (`tecleando`). |
| Respuesta | `texto(chat, …)` → `sendMessage` | Si el origen fue `local`, añade «respondió el modelo local». |
| Voz de vuelta | `nota_de_voz()` → `sendVoice` | Solo si Walter mandó una nota de voz. TTS Edge (`voz_edge.py`) y, sin red, Kokoro (`VOZ="ef_dora"`). |

**[C] Funciona en real:** 1 258 mensajes en la sesión `jarvis-telegram-v2-<CHAT_ID>`. El último fue el 17 nov a las 17:43.

## 3. API de Hermes

- **Dirección:** `http://127.0.0.1:8642`. Jarvis la lee de `HERMES_API_URL` en `~/.openjarvis/hermes.env`; por defecto `http://127.0.0.1:8642/v1`.
- **Autenticación:** cabecera `Authorization: Bearer <HERMES_API_KEY>`. Esa clave debe ser igual a `API_SERVER_KEY` de `~/.hermes/.env`, porque está **duplicada a propósito en dos archivos**: si se rota, hay que cambiarla en los dos.
  - Variables del servidor (solo nombres): `API_SERVER_KEY`, `API_SERVER_HOST`, `API_SERVER_PORT`.
  - **[C]** `/v1/capabilities` sin clave responde `gateway_auth_failed`, es decir, la clave se exige.
- **Cabecera de sesión:** `X-Hermes-Session-Id`, que Hermes anuncia en `/v1/capabilities` como `session_continuity_header`.
- **Endpoints usados:**

| Método y ruta | Uso |
|---|---|
| `GET /health` | Salud, sin clave. **[C]** 200. |
| `POST /v1/runs` | `{"model":"hermes-agent","input":…,"session_id":…}` → `run_id` |
| `GET /v1/runs/{id}/events` | SSE: `tool.started`, `tool.completed`, `approval.request`, `run.completed`, `run.failed`, `run.interrupted`, `run.cancelled`, `run.stopped` |
| `GET /v1/runs/{id}` | Estado consultable. Se usa si el SSE termina sin evento final. |
| `POST /v1/runs/{id}/approval` | `{"choice":"once"\|"session"\|"always"\|"deny", "request_id":…}` |
| `POST /v1/runs/{id}/steer` | `{"input": "…"}` |
| `POST /v1/runs/{id}/stop` | Cancela la tarea. |
| `POST /v1/chat/completions` | Vía simple de respaldo (`hermes_cliente.preguntar`). |

- **Modelo del api_server [C]:** `platforms.api_server.extra.model_routes.hermes-agent = deepseek-flash` con proveedor `deepseek`. El modelo por defecto del resto (cron) es `nvidia/nemotron-3-ultra-550b-a55b:free` vía OpenRouter.
- **Aprobaciones [C]:** `approvals.mode: smart`, `timeout: 1800`, más una lista `deny` de patrones: lectura de `.env`, `auth`, `vault`, `.ssh/id_*`, `curl|bash`, manipular el cron, etc.

## 4. `~/.openjarvis/hermes_runs.py` (282 líneas)

- `ejecutar(texto, sesion="jarvis-pc", al_progreso=None, pedir_permiso=None)`: hace `POST /v1/runs` con un timeout de 60 s, crea un `Run` y lo registra en `_en_curso[sesion]` (protegido con `_candado`). Después llama a `run.escuchar()` y devuelve el texto final.
- `class Run`:
  - `escuchar()` lee el SSE. El timeout es `ESPERA` (read 180 s).
  - Por cada evento llama a `narrar(evento)` y genera frases en español. Las herramientas de `CALLADAS` no se narran, y si se repite la misma frase solo cuenta los pasos.
  - Llama a `al_progreso(frase)`. En Telegram eso es `_decir(chat)`; en el PC, la voz.
- **Autorizaciones:**
  - Ante `approval.request` llama a `pedir_permiso(ev)`. Cualquier error o una elección no permitida se convierte en `"deny"`.
  - Después llama a `responder_permiso(eleccion, request_id)`.
  - En `jarvis_voz.responder` el permiso pasa por `_con_arbitro(permiso, decir)`, que le pregunta a Walter. Un sí cuenta como `"once"`; un no o la falta de respuesta, como `"deny"`.
  - El tiempo esperando a Walter no cuenta como silencio.
- **B14, corte por silencio:** `HermesMudo` se lanza si no llega ningún evento de trabajo en `HERMES_SILENCIO_MAXIMO` segundos (300 por defecto); antes avisa a los `HERMES_SILENCIO_AVISO` (60). Los latidos no cuentan. **[P]** Nunca se ha disparado en real.
- Otros métodos: `guiar(texto)` (steer), `parar()` (stop), `run_activo(sesion)`.

**Orden de caída en `jarvis_voz.responder()`:**
1. Primero intenta `hermes_runs.ejecutar`.
2. Si salta `HermesMudo`, contesta un mensaje fijo, salvo que se haya caído internet; en ese caso responde el modelo local.
3. Ante cualquier otro error prueba `hermes_cliente.preguntar`.
4. Si eso también falla, contesta el modelo local `j.ask(...)` (OpenJarvis con Ollama).

Antes de enviar la orden, `responder` añade `CONTEXTO_ACCION` y `CONTEXTO_PRECISION` al texto, y `_orden_de_tarea` atiende las tareas aprendidas (`jarvis_tareas.py`).

## 5. `~/.openjarvis/hermes_cliente.py` (87 líneas)

- `_conf()` lee `~/.openjarvis/hermes.env` y deja `URL` (`HERMES_API_URL`) y `CLAVE` (`HERMES_API_KEY`).
- `configurado()` comprueba que hay clave.
- `disponible(espera=3.0)` llama a `GET /health`.
- `preguntar(texto, sesion)` hace `POST {URL}/chat/completions` con Bearer y `X-Hermes-Session-Id`. Timeouts: connect 5 s, read 300 s.
- No lanza procesos: habla con el gateway, que ya está corriendo.

## 6. Pantallas virtuales

| Pantalla | Qué es | Quién la creó | Quién la usa |
|---|---|---|---|
| `:0` | Xorg real del escritorio de Walter (lightdm) | Sistema | Walter, Jarvis y la ventana de `:5` |
| **`:5`** | `Xephyr :5 -screen 1280x800 -resizeable -nolisten tcp -br -no-host-grab -title "Hermes — pantalla propia"` | `hermes-pantalla.service` (E2, FABLE, 16 nov) | **El gateway de Hermes**: `/proc/1648/environ` tiene `DISPLAY=:5` y `XAUTHORITY=` vacío **[C]**. Es la que usan las tareas de Telegram y de la voz. |
| `:1` | `Xephyr :1 -screen 1280x700 -resizeable` + `openbox` + `xterm -e hermes` | `~/bin/hermes-escritorio.sh`, lanzado desde `~/Escritorio/Hermes.desktop` («Hermes - Escritorio independiente»). Los dos archivos se crearon el **17 nov a las 19:35** y no los hizo FABLE. | Un **Hermes de consola (CLI) aparte**, PID 260595, que **no** es el gateway. |

**Hallazgos sobre `:1` [C]:**
- El Hermes de `:1` corre en la sesión de escritorio (`session-c2.scope`) con `NoNewPrivs: 0`. Está **fuera del encierro E1 y de la caja B20**: puede leer `~/.ssh`, `~/.claude`, los `.env.bak`, etc.
- Jarvis y Telegram **no** le envían nada: Jarvis habla solo con el gateway (`:8642`).
- Lo que se le pida en esa terminal se ejecuta en `:1` con todos los permisos del usuario.
- El script tiene detalles que conviene saber:
  - comprueba `pgrep -x openbox` para todo el sistema, no solo para `:1`;
  - usa el `hermes` del PATH, con la configuración de `~/.hermes`, la misma que el gateway;
  - deja el registro de openbox en `/tmp/hermes-openbox.log`.
- **[H]** Puede que la caída de `:5` a las 19:37:59, dos segundos antes de que arrancara `:1`, esté relacionada con ese lanzamiento. No está comprobado. systemd la reabrió a los 5 s y el contador de reinicios va en 10; el anterior fue a las 07:37, al arrancar el equipo.

**Recomendación:** si el objetivo es que Walter **vea** trabajar a Hermes, eso ya existe: es la ventana «Hermes — pantalla propia», que muestra `:5`. La pantalla `:1` duplica la idea y además salta las protecciones. Lo que se haga con ella lo decide Walter. No se tocó.

## 7. Servicios (systemd de usuario, `~/.config/systemd/user/`)

### `hermes-gateway.service`: activo, PID 1648, desde el 17 nov 07:36:57, 0 reinicios **[C]**

- `ExecStart`: `/home/walas/.hermes/hermes-agent/.hermes/bin/hermes gateway run`, con `WorkingDirectory=/home/walas/.hermes`.
- Variables de entorno: `HERMES_HOME=/home/walas/.hermes`, `HERMES_SUPERVISED_CHILD=1`.
- Reinicio: `Restart=always`, `RestartSec=5`. El código de salida 75 provoca reinicio y el 78 lo impide. `ExecReload` envía `kill -USR1`.
- Dependencias: `After=network-online.target hermes-pantalla.service`, `Wants=network-online.target hermes-pantalla.service`.

Drop-ins en `hermes-gateway.service.d/` (se aplican en orden alfabético; el último gana):

| Drop-in | Qué hace | Variables (nombres) |
|---|---|---|
| `pantalla.conf` | `DISPLAY=:0`, que pisa el siguiente | `DISPLAY`, `XAUTHORITY` |
| `b20-caja.conf` (B20) | Pone `~/.local/lib/fable-b20` delante en el PATH y cambia la shell. Efecto conocido e inofensivo: Hermes no abre bash «de inicio de sesión» | `PATH`, `SHELL`, `HERMES_NATIVE_FILE_READ=0`, `B20_HOME_REAL` |
| `b21-encierro.conf` (E1) | `NoNewPrivileges`, `ProtectSystem=strict`, casa en solo lectura, escritura solo en las rutas de la lista, `InaccessiblePaths` | — |
| `zz-pantalla-propia.conf` (E2) | `Wants/After=hermes-pantalla.service`, `DISPLAY=:5`, `XAUTHORITY=` vacío | `DISPLAY`, `XAUTHORITY` |

Detalles de E1:
- Escritura permitida: `~/.hermes`, `~/hermes-trabajo`, `~/.cache`, `~/.local/state/hermes`, `~/.openjarvis/avisos`, `~/fable/fable/salud/informes`, `/mnt/Datos/SuperHermes`, `~/.config/browser-harness`, `~/.config/google-chrome-for-testing`, `%t`, `~/.cua-driver`, `~/Escritorio`, `~/Descargas`, `~/Documentos`, `/tmp` y `/var/tmp`.
- Solo lectura aunque estén dentro de `~/.hermes`: `config.yaml`, `SOUL.md`, `scripts` y `hooks`.
- Invisibles para Hermes: `.claude`, `.ssh`, `.gnupg`, los perfiles de Chrome, Chromium y Mozilla, `keyrings`, `.password-store`, `telegram.env` y `.env.bak-*`.
- Queda también `b21-encierro.conf.fallido.20261116-104049`. Es un resto del primer intento; systemd no lo carga porque no termina en `.conf`.

### `hermes-pantalla.service`: activo, PID 260600, 10 reinicios acumulados **[C]**

- Ejecuta Xephyr `:5` dentro de `:0` (`DISPLAY=:0`, `XAUTHORITY=/home/walas/.Xauthority`).
- `Restart=always` con `RestartSec=5`: si Walter cierra la ventana, vuelve a abrirse.
- No tiene `[Install]`: arranca porque el gateway lo pide con `Wants=`.

### `hermes-presencia.service`: activo, PID 1654 **[C]**

- Ejecuta `presencia.py` (`%h/.hermes/scripts/presencia.py`) con el Python 3.14 de Hermes.
- Entorno y límites: `DISPLAY=:0`, `Nice=10`, `MemoryMax=80M`, `Restart=always`.
- Dependencias: `After=graphical-session.target hermes-gateway.service`, `WantedBy=default.target`.
- Función: congela o libera la sesión de reposo de Hermes según Walter use o no el PC. Que esa sesión se detenga con «-15» es normal: libera RAM.

### Fuera de systemd

- Jarvis arranca por autostart.
- El crontab de Walter tiene dos líneas:
  - `*/5 * * * * python3 ~/.openjarvis/puente_cron.py`;
  - `17 * * * * bash ~/fable/respaldos/respaldo-diario.sh`.
- El cron interno de Hermes tiene 7 tareas activas (entre ellas `salud-fable`, cada hora) y 1 en pausa (`sesion-reposo`).

## 8. Archivos modificados y copias de seguridad

Todas las copias de seguridad están en `~/.claude/backups/`. El historial completo está en `~/fable/docs/REGISTRO-MEJORAS.md` y en `~/fable/fable/memoria/episodica/`.

| Cambio | Archivo de producción | Copia de seguridad (antes del cambio) | Vuelta atrás |
|---|---|---|---|
| B14 (corte por silencio) | `~/.openjarvis/hermes_runs.py`, `jarvis_voz.py` | `jarvis.20261114-102600.pre-B14.tar.gz` | restaurar el tar |
| B22 (sin internet) | `jarvis_voz.py` + `jarvis_red.py` nuevo | `jarvis.20261116-100933.pre-B22.tar.gz` | restaurar el tar |
| B23 (Chrome sin sonido) | `jarvis_voz.py` (`silenciar_otros_audios` → `_devolver_por_nombre`) | `jarvis_voz.py.20261116-121851.pre-B23` | `python3 ~/fable/propuestas/B23/aplicar_audio.py quitar` |
| B19, E5, E6, B25 | `~/.hermes/config.yaml` | `config.yaml.*.pre-B19-aplicar`, `pre-E5-aplicar`, `pre-E6-aplicar`, `pre-B25` | `vision.sh quitar` / `subagentes.sh` / `hook_parche.py quitar`, y después `aceptar_config` |
| B20 (caja) | drop-in `b20-caja.conf` | — | quitar el drop-in |
| E1 (encierro) | drop-in `b21-encierro.conf` + parche de `~/.hermes/scripts/auditor.py` | `auditor.py.20261116-104145.pre-E1` | `bash ~/fable/encierro.sh` (lleva instrucciones) |
| E2 (pantalla `:5`) | `hermes-pantalla.service` + `zz-pantalla-propia.conf` | — | `bash ~/fable/pantalla.sh escritorio` |
| B24 (voz de Hermes) | edge-tts 7.2.7 → 7.3.1 en el entorno de Hermes | `hermes-edge-tts-7.2.7.20261116-124235.tar.gz` | `bash ~/fable/voz-hermes.sh revertir` |
| Respaldo diario | crontab de Walter | `crontab.20261116-133649.pre-respaldo-diario` | quitar la línea |

**Problemas pendientes [C/D]:**
- La pantalla `:1` sin encierro (§6).
- OpenRouter con saldo −0,18 USD: los modelos gratis siguen, pero con límites bajos.
- DeepSeek con unos 3,70 USD.
- E0: claves viejas en `~/.hermes/.env.bak-*`. Hermes no las ve, pero quizá siguen activas.
- `hermes update` puede deshacer B24 y otros parches. El chequeo horario lo vigila con `parches.py`.
- Tras arrancar el equipo, el cron corre antes de que haya red (P4).
- La RAM es justa: 11,7 GB.
- El chequeo de las 18:00 marcó una acción de riesgo alto (sin revisar todavía): `python3 ~/fable/fable/salud/auditor_posteriori.py --horas 1`.
- El llavero de GNOME es legible desde E1 por D-Bus: no guardar ahí claves importantes.

## 9. Pruebas

**Funcionaron [C]:**
- Arranque completo tras el reinicio real del 16 nov a las 13:15 (gateway, presencia, `:5`, Ollama, Jarvis y Telegram).
- E1:
  - encierro verificado tras el reinicio;
  - tarea real de navegador dentro del encierro (16 nov 10:55).
- E2: Jarvis mandó abrir Wikipedia y la ventana de Chrome apareció en `:5` y no en `:0` (16 nov 11:23).
- Telegram:
  - 71 llamadas en 24 h, con mediana de 3 s;
  - mensajes hasta hoy a las 17:43;
  - subagente con `browser_exec` lanzado desde Telegram (17 nov 12:51).
- `computer_use` desde Telegram: último uso el 13 nov a las 10:16, **antes** de E2, es decir, en `:0`.
- E6, visión: 2 usos reales por la API.
- B24, voz de Hermes: MP3 generado.
- B23: prueba real de Walter con micrófono y Chrome sonando.
- Respaldo diario a D más GitHub, incluido el fallo provocado de la subida y su reintento.
- Pruebas de FABLE: chequeo 19/19, parches 7/7 y audio 6/6.

**Fallaron y se corrigieron [C]:** Chrome silenciado, el validador desincronizado, el 403 de Edge TTS, la primera instalación de E1 (deshecha sola por un fallo de la comprobación) y la lectura de `/proc` dentro de E1.

**Sin probar en real [P]:**
- **`computer_use` en `:5` pedido por Telegram.** Solo se probó cua-driver en `:5` con la sonda de E2 el 16 nov a las 08:55, fuera de una tarea real.
- B22 con el wifi apagado (Walter la pospuso).
- El corte B14 a los 5 minutos.
- DeepSeek sin saldo → caída al modelo gratis.
- Visión pedida por voz o por Telegram.

## 10. Siguiente paso recomendado

Que Hermes ejecute en su propia pantalla visible lo que llega por Telegram **ya está montado**. La cadena es: Telegram → `jarvis_voz.Telegram._atender` → `responder` → `hermes_runs.ejecutar` → gateway (E1, `DISPLAY=:5`) → navegador o `computer_use` en `:5` → ventana visible en `:0`. **No hay que reinstalar ni reconstruir nada.** Falta **una prueba real** con el escritorio a la vista:

1. Comprobar el punto de partida:
   ```bash
   systemctl --user is-active hermes-gateway hermes-pantalla
   tr '\0' '\n' < /proc/$(systemctl --user show hermes-gateway -p MainPID --value)/environ | grep '^DISPLAY'   # espera DISPLAY=:5
   ```
2. Walter manda por Telegram algo como: «Usa computer_use: abre la calculadora en tu pantalla y calcula 12 × 7».
3. Verlo: la ventana «Hermes — pantalla propia» debe mostrar la acción, y la pantalla real `:0` no debe cambiar.
   ```bash
   DISPLAY=:5 xwininfo -root -children | head -20   # ventanas dentro de :5
   python3 - <<'EOF'
   import sqlite3; c=sqlite3.connect('file:/home/walas/.hermes/state.db?mode=ro',uri=True)
   for r in c.execute("select datetime(timestamp,'unixepoch','localtime'),tool_name from messages where session_id like 'jarvis-telegram-v2-%' and role='tool' order by timestamp desc limit 10"): print(r)
   EOF
   ```
4. Si `computer_use` falla en `:5`:
   - revisar en `journalctl --user -u hermes-gateway` errores de display y entradas de «Read-only file system»;
   - comprobar que `~/.cua-driver` sigue en las rutas de escritura de E1.

   **[H]** `:5` no tiene gestor de ventanas, porque el Xephyr arranca con `-br` y sin openbox. Algunas aplicaciones pueden abrirse sin marco o en la posición 0,0. Si eso estorba, añadir un gestor de ventanas **dentro de `:5`** es un cambio pequeño, pero toca producción: necesita el sí de Walter.
5. Decidir sobre `:1`. Si Walter quiere conservar el lanzador, lo prudente es usarlo solo para conversar en la consola y cerrarlo después, porque corre sin protecciones. La alternativa es que el lanzador solo **muestre** `:5` en lugar de crear otro Hermes. Lo decide Walter.

## Comandos de diagnóstico útiles

```bash
# Estado de los servicios y del API
systemctl --user status hermes-gateway hermes-pantalla hermes-presencia --no-pager
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8642/health
ss -ltnp | grep -E '8642|11434'
ls ~/.config/systemd/user/hermes-gateway.service.d/

# Pantallas
ls -la /tmp/.X11-unix/
ps -eo pid,etime,args | grep -E 'Xephyr|Xorg' | grep -v grep
journalctl --user -u hermes-pantalla --since today --no-pager | tail

# Jarvis
pgrep -af jarvis_voz.py
gio launch ~/.config/autostart/jarvis.desktop      # reabrir Jarvis

# Salud y seguridad (FABLE)
python3 ~/fable/fable/salud/chequeo.py
python3 ~/fable/fable/salud/parches.py              # vacío = todos los parches siguen puestos
python3 ~/fable/fable/salud/auditor_posteriori.py --horas 24
tail ~/fable/respaldos/respaldo-diario.log
```

Documentación de referencia en `~/fable/docs/`: `PENDIENTES.md`, `AUDITORIA-GENERAL-JARVIS-2026-11-16.md`, `REGISTRO-MEJORAS.md` y, en `~/fable/fable/memoria/semantica/`, `trampas-conocidas.md`.
