---
name: jarvis-hermes-arquitectura
description: "Cómo quedó integrado Jarvis con Hermes para control de voz del computador, y las tres trampas que ya se descubrieron"
metadata:
  node_type: memory
  type: project
  originSessionId: 32352ab6-001f-46eb-88ed-0eade6ed1316
  modified: 2026-11-06T19:52:26.595Z
---

Jarvis (OpenJarvis, `~/.openjarvis/jarvis_voz.py`) es solo la interfaz (voz Whisper+Edge
TTS y Telegram); Hermes razona y ejecuta en Linux Mint. El puente va por el **api_server
local de Hermes** en `127.0.0.1:8642`, credenciales en `~/.openjarvis/hermes.env` (600).

Desde el 4 nov 2026 las órdenes van por la **API de runs** (`~/.openjarvis/hermes_runs.py`),
no por `chat/completions`: es la única vía que emite `tool.started` (Jarvis narra en voz
alta lo que pasa), `approval.request` (Jarvis le pide permiso a Walter; sin respuesta se
deniega) y acepta `steer`/`stop` (Walter corrige o corta a mitad de tarea).
`~/.openjarvis/jarvis_tareas.py` guarda las tareas dictadas por voz como skills en
`~/.hermes/skills/<slug>/SKILL.md` — las escribe Jarvis, no el modelo, para que no se
pierdan si el modelo no llama a `skill_manage`.

**Why:** Walter quiere ver la automatización ocurrir en su propio escritorio y poder
intervenir; un asistente que solo devuelve texto al final no sirve para eso.

**How to apply:**
- La automatización es visible porque `browser.headed: true` **y** el gateway tiene
  `DISPLAY=:0` + `XAUTHORITY` por el drop-in `hermes-gateway.service.d/pantalla.conf`.
  Sin esas variables, `bot_desktop` levantaría un escritorio virtual y Walter no vería nada.
- `browser.use_real_profile` NO se puede usar: Hermes respalda `Login Data`/`Web Data` por
  SQLite y el Chrome de Walter las bloquea mientras está abierto, así que toda acción de
  navegador falla. Walter lo autorizó pero es técnicamente imposible; no reactivarlo.
- En su lugar está `browser_vault`, ya cargado y probado (4 nov 2026): handle
  `vault_07fffb62a281` para `https://broker.worbit.io` (su panel de broker), identificador
  `info.iaprosystem@gmail.com`. Bóveda local Fernet en `~/.hermes/vault/`. La carga la hace
  Walter con `hermes vault add` en SU terminal: el campo enmascarado solo existe en el CLI
  interactivo, el api_server por el que habla Jarvis no puede preguntárselo. Nunca pedirle
  la contraseña por chat. El origen debe ser `esquema://host` (`normalize_origin` descarta
  ruta y puerto por defecto, así que la barra final da igual, pero sin `https://` falla).
- `computer_use` está habilitado vía `platform_toolsets.api_server: [hermes-api-server,
  computer_use]` — el paquete `hermes-api-server` lo excluye a propósito, hay que añadirlo aparte.
- TRAMPA GRANDE (4 nov 2026): `computer_use` y `browser_vault` están **diferidos tras
  `tool_search`**, así que NO aparecen en la lista de herramientas que el modelo ve. El modelo
  gratis concluía por su cuenta que corría "en un servidor remoto", que su navegador era
  headless y que no tenía acceso al equipo de Walter, y se negaba a actuar. No es un fallo de
  configuración: `/v1/toolsets` los da como enabled y funcionan al cargarlos. La cura está en
  `CONTEXTO_ACCION` de `jarvis_voz.py`, que le dice los tres hechos (corres DENTRO del equipo
  de Walter, el navegador abre con ventana visible, y carga computer_use con tool_search antes
  de decir que no lo tienes). Se añade también ante PALABRAS_CAPACIDAD ("puedes", "tienes
  acceso", "qué herramientas"), que es donde más confabulaba.
- Hermes no tiene Telegram (`platforms.telegram.enabled: false`), así que las tareas
  programadas avisan dejando un `.txt` en `~/.openjarvis/avisos/`; Jarvis lo vigila, lo lee
  en voz alta (solo si el LOCK está libre) y lo manda al celular.
- Los 3 cron jobs de Walter ya entregan por ese buzón (arreglado el 4 nov 2026) y son de
  DOS tipos: `revision-diaria` y `auditor` son scripts `no_agent` (su stdout es la entrega),
  envueltos por `~/.hermes/scripts/{revision_diaria,auditor}_jarvis.py` sobre
  `buzon_jarvis.py`, que corre el original con `runpy` SIN modificarlo; `autoevaluacion-semanal`
  es trabajo de agente y lleva añadida al final del prompt la instrucción de escribir el
  informe en el buzón. Los scripts de cron NO aceptan argumentos y deben vivir dentro de
  `~/.hermes/scripts/`. Se editan con `hermes cron edit <id> --script X --deliver local`
  (determinista, mejor que pedírselo al modelo). `sesion-reposo` sigue pausada y en telegram.
- El `auditor.py` vigila los 4 trabajos solo por nombre y estado (existe / no pausado): no
  compara `deliver` ni `script`, así que editarlos no congela la autonomía. `congelado: True`
  en `~/.hermes/cron/auditor_state.json` viene de antes; se reanuda con `hermes-reanudar`.
- Modelo por defecto: `nvidia/nemotron-3-ultra-550b-a55b:free`. El anterior
  (`thinkingmachines/inkling:free`) dejó de ser gratis y costaba ~15 s de reintentos por orden.
- Respaldos en `~/respaldos-jarvis-hermes-2026-11-04/`. Informe:
  `~/informe-jarvis-asistente-2026-11-04.md`.
- Trampa al operar: `pkill -f` y `pgrep -f` con patrones que contengan `jarvis_voz.py` se
  encuentran a sí mismos en la línea del shell. Usar PIDs.

- El panel de Walter (`broker.worbit.io`) es React + Ant Design: rellenar `#email` con
  `.value` deja el formulario VACÍO aunque se vea lleno. Hay que usar el setter nativo de
  `HTMLInputElement.prototype.value` + `dispatchEvent(new Event('input', {bubbles:true}))`.
  Todo está en la skill `~/.hermes/skills/entrar-a-worbit-broker/SKILL.md` (v2), con los
  selectores del traderoom. Es cuenta de DINERO REAL: entrar y navegar sí, operar nunca.
- TRAMPA DE LA BÓVEDA: `browser_vault fill` SÍ escribe la contraseña, pero leer
  `#password.value` después devuelve vacío SIEMPRE, por diseño — `register_vault_redaction_value`
  registra los bytes antes de inyectarlos y `_redact_browser_output` los borra de todo
  resultado del navegador. El modelo lo interpretaba como fallo y repetía el `fill` diez
  veces. La única verificación válida es enviar y mirar la URL. (Probé subir
  `browser.inactivity_timeout` a 600 s creyendo que era eso: NO era, lo revertí a 120.)
- El traderoom abre un tour "Worbit Nueva Era" que TAPA la interfaz entera: con él abierto
  solo hay dos botones pulsables en toda la página. Se cierra con `.ant-modal-close-x` (no
  con el `aria-label="Cerrar"`). Plazos disponibles: solo 01:00, 02:00 y 05:00 (mm:ss, o sea
  1/2/5 minutos). En la web NO existe interfaz de bot ni de trading automático.
- Un Chromium huérfano de Hermes son 11 procesos y ~1 GB, y se acumulan tras cada fallo
  hasta tumbar el equipo. `~/.hermes/scripts/limpiar_navegadores.py` los mata (regla segura:
  solo si su `--user-data-dir` ya no existe). Falta programarlo: el entorno de Claude bloquea
  crear la tarea recurrente, así que lo activa Walter o se le pide a Jarvis.
- Las skills que Hermes dice haberse creado pueden NO existir (su curator rechaza el patch en
  silencio): verificar en disco. Y las que edita puede llenarlas de diagnósticos equivocados:
  revisar lo que escribe antes de darlo por bueno.

- VOZ (6 nov 2026, medido con 20 órdenes por el micrófono INTERNO del portátil ALC236):
  Whisper base daba 38 % de palabras erradas ("No, cancela eso" → "¡Pensé leyes!").
  Ahora `small` + beam 5 + `VOCABULARIO` como initial_prompt (incluye "Sí, autorizo. No,
  cancela.") = ~10 %. large-v3-turbo 10,7 % pero 12 s/frase y 2,7 GB: no sirve aquí. 4 hilos
  > 8 (4 núcleos físicos). El corte de frase lo hace Silero VAD (`escuchar()`), no el RMS fijo
  500 de OpenJarvis: el ventilador va de 184 a 638 RMS y a veces grababa 30 s. Mientras escucha,
  `silenciar_otros_audios()` mutea los sink-inputs de otros programas (Chrome con voz se metía
  en cada grabación) y los restaura. Confianza < −0,5 → pregunta "¿Dijo: …?". `CONTEXTO_PRECISION`
  va en todo lo que se manda a Hermes (verificar, citar fuente, no inventar).
- Hay DOS jarvis_voz.py: `~/jarvis_voz.py` es la versión vieja del 1 nov (sin Hermes). El
  autostart y el ícono usan `~/.openjarvis/jarvis.sh` (correcto); `~/jarvis.sh` (menú de apps)
  apuntaba a la vieja y se corrigió el 6 nov. Relanzar: `DISPLAY=:0 XAUTHORITY=~/.Xauthority
  setsid gnome-terminal --title=JARVIS -- bash ~/.openjarvis/jarvis.sh`.
- Pendiente de decisión de Walter: modelo de Hermes (nemotron gratis limita la calidad de las
  respuestas; pasar a uno de pago cuesta dinero). En el PC no se puede decir "detente" por voz
  mientras corre una tarea (el bucle espera); solo por Telegram.

Ver [[rol-director-proyectos]].
