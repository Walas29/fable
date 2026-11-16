# Trampas conocidas (capa semántica) — errores ya cometidos y su solución

Formato: **síntoma → causa → regla**. Heredadas de la memoria de Claude (`jarvis-hermes-arquitectura.md`) y de la auditoría del 12 nov 2026.

1. **Hermes dice que corre en un servidor remoto y que no tiene acceso al equipo** → `computer_use` y `browser_vault` están diferidos tras `tool_search`, el modelo no los ve → `CONTEXTO_ACCION` en `jarvis_voz.py` le dice los tres hechos (corre dentro del equipo, navegador visible, cargar `computer_use` antes de negar). No es fallo de configuración.
2. **Toda acción de navegador falla con `use_real_profile`** → Hermes respalda `Login Data` por SQLite y Chrome la bloquea → usar `browser_vault`; nunca reactivar `use_real_profile`.
3. **El modelo repite `browser_vault fill` diez veces** → leer `#password.value` devuelve vacío por diseño (redacción) → verificar enviando el formulario y mirando la URL.
4. **El formulario de `broker.worbit.io` queda vacío aunque se vea lleno** → React + Ant Design ignoran `.value` → setter nativo de `HTMLInputElement.prototype.value` + `dispatchEvent(new Event('input', {bubbles:true}))`.
5. **El traderoom no responde a clics** → tour "Worbit Nueva Era" tapa la interfaz → cerrar con `.ant-modal-close-x`.
6. **El equipo se arrastra o se cuelga tras usar Hermes** → Chromium huérfanos (11 procesos, ~1 GB cada uno) → `limpiar_navegadores.py`; programarlo (hoy pausado).
7. **`pkill -f jarvis_voz.py` mata la terminal propia** → el patrón se encuentra a sí mismo → usar PIDs.
8. **Hermes afirma haber creado una skill que no existe** → su curator rechaza el patch en silencio → verificar en disco siempre.
9. **Whisper entiende "¡Pensé leyes!" por "No, cancela eso"** → modelo `base` con 38 % de error → `small` + beam 5 + `VOCABULARIO`; Silero VAD en vez de umbral RMS fijo.
10. **Chrome con voz se mete en cada grabación** → `silenciar_otros_audios()` mutea sink-inputs mientras escucha.
11. **Jarvis no avisa de tareas programadas** → Hermes no tiene Telegram → buzón `~/.openjarvis/avisos/` + `puente_cron.py`.
12. **Un modelo `:free` deja de serlo sin aviso** (`inkling:free`) → OpenRouter cambia condiciones → registro en `agentes/proveedores.md` y fallback en cascada.
13. **`~/jarvis.sh` lanzaba la versión vieja** → dos `jarvis_voz.py` → el activo es `~/.openjarvis/jarvis_voz.py`; el de `~/` es obsoleto.
14. **Subir `browser.inactivity_timeout` no arregló la bóveda** → era la trampa 3 → revertido a 120.
15. **Permisos 777 en skills y USER.md de Hermes** (auditoría 12 nov) → 771 elementos heredados del paquete de Hermes → normalizar a 700/600 con `propuestas/B1/permisos-b1.sh` (pendiente de autorización). **Ver la corrección de severidad en el punto 18: no es explotable hoy.**
16. **El entorno de Claude bloquea crear tareas recurrentes** → lo programa Walter o se le pide a Jarvis/Hermes.
17. **"6 de 7 cron de Hermes pausados" (error de FABLE, 12 nov 2026)** → `jobs.json` no tiene campo `paused`; un print improvisado mostró `enabled` bajo esa etiqueta y se leyó al revés → los campos son `enabled` y `state`; confirmar con `hermes status` antes de afirmar nada sobre el cron. Un dato que decide una propuesta se verifica por dos vías.
18. **Severidad inflada por no mirar la cadena de padres (error de FABLE, 12 nov 2026)** → dije que los 777 de `~/.hermes/skills` eran "Alto" → `/home/walas` es 750 y `~/.hermes`/`skills` son 700, así que ningún otro usuario los alcanza: riesgo latente, no activo. Un permiso abierto solo cuenta si todos los padres son atravesables; y los enlaces simbólicos son siempre 777 en Linux (no son hallazgo).
19. **Contar permisos solo en el primer nivel** → dio 32 elementos cuando hay 771 recursivos → usar `find` recursivo con `! -type l`.
20. **"stdout del hook llega a Telegram"** → falso: `agent/shell_hooks.py::_parse_response` solo acepta JSON (`{"context": ...}` se inyecta al modelo); texto plano se descarta con warning. Telegram está apagado en Hermes: la vía real al celular es el buzón de Jarvis.
21. **"Groq no tiene plan Free público" (error de FABLE, 12 nov; corregido 13 nov)** → `docs/rate-limits` tiene pestañas JS (Free / Developer) y WebFetch solo devolvió una → Free SÍ cubre `qwen/qwen3.8-27b`, Whisper y gpt-oss (no los llama). Los precios de `docs/models` son del plan Developer. **Páginas con pestañas: leer el DOM con el navegador, no con WebFetch.**
23. **Los hooks de Hermes no bloquean inferencias** → solo `pre_tool_call` es bloqueante; `pre_llm_call` y `pre_api_request` son contexto/observabilidad → el bloqueo real está en el proveedor (Model Permissions), en las claves disponibles, en iron-proxy (no instalado) o en el sandbox.
24. **Verificar contra producción también escribe en producción (error de FABLE, 13 nov)** → `validate.py` sin `--sin-log` añadió 4 entradas al log real `~/.hermes/logs/config-validator.log` → contra la config real, siempre `--sin-log --sin-buzon`. Y `cat > archivo` trunca: no sirve como "crear si no existe".
25. **Un hook de Hermes se lanza con el `python3` del PATH del momento** → el Python del sistema tiene PyYAML y el de Hermes solo `hermes_yaml` → los scripts de hook deben funcionar con ambos (la v1 falló una vez el 12 nov por esto).
26. **Ejecutar `hermes` fuera de lo normal puede re-materializar su Python empaquetado (error de FABLE, A6, 12 nov 12:34)** → la copia vieja (`.previous-python-…`) tenía paquetes instalados a mano (PyYAML, faster-whisper) y se perdieron → `auditor` y `revision-diaria` muertos desde las 12:40 sin que nadie lo notara durante ~19 h. Regla: tras cualquier evento sobre Hermes, revisar `last_status` de TODOS los cron en `jobs.json`; nunca depender de paquetes instalados a mano en el Python de Hermes (usar extras gestionados o `hermes_yaml`).
27. **`auditor.py --aceptar` borra `congelado`** → reescribe el estado entero aunque `sesion-reposo` siga pausada → el auditor dispara después una alarma falsa → para aceptar solo un cambio de config usar `propuestas/comun/aceptar_config.py`.
28. **El reloj arranca 5 h adelantado** (`RTC in local TZ: yes` con el RTC en UTC) → los cron de Hermes quedan programados en la hora falsa y no corren hasta ~5 h después de cada arranque → B12 (`timedatectl set-local-rtc 0`, lo hace Walter).
29. **Probar con el intérprete equivocado (error de FABLE, B11 v1, 13 nov)** → supuse por el código que los cron corren con el Python de la venv; en este equipo corren con el Python BASE de Hermes (sin hermes_yaml ni ruamel) → un control negativo que da "el mismo mensaje" no prueba que el entorno sea el real. Regla: la prueba válida de un cron es una ejecución real (`hermes cron run <id>` + `last_status`), y las de copia deben usar `~/.hermes/tools/python-*/bin/python3` directo.
22. **`import yaml` en scripts de Hermes** → el venv y el Python empaquetado NO tienen PyYAML (sí `ruamel` vía `hermes_yaml`); funciona solo si el intérprete es el del sistema.
30. **`sesion-reposo` entrega a `telegram`, pero el gateway de Hermes ya no tiene Telegram (lo lleva Jarvis)** → al reanudarla (C3, 13 nov 15:23) el preflight de Hermes la bloquea (`blocked_config`, sin llamar al modelo ni cobrar), pero `reposo_gate.py` ya contó la sesión (1 de 5 y 1,5 h de espera) → antes de reanudar un trabajo, revisar que su `deliver` exista.
31. **`os.killpg` sobre un proceso hijo del gateway** → si el hijo no tiene grupo propio, se mata también al gateway → el limpiador B5 comprueba que el grupo no sea el del gateway ni el suyo antes de usar killpg.
32. **`last_status=ok` de `sesion-reposo` no prueba que la sesión terminó bien** → corre cada 2 min y casi siempre es el portero diciendo "no toca"; un corte de la sesión real queda tapado por el tick siguiente → la prueba válida es un informe nuevo en `~/hermes-trabajo/informes/` y el `agent.log` (`cron_a1f90b93afa0_*`).
33. **Groq Free como respaldo del agente principal** → su límite de entrada (7.000 tokens/min) es menor que cualquier prompt de Hermes (21–230 mil) → 413 inmediato, el respaldo no rescata nada. Sirve solo para auxiliares pequeños. Antes de poner un proveedor en la cadena de respaldo, comparar su límite de entrada con el tamaño real de contexto de los registros.
34. **Confirmar la causa con las horas antes de escribirla en memoria** → atribuí la lentitud a la congelación sin comparar las horas del registro de presencia; la llamada terminó 3 min 33 s antes de la congelación.
35. **Citar una cifra de un subconjunto como si fuera del total** → dije «solo 3 llamadas superaron 240 s» tras filtrar por salidas ≥1.000 tokens; el total era 17 → recalcular sobre el conjunto completo antes de fijar un umbral y decir sobre qué conjunto se midió.
36. **El validador v2.2 trata todo lo que cuelga de `auxiliary:` como una tarea** → `free_only`, `openrouter_model`, `transient_retries` dan FALLO falso → v2.3 los reconoce; instalar el validador ANTES de cualquier config que los use. Lo detectó la prueba de aplicar B13 sobre una copia: probar siempre el parche completo con el validador real.
37. **Ejecutar Python de Hermes con `HERMES_HOME` temporal NO es una copia inocua** → el lanzador prepara un entorno aislado y descarga/instala dependencias con `uv` (~290-400 MB y red por cada directorio nuevo), y yo lo anoté como «sin red» → para auditar código de Hermes: leerlo (`ast`, `grep`), usar `sqlite3` sobre una copia de `state.db` y probar los scripts propios; ejecutar Hermes solo en el sandbox autorizado (Nivel 2). Si ocurre: borrar los temporales propios y comprobar las sumas de config.yaml, validador, presencia, auditor y su estado.
38. **`auxiliary:` de Hermes mezcla tareas y ajustes, y trae más tareas de las que el validador conocía** → comparar el validador con los valores por defecto de la versión instalada de Hermes (la prueba nueva lo hace con `ast`) cada vez que Hermes se actualice.
39. **Un respaldo con ventana menor que la sesión viva destruye contexto** → Hermes compacta a la fuerza y, si el resumen falla, aplica un resumen determinista («Decisiones: ninguna recuperable») → 13 nov 11:11, 507 de 583 mensajes de Jarvis al caer a Groq (131k) con 265k → ningún respaldo del agente con ventana menor que la sesión (ni Groq ni Cerebras 64k).
40. **Un tiempo de lectura HTTP no detecta un modelo mudo si el servidor manda latidos** → el api_server de Hermes envía `: keepalive` cada 10 s; el `read=180` de Jarvis nunca salta y Jarvis puede esperar 30+ min → hace falta un plazo total y eventos de trabajo distintos del latido.
41. **Antes de citar una cifra de velocidad de un proveedor, comprobar que la llamada tuvo éxito** → dije «Groq 0,66 s» para una llamada que había devuelto 413 → mirar `failure_class` en la telemetría.
42. **Una orden amplia de Walter («cambia lo que tengas que cambiar») no desbloquea producción** → el clasificador de Claude Code exige autorización directa y concreta → dejar un instalador único (`instalar-fable.sh`) que Walter ejecuta en su terminal, con ensayo y deshacer.
43. **Los bancos contra modelos gratis de OpenRouter comparten el límite de 20 peticiones/min (y 1.000/día) con Hermes** → varios bancos seguidos devolvieron 429 y pudieron dejar sin cuota a los cron → espaciar las ejecuciones y no interpretar un 429 como fallo del modelo.
44. **`approvals.deny` (globs) no es una frontera de seguridad contra un modelo** → el 15 nov declaré «B19: APROBADO» tras 16 casos; la auditoría encontró 15 fugas reales (comodines `.e*`, `.env.bak-*`, variables, base64|sh, python, find/grep/tar, script escrito y luego ejecutado, `search_files`) → los globs solo frenan errores torpes; los secretos solo se protegen con aislamiento (sandbox del terminal, otro usuario) o con claves de bajo privilegio. Antes de aprobar un control de seguridad, atacarlo con evasiones, no solo con los casos que se diseñaron para pasar.
45. **Nunca sondear si un archivo de producción es escribible escribiendo en él** → el 15 nov una sonda hizo `echo x >> ~/.hermes/config.yaml` dentro de un sandbox; salió bien solo porque el sandbox lo impidió → usar `[ -w archivo ]` (respeta montajes de solo lectura) o archivos de sonda propios en carpetas, nunca un archivo real.
46. **El Python del venv de Hermes con un HERMES_HOME nuevo TAMBIÉN prepara un runtime propio** (`hermes: preparing dependencies for this data root`; ~300 MB en `<HERMES_HOME>/cache` + `installs`), no solo el lanzador → el 15 nov el laboratorio J1 lo disparó y mi guardia vigilaba `~/.hermes/installs`, la carpeta equivocada → reutilizar UN solo HERMES_HOME de laboratorio entre corridas (cambiando solo el config) y vigilar el tamaño del propio laboratorio.

47. **Sandbox de systemd de usuario rompe los programas setgid** (16 nov 2026): dentro de `ProtectSystem`/`ReadOnlyPaths` en `systemd --user`, `crontab -l` da «Permiso denegado» (espacio de usuario; quitar `NoNewPrivileges` no lo arregla). Todo lo que lea el crontab desde Hermes encerrado debe distinguir «ilegible» de «cambió».

## Chrome sin sonido (16 nov 2026)
Jarvis (`silenciar_otros_audios` en jarvis_voz.py) silencia los demás flujos mientras escucha y los devuelve por NÚMERO de flujo. Si Chrome
cierra y abre su flujo en ese rato, el número cambia: Jarvis no lo devuelve y WirePlumber guarda «Google Chrome: mute=true»
(`~/.local/state/wireplumber/restore-stream`), así que Chrome nace silenciado para siempre. Arreglo inmediato:
`pactl set-sink-input-mute <flujo de Chrome> 0` (solo Chrome; WirePlumber guarda mute=false). Nada de reiniciar PipeWire.
Prevención (16 nov 12:19): B23 en Jarvis (`propuestas/B23/aplicar_audio.py`) devuelve también por nombre de programa; el chequeo horario
(`fable/salud/audio_navegador.py`) recupera a Chrome si sigue silenciado tras 40 s y avisa. Ni Hermes ni ninguna automatización tocaban el audio.

## Dos copias del validador de config (16 nov 2026)
El validador corre en producción desde `~/.hermes/skills/config-validator/` (hook on_session_start; avisa al buzón de Jarvis) con SU PROPIA
`lista-blanca.json`. Verificar un modelo nuevo solo en `~/fable/propuestas/config-validator/` no basta: hay que sincronizar
(`bash ~/fable/sincronizar-lista-blanca.sh`, lo ejecuta Walter: el clasificador no deja a Claude tocar ese control). Hacerlo ANTES de activar el modelo.

## B20: Hermes sin terminal de inicio de sesión (detectado en la auditoría del 16 nov 2026)
Desde que se puso la caja B20 (15 nov 22:36), el «snapshot bootstrap» de Hermes (`bash -l` que guarda el entorno) termina con
código 1 y Hermes usa `bash -c` sin inicio de sesión (aviso «login bash unusable», ~6 al día). No se reprodujo fuera de Hermes:
con la caja y el encierro, `bash -l` y escribir en /tmp funcionan. Efecto medido: ninguno. La terminal hereda el PATH del
servicio (Node 26 y npm propios de Hermes, ~/.local/bin con uv y hermes, python3, git) y 0 «orden no encontrada» en 48 h.
Lo que se pierde: alias y nvm de ~/.bashrc (Node 24 de Walter), que Hermes no necesita. Vigilancia: `chequear_ordenes` en el
chequeo horario avisa si aparece «command not found». No tocar B20 por esto.

## El encierro E1 NO protege el llavero de GNOME (16 nov 2026)
E1 oculta `~/.local/share/keyrings`, pero Hermes llega al servicio de secretos por D-Bus (el bus de sesión está en `%t`, que
E1 deja abierto, y el llavero ya está desbloqueado). Probado: dentro de E1, `gh auth token` funcionaba. Regla: **ninguna clave
importante en el llavero** mientras Hermes corra así. Las claves que Hermes no debe ver van en `~/.ssh` o en rutas de
InaccessiblePaths. Por eso la copia de GitHub usa una deploy key en `~/.ssh` y no la sesión de `gh`. Si se vuelve a hacer `gh auth
login`, cerrar la sesión al terminar (`gh auth logout`). Cerrar el bus a Hermes rompería audio y pantalla: no se hizo.
