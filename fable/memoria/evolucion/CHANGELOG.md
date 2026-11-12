# Evolución de FABLE (capa 7) — una línea por cambio importante, más reciente arriba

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
