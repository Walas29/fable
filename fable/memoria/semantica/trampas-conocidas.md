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
22. **`import yaml` en scripts de Hermes** → el venv y el Python empaquetado NO tienen PyYAML (sí `ruamel` vía `hermes_yaml`); funciona solo si el intérprete es el del sistema.
