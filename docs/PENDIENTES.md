# Pendientes — para retomar al abrir sesión (actualizado 16 nov 2026)

Al empezar una sesión en `~/fable`: leer este archivo, ejecutar el bloque A sin preguntar (solo lectura o dentro de ~/fable) y presentar a Walter el bloque B.
Versión anterior (14 nov): `~/.claude/backups/PENDIENTES.md.20261116`.

## A. Lo ejecuta FABLE al cargar (sin tocar producción)
1. Estado: `bash ~/fable/motor.sh` (motor y saldo de DeepSeek), cron en ok, `congelado` del auditor, gateway/presencia/Jarvis activos.
2. Drop-ins del gateway: `ls ~/.config/systemd/user/hermes-gateway.service.d/` (esperado: pantalla.conf, b20-caja.conf y, si Walter lo instaló, b21-encierro.conf).
3. Correr `python3 ~/fable/fable/salud/auditor_posteriori.py` y presentar solo los ALTO.
4. Si el encierro está puesto: buscar en el registro del gateway «Read-only file system» / «solo lectura» y proponer qué carpeta abrir.

## B. Pasos de Walter (orden recomendado)
0. **B22 — Modo sin internet (indispensable)**: `bash ~/fable/modo-sin-red.sh` y reabrir Jarvis. Causa del fallo del 16 nov: sin red Jarvis seguía enviando a Hermes (solo tiene modelos en la nube) y B14 no deja pasar al modelo local. Probado: 7/7, compila con el Python de Jarvis, ida y vuelta idéntica en copia. Pospuestos por Walter (16 nov): E1, E2, E0 y claves.
1. **E1 — Encierro del gateway: INSTALADO 16 nov 10:42** (lo autorizó Walter; lo ejecutó FABLE). Verificado: no_new_privs, casa ro, .claude invisible, /health 200, sesion-reposo y vigilante corrieron encerrados sin congelar. Cerrado: chequeo 11:00 OK encerrado, navegador real OK. Vuelta atrás: `bash ~/fable/encierro.sh quitar`.
2. **E2 — Pantalla propia: INSTALADO 16 nov 11:03** (autorizado por Walter). Verificado: DISPLAY=:5, encierro intacto, vigilante 11:11 sin alarma. Cerrado: navegador real abrió Wikipedia dentro de :5 (0 ventanas en :0). Vuelta atrás: `bash ~/fable/pantalla.sh escritorio`.
3. **E5 — Subagentes económicos: INSTALADO 16 nov 09:29 y probado en vivo** (hijo en Lightning gratis, ~20 s, resultado correcto). El director de Jarvis sigue en DeepSeek; los hijos van a Lightning gratis → Ultra gratis → DeepSeek de respaldo. Probado en copia (ida y vuelta idéntica, Hermes la carga), 5/5 pruebas. Vuelta atrás: `bash ~/fable/subagentes.sh deepseek`.
4. **E0** — borrar `~/.hermes/.env.bak-*` y rotar esas claves si siguen activas (irreversible: decide Walter).
5. DeepSeek: identificar qué clave gastó 13,21 USD en 30 días (panel Usage).
5b. **Copia remota privada: HECHA 16 nov 18:40** (`github.com/Walas29/fable`, llave solo para ese repo; sube cada día con el respaldo). Opcional: revocar en GitHub la autorización vieja de «GitHub CLI» (Settings → Applications → Authorized OAuth Apps → GitHub CLI → Revoke); ya no se usa y se borró del equipo.
6. OpenRouter: saldo −0,18 USD. ¿Recargar? (afecta a los modelos gratis del respaldo).
7. B12 reloj: `timedatectl set-local-rtc 0` (si el equipo no arranca también Windows).
7b. **E6 — Visión de Hermes: INSTALADO 16 nov 12:33** (autorizado por Walter; probado en real). Lista blanca de producción sincronizada por Walter 12:37 (validador rc=0). Antes: Hoy Hermes no puede mirar imágenes ni capturas (vision_analyze/browser_vision desactivadas desde el 4 nov: no hay modelo de visión configurado). Modelo gratis verificado. Privacidad: las imágenes que mire van a Nvidia vía OpenRouter (con E2 su pantalla es la :5, no la de usted). Vuelta atrás: `bash ~/fable/vision.sh quitar`.
7c. **B24 — Voz propia de Hermes: INSTALADO 16 nov 12:42** (autorizado; text_to_speech probado en real, respaldo `~/.claude/backups/hermes-edge-tts-7.2.7.20261116-124235.tar.gz`). Era: `bash ~/fable/voz-hermes.sh actualizar`. Hoy `text_to_speech` de Hermes falla con 403 (afecta a tareas como facebook-plan que generan audio; la voz de Jarvis NO se ve afectada). `hermes update` puede volver a la 7.2.7: repetir el script.
8. cua-driver (computer_use) envía telemetría «sin contenido» por defecto. Para apagarla: `~/.hermes/tools/cua-driver-0.21.0-linux-x64/cua-driver telemetry disable`.

## C. Construcción pendiente (FABLE)
- **E3 — Auditor a posteriori HECHO** (`fable/salud/auditor_posteriori.py`, solo lectura, 5/5 pruebas). Uso: `python3 ~/fable/fable/salud/auditor_posteriori.py`. CERRADO 16 nov 13:05: no hace falta tarea nueva; el chequeo horario `salud-fable` ya lo usa (chequear_seguridad, última hora) y avisa si hay riesgo ALTO. Corrida 13:00: OK, 0 hallazgos.
- **E4 — Siete días de uso real** con el registro de bloqueos (empieza al instalar E1).
- **E5 / J1 — Laboratorio con tareas DIFÍCILES** (varios archivos, investigación web), para ver si la calidad de DeepSeek y los gratis se separa. Pospuesto por Walter el 16 nov. Entorno ya preparado en `~/hermes-trabajo/.lab-j1-20261115-2313/A` (418 MB, sin claves).
- **Revisadas y CERRADAS 16 nov 13:05:**
  - H3 (compresión de contexto): NO se aplica. 0 desbordes de contexto en 48 h (Jarvis ~66–93 mil tokens, DeepSeek con ~99 % de caché). Reabrir solo si aparece un desborde.
  - `HERMES_STREAM_RETRIES`: NO se aplica. Sin esperas largas en 48 h (DeepSeek máx. 11 s; corte B14 nunca disparado). Reabrir si Jarvis se queda esperando.
  - B4 (clave del api_server duplicada en hermes.env y .env): NO se aplica (tocaría Jarvis, que funciona). Regla: si se rota API_SERVER_KEY (E0), cambiarla en LOS DOS archivos.
  - B6 (mover el Jarvis viejo `~/jarvis_voz.py` del 1 nov a respaldos): opcional, lo ejecuta Walter (el clasificador no deja a Claude moverlo): `FABLE_B6_OK=1 bash ~/fable/propuestas/B6/b6.sh --aplicar`. Nada lo usa.
- **Respaldo DeepSeek de los subagentes: VERIFICADO 16 nov 13:00** con el código real de Hermes: Lightning gratis → Ultra gratis → DeepSeek. El mecanismo de cambio es el mismo que funcionó en real en cron (07:53).

## D. Terminar Jarvis — estado por fase (16 nov 11:34; evidencia de registros y pruebas sin micrófono)
1. **DeepSeek con internet — FUNCIONA.** 71 llamadas de Telegram en 24 h, mediana 3 s, máx. 11 s, caché ~99 %. Cadena de respaldo activada bien en cron (07:53).
2. **Voz — FUNCIONA sin red (probado en copia, sin micrófono).** Edge falla → Kokoro habla (11,5 s la 1.ª vez) → Whisper small lo entiende casi literal (6,6 s), todo sin internet. Edge en línea OK (1,3 s). Falta: prueba con el micrófono real (Walter).
3. **Subagentes — FUNCIONA** con Lightning gratis (5 llamadas, mediana 2,5 s). DeepSeek como respaldo de los hijos: configurado, nunca se activó (Lightning y Ultra no fallaron).
4. **Integración — FUNCIONA.** Cron → buzón `~/.openjarvis/avisos` → Jarvis lo entrega (último 11:00). Jarvis → Hermes por /v1/runs; Hermes encerrado (E1) en su pantalla :5 (E2).
5. **Automatización — FUNCIONA.** 8 tareas en `ok`. Las 6 muertes con señal 15 de `sesion-reposo` (13–16 nov) NO son falla: `hermes-presencia` congela la sesión cuando Walter usa el equipo y la detiene tras 5 min para liberar RAM (`~/.hermes/logs/presencia.log`). Diseñado así; la siguiente pasada vuelve a `ok`.
6. **Errores y recuperación — FUNCIONA en pruebas.** Modelo local por la misma vía de Jarvis: responde bien (36 s en CPU). Corte B14 a los 5 min y B22: pruebas 8/8; nunca se dispararon en real.
7. **Jarvis completo — FUNCIONA**: prueba por micrófono hecha por Walter el 16 nov, con resultado correcto.
   - **HECHA por Walter 16 nov (bien): micrófono + recuperación del audio con B23.** Era: Con Chrome reproduciendo algo, hablarle a Jarvis por micrófono; al terminar, Chrome debe volver a sonar solo. Sirve también como prueba de micrófono.
Mejoras menores del 16 nov: voz de Hermes (B24) y visión de Hermes (E6) RESUELTAS e instaladas.
- **16 nov 12:15 — Chrome sin sonido: RESUELTO.** Causa: el silenciado temporal de Jarvis mientras escucha quedó pegado en Chrome (ver trampas-conocidas). Corrección: quitar el silencio solo al flujo de Chrome. Respaldo: `~/.claude/backups/wireplumber-restore-stream.20261116-121330.pre-chrome`. Prevención INSTALADA 12:19 (autorizada por Walter): B23 en Jarvis (devuelve el sonido por nombre de programa) + `chequear_audio` en el chequeo horario (si Chrome sigue silenciado 40 s, le devuelve el sonido solo a él y avisa).
