# Evolución de FABLE (capa 7) — una línea por cambio importante, más reciente arriba

## 2026-11-13 — v0.13 B10 y B7 APLICADOS
- B10: validador v2.2 (añade caída a /usr/bin/python3 porque con el Python base de Hermes la v2.1 daba error de entorno; +3 pruebas, 34 OK). Instalado 10:52; `hermes hooks test on_session_start` → exit 0, sin salida al modelo, log escrito, buzón intacto. `hooks doctor`: aviso de mtime (esperado; re-aprobar es de Walter).
- B7: trabajo `salud-fable` (0dd5ea349484). Ejecución real 11:00:06 → ok; aviso a Jarvis entregado; auditor avisó (leve) la tarea nueva sin congelar nada.
- revision-diaria ejecutada a mano 10:53 → ok: B11 confirmado también ahí.
- Corrección: chequeo.py decía "cron limpiar-navegadores hoy pausado" (texto fijo del 12 nov, falso); ahora remite a B5.

## 2026-11-13 — v0.12 B11 APLICADO: auditor de Hermes vuelve a vigilar
- v1 (hermes_yaml) falló en la ejecución real: los cron usan el Python base de Hermes. v2 con `yaml_compat.py` (cae al python3-yaml del sistema) aplicada 07:49; planificador real 07:50:06 → auditor `ok`, en silencio, `congelado` conservado.
- Pendiente de ver: revision-diaria (14 nov 08:00) y autoevaluacion-semanal (15 nov).

## 2026-11-13 — v0.11 Diagnóstico de cron rotos (B11), reloj (B12), B7 y B8 listos
- **Hallazgo grave (y error propio):** `auditor` y `revision-diaria` fallan desde el 12 nov 12:40 por `import yaml`: A6 hizo re-materializar el Python empaquetado de Hermes y se perdieron los paquetes instalados a mano. B11 (`b11.sh`): import compatible con `hermes_yaml` (resultado idéntico a PyYAML), restaura `congelado`; probado con control negativo en el Python real de los cron.
- B12: el RTC guarda UTC pero el sistema lo lee como local → +5 h en cada arranque; los cron quedan desfasados. Lo arregla Walter (`timedatectl set-local-rtc 0`).
- B7: `salud_fable_jarvis.py` + `b7.sh` (sintaxis real de `hermes cron add`), antirrepetición, 10 pruebas; `chequeo.py` expone `chequear()`/`renderizar()`.
- B8 opción b: `b8.sh`; `comun/aceptar_config.py` acepta solo config.yaml en el auditor sin borrar `congelado`.
- B3 aplazado: faster-whisper ya no está instalado (extra `voice` = Nivel 3, valor bajo).

## 2026-11-13 — v0.10 B10 preparado (validador v2.1 listo para instalar)
- `validate.py` v2.1: antirrepetición del buzón (aviso nuevo o cada 24 h; el `{"context"}` sigue en cada sesión). 31 pruebas OK (+5).
- `SKILL.md` v2 (el instalado describe la v1 y dice que avisa por Telegram: falso). `propuestas/B10/b10.sh` analizar/aplicar(FABLE_B10_OK)/verificar/revertir, probado sobre copia: idéntico al revertir.
- Comprobado: la v2 funciona con el Python del sistema (PyYAML) y con el de Hermes (hermes_yaml); 0,13 s. La aprobación del hook es por evento+comando: no se re-aprueba.
- Post-B9: gateway estable; los avisos "Nous" del log ya existían antes (cadena auto de auxiliares), no los causó B9.
- Error propio: 4 entradas en el log real del validador por verificar sin `--sin-log` (trampa #24).

## 2026-11-13 — v0.9 B9 APLICADO en producción (primer cambio Nivel 3)
- Autorización: "Sí, aplica B9". `b9.sh --aplicar` → código 0; gateway reiniciado (PID 1639 → 15742, /health 200); `auditor.py --aceptar`.
- Resultado: sin `provider: gemini`; fallback Groq → OpenRouter; tts edge. Validador v2 sobre la config real: 0 FALLOS, 3 AVISOS (privacidad OpenRouter/Edge). Jarvis sin reinicio. `sesion-reposo` sigue pausado (C3).
- Rollback: `b9.sh --revertir ~/.claude/backups/config.yaml.20261113-062138.pre-B9`. Evidencia: `propuestas/B9/evidencia/aplicado-2026-11-13.txt`.

## 2026-11-13 — v0.8 B9 preparado (Gemini fuera de rutas sensibles)
- `propuestas/B9/b9.sh` (analizar/aplicar con FABLE_B9_OK/verificar/revertir): quita Gemini del fallback (Groq primero, OpenRouter después) y cambia tts.provider gemini→edge; reemplazo por bloques exactos, respaldo doble, valida el YAML y corre el validador v2.
- Probado sobre copia de config.yaml (scratchpad): aplicar → 0 fallos del validador y 0 menciones de gemini; revertir → config idéntica; sin autorización → código 2.
- edge reclasificado: gratis-verificado (sin cuenta ni clave = sin cobro posible), privacidad desconocida → AVISO.
- Groq plan Free confirmado en la cuenta el 13 nov. docs/B9-gemini.md.

## 2026-11-13 — v0.7 Dictamen 2 del config-validator (Groq corregido, bloqueo real, pruebas negativas)
- **Corrección de error propio:** Groq tiene plan Free con `qwen/qwen3.8-27b` y Whisper (pestañas leídas en el DOM); límites Free y Developer registrados con fecha. Groq pasa a gratis-verificado con AVISO hasta que Walter confirme el plan de su cuenta (`cuenta_confirmada`).
- Evidencia oficial: subir a Developer exige método de pago (no automático); Spend Limits solo en pago; Model Permissions "Only Allow" = 403 real.
- Hecho comprobado en código: ningún hook de Hermes bloquea inferencias (`_BLOCKING_EVENTS={"pre_tool_call"}`, `pre_llm_call` solo contexto, `pre_api_request` ignora el resultado); iron-proxy no instalado.
- `guardia.py` + `test_bloqueo.py` (12 negativas): proveedor desconocido/pago/no listado/vencido no recibe petición; costo y sensibles por separado. `test_validate.py` 26/26.
- Hallazgo: `DEEPSEEK_API_KEY` presente en `~/.hermes/.env` (proveedor de pago, sin ruta configurada).
- Config real 13 nov: 2 fallos (Gemini) + 8 avisos. `docs/config-validator-dictamen-2.md`.

## 2026-11-12 — v0.6 config-validator v2 y revisión de B1 (rama `fase-0-cimiento`)
- B1 revisado por FABLE 5.1: APROBADO (reproducción con ruta con espacio, enlace roto y 644; stderr limpio; hook por ruta directa confirmado).
- `propuestas/config-validator/`: `validate.py` v2 (11 rutas, lista blanca con evidencia, costo ≠ privacidad, fallo seguro, sin claves, entrega JSON+buzón+log), `lista-blanca.json` (16 proveedores), `test_validate.py` (24 pruebas OK), `evidencia/` (ejecución contra la config real: 8 fallos, 2 avisos).
- Hallazgos: Groq `qwen/qwen3.8-27b` es preview con precio y sin plan Free público → NO VERIFICADO en 6 rutas; la alerta del validador v1 nunca llegaba (stdout no JSON); PyYAML no existe en el Python de Hermes.
- `docs/config-validator-auditoria.md`; B10 añadido a `docs/propuestas-produccion.md`.

## 2026-11-12 — v0.5 B1 analizado, preparado y probado (rama `fase-0-cimiento`)
- `propuestas/B1/permisos-b1.sh`: `--analizar` / `--aplicar` (exige `FABLE_B1_OK=1`) / `--revertir <snapshot>` / `--verificar` (7 comprobaciones). Snapshot doble antes de tocar nada; conserva bits de ejecución; nunca toca enlaces.
- Probado en árbol de prueba local: negativa sin autorización (código 2), aplicar 7/7, revertir al estado exacto.
- `docs/B1-permisos.md`: medición (770 + 1 elementos o+w), origen (paquete de Hermes), decisión de permisos y riesgos.
- **Corrección de severidad:** S1/P1/R1 pasan de "Alto" a "Bajo (latente)": `/home/walas` 750 y `~/.hermes`/`skills` 700 impiden el acceso de otros usuarios. Orden recomendado: **B9 antes que B1**.
- `chequeo.py`: conteo recursivo, sin enlaces, y evalúa la cadena de padres (CRÍTICO solo si es alcanzable).
- `scripts/preparar-permisos.sh` sustituido (contaba 32 de primer nivel e incluía enlaces); se conserva como registro.

## 2026-11-12 — v0.4 A6 implementado y §3 cerrado (rama `fase-0-cimiento`)
- `fable/pruebas/hermes-sandbox.sh` v2: lista blanca, runtime resuelto desde `facts.json`/`selected.json` (sin `ls | head`), `.leases` por `find` en ambas vistas, `unshare -Urn` + bwrap (uid 1000), red aislada, relay unix a Ollama (`relay-ollama.py`), `--clearenv`, scope systemd 2G/200%/256, guardarraíl.
- `fable/pruebas/test_sandbox.sh`: 78 comprobaciones reales con código de salida; registro en `resultados/`; `--control` (44 fallos fuera del sandbox). Dos ejecuciones completas: 78/78.
- `docs/aislamiento-hermes.md` v2, `docs/plan-validacion-A6.md`, `docs/auditoria-seguridad.md`, `docs/proveedores-modelos.md` (13 proveedores, Free vs Developer, fuentes), `docs/arquitectura-router.md`.
- Router: cascada objetivo (Ollama → Groq condicionado → Gemini no sensible → OpenRouter reservado → Claude C1), flag `--sensible`, 10 pruebas OK.
- `probar.sh` marcado obsoleto (se conserva como evidencia). Respaldos de lo modificado en `respaldos/antes-2026-11-12-noche/`.
- Sin ejecutar `hermes` dentro del sandbox (Nivel 2 pendiente). Producción sin cambios (PROD01/PROD02 en cada ejecución).

## 2026-11-12 — v0.3 Aislamiento de Hermes y cierre de proveedores (rama `fase-0-cimiento`)
- Mandato de Walter: sin Nivel 2/3; investigar aislamiento completo; solo lectura fuera de `~/fable`.
- `fable/salud/mapa_rutas_hermes.py` (solo lectura): variables que honra el código + rutas reales del gateway por `/proc` + herramientas de aislamiento. Informe en `fable/salud/informes/`.
- Causa raíz de A6 documentada: runtime en `HERMES_HOME/installs`, almacén de herramientas anclado al checkout (`~/.hermes/tools/facts.json`), 207 usos de `Path.home()`.
- `fable/pruebas/hermes-sandbox.sh` (bubblewrap): producción invisible, runtime solo lectura, leases en tmpfs, sin DISPLAY, guardarraíl `FABLE_SANDBOX_OK`. Verificado en `--demo` y `--demo-offline`; Ollama alcanzable. **No se ejecutó `hermes` dentro** (Nivel 2).
- `docs/aislamiento-hermes.md`: 7 alternativas comparadas, diseño, 6 hipótesis y plan de prueba.
- Proveedores: Groq Services Agreement §4.2 (prohíbe entrenar), OpenRouter `:free` = proveedor Nvidia sin política declarada, Claude Pro entrena salvo opt-out. Tres ajustes de cuenta pendientes de Walter.

## 2026-11-12 — v0.2 Fase 1: desarrollo aislado (rama `fase-0-cimiento`)
- A4 `fable/salud/chequeo.py` (solo informa): hardware, discos, servicios, procesos, puertos, exposición, permisos, cron, buzón, modelos. Probado.
- A5 `fable/router/`: router de motores (stdlib), `modelos.json` sin claves, 8 pruebas con motores simulados OK. Sin llamadas reales.
- A6 `fable/pruebas/hermes-home/`: creado; **en pausa** (Hermes instala runtime por data root y tocó `~/.hermes/tools/facts.json`). Reanudar = Nivel 2.
- A7 `respaldos/a-disco-d.sh`: primer respaldo `2026-11-12_1225` en disco D, verificado.
- A9 `scripts/preparar-permisos.sh`: muestra respaldo/chmod/rollback de B1 (32 elementos).
- A10 `agentes/proveedores.md` verificado con páginas oficiales (OpenRouter 20 RPM/50 RPD; Groq 30 RPM/1K RPD, sin retención, ZDR; Gemini gratis entrena y revisa humanos).
- Informe v1.1: sección 8 cerrada con fuentes; nuevas filas P8b, B9; C3 reescrita.
- `docs/propuestas-produccion.md` + `propuestas/B2`, `B4` (diff, compila), `B5` (v2, ensayo OK). Nada instalado.
- **Corrección de error propio:** la v1.0 decía "6/7 cron pausados"; `jobs.json` usa `enabled` y son 6 activos + `sesion-reposo` pausado por el auditor. Registrado en `semantica/trampas-conocidas.md` (#17).
- Hallazgos nuevos: `ia-embed.service` (deshabilitada), daemons del harness son de 9 MB (no es un problema de RAM), puertos 0.0.0.0:7070/7071 históricos sin origen identificado (hoy cerrados).

## 2026-11-12 — v0.1 Cimiento (rama `fase-0-cimiento`)
- Creado el repositorio `/home/walas/fable/` como entorno autorizado.
- `CONSTITUCION.md` guardada íntegra (dos partes unidas sin cambios; hueco de §2 marcado como propuesta en comentario).
- `ANEXO-aclaraciones.md`: 10 aclaraciones propuestas, pendientes de revisión.
- `docs/MANDATO.md`: brief del propietario + autorización literal del 12 nov.
- Copias fieles (verificadas con `diff`) del código propio de Jarvis, scripts de Hermes, unidades systemd, autostart y crontab.
- Memoria por capas creada: identidad, core, proyectos, episódica, semántica, agentes (jarvis, hermes, proveedores), evolución.
- Pendiente en esta versión: informe de 15 secciones, commit inicial.

## Experimentos
(ninguno todavía)
- v0.14 (13 nov 2026): C3, B8, B1 y B5 aplicados; B4 y B6 preparados; chequeo con vigilancia de dependencias; árbitro de permisos (Fase 3, prototipo).
- v0.15 (13 nov 2026): Fase 4 (diagnóstico del motor de IA) y B13 (propuesta de configuración, sin aplicar); validador v2.3 preparado; trampas 33-36.
- v0.16 (13 nov 2026): auditoría de seguridad de B13 y parche v2 (abort_on_summary_failure, timeout 600 s, etapas, 11 tareas en el validador); trampas 37-38. Nada aplicado.
- v0.17 (13 nov 2026): auditoría estratégica de proveedores y arquitectura (informe, sin aplicar); trampas 39-41.
- v0.18 (14 nov 2026): B14 (Jarvis: plazo de silencio + árbitro), B2 v2, B13 mínimo, instalador único con deshacer; estado y ruta. Nada aplicado.
- v0.19 (14 nov 2026): INSTALADO en producción por Walter: validador v2.3, B13 mínimo, B2 (criterio FABLE en SOUL), B14 (Jarvis). Verificado en real.
- v0.20 (14 nov 2026): B15 (banco con tope, ejecutado), B16 (motor de Jarvis conmutable a DeepSeek, validador v2.4, vigilancia de saldo real). B16 sin instalar.
- v0.21 (14 nov 2026): motor de Jarvis = DeepSeek V4.1 Flash (instalado por Walter, ruta verificada); validador v2.4 en producción; B14 verificado en uso real.
- v1.0 (15 nov 2026): cierre. Banco de agente ejecutado (DeepSeek 8/8, Nemotron 8/8); motor de Jarvis confirmado en DeepSeek por velocidad; informe de cierre.
