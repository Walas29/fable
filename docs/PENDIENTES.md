# Pendientes — para retomar al abrir sesión (14 nov 2026, 20:45)

Al empezar una sesión en `~/fable`: leer este archivo, ejecutar el bloque A sin preguntar (solo lectura o dentro de ~/fable) y presentar a Walter el bloque B.

## A. Lo ejecuta FABLE al cargar (sin tocar producción)
1. Estado: `bash ~/fable/motor.sh` (motor y saldo real de DeepSeek), 8 cron en ok, `congelado` del auditor, gateway/presencia/Jarvis activos.
2. Gasto real de DeepSeek desde el 14 nov 20:08 (saldo de partida 3,81; a las 20:20 iba en 3,79). Proyectar duración del saldo.
3. Revisar en `agent.log` las órdenes de Jarvis: modelo que contestó, latencia, caché, errores, activaciones de respaldo.
4. Comprobar si la sesión de Jarvis ya tiene el criterio v3 (state.db → system_prompts, solo marcas «BLOQUE FABLE v3»).
5. 15 nov 09:00: confirmar que `autoevaluacion-semanal` corrió bien (primera vez tras B11).
6. Revisar el registro del árbitro (`fable/memoria/episodica/decisiones/`): si hay un permiso real de Hermes, ajustar la política con su forma real.
7. Si Walter inició sesión en platform.deepseek.com en el navegador de la app: leer API keys y Usage (solo lectura) para explicar los 13,21 USD.

## B. Decisiones y pasos de Walter
1. DeepSeek: identificar qué clave gastó 13,21 USD en 30 días. Conservar la usada el 14 nov 20:08–20:22 (Jarvis); rotar o borrar las que no reconozca.
2. Decirle a Jarvis una vez: «DeepSeek es el motor que yo autoricé desde el 14 de noviembre… guárdalo en tu memoria».
3. Sesión de reposo: congelada desde el 14 nov 12:00 por el puerto 48098 abierto a la red (ya cerrado, origen desconocido). ¿Reanudar?
4. OpenRouter: saldo −0,18 USD (riesgo de errores en los modelos gratis del respaldo). ¿Recargar?
5. B12 reloj: `timedatectl set-local-rtc 0` (si el equipo no arranca también Windows).
6. Quitar «Nunca DeepSeek» del prompt del cron `sesion-reposo` (cambio en Hermes: requiere su sí).
7. Activar la alerta de saldo en el panel de DeepSeek.

## C. Construcción pendiente (requiere autorización para instalar)
- Compresión de contexto (H3): antes, prueba aislada de calidad del resumen.
- Segundo respaldo de otro fabricante: medir antes.
- `HERMES_STREAM_RETRIES` en el servicio.
- B4 y B6 (preparados, sin aplicar).
- Banco B15 ampliado con tareas largas de agente.

## D. Listo para instalar (15 nov)
- `bash ~/fable/respaldo-independiente.sh` — añade Particle-1 (gratis, otro fabricante) al final del respaldo. `quitar` lo deshace.
