# Auditoría de seguridad — ecosistema Jarvis + Hermes + FABLE

Fecha: 12 nov 2026 · Auditor: Claude Code · Alcance: solo lectura sobre producción; cambios únicamente en `/home/walas/fable/`.
Clasificación por hallazgo: **APROBADO** (cerrado o sin riesgo) · **CORREGIDO, PENDIENTE DE PRUEBA** · **BLOQUEADO** · **PENDIENTE DE AUTORIZACIÓN** (Nivel 3, decide Walter).

## 1. Hallazgos

| # | Hallazgo | Evidencia | Riesgo | Estado | Acción |
|---|---|---|---|---|---|
| S1 | **770 elementos** de `~/.hermes/skills/` (284 dirs + 486 archivos) y `~/.hermes/memories/USER.md` con permisos **777**, heredados del paquete de Hermes. **Corrección del 12 nov (noche):** la cadena de padres (`/home/walas` 750, `~/.hermes` 700, `skills` 700) impide que otro usuario los alcance, y para los procesos que ya corren como `walas` el bit `o+w` no añade nada → **no explotable hoy**. Queda como riesgo latente: restaurar `skills-bak-*.tar.gz` o aflojar un padre abre 770 elementos de golpe; el propio Hermes marca `chmod 777` como `insecure_perms` | `find -perm -o+w` recursivo ✅; cadena de padres con `stat` ✅; `propuestas/B1/permisos-b1.sh --analizar` | **Bajo (latente)** — antes lo clasifiqué Alto por error (conté solo el primer nivel y no revisé los padres) | CORREGIDO, PENDIENTE DE REVISIÓN Y AUTORIZACIÓN | B1: script con análisis, aplicación con autorización, snapshot, rollback y 7 verificaciones; probado en copia local (`docs/B1-permisos.md`) |
| S2 | **Gemini gratis** es el primer fallback de Hermes y, por términos oficiales, Google entrena con prompts/respuestas y pueden revisarlos humanos; Hermes maneja datos de negocio y una bóveda | `aistudio.google.com/docs/terms` ✅ | **Alto** (privacidad) | PENDIENTE DE AUTORIZACIÓN | B9: Groq primero (con ZDR), Gemini último o fuera |
| S3 | Opt-out de entrenamiento en OpenRouter, ZDR en Groq y ajuste de entrenamiento en Claude: **estado desconocido** (solo Walter puede verlos) | políticas oficiales ✅ | Medio | PENDIENTE DE AUTORIZACIÓN (🔒 cuentas) | Walter revisa 3 ajustes; FABLE anota fecha en `proveedores-modelos.md` |
| S4 | Clave del api_server duplicada en `~/.openjarvis/hermes.env` y `~/.hermes/.env` | `hermes.env` ✅ | Bajo (desincronización) | CORREGIDO, PENDIENTE DE PRUEBA | B4: `propuestas/B4/hermes_cliente.py` (compila), diff y rollback |
| S5 | Probar Hermes con solo `HERMES_HOME` alterno escribía en producción (`~/.hermes/tools/facts.json`) e instalaba runtimes | A6 primera versión ✅ | Medio | **APROBADO** (resuelto) | Sandbox bwrap v2: 78/78 pruebas; producción invisible e inmutable |
| S6 | Puertos `0.0.0.0:7070/7071` y efímeros abiertos a la red, detectados por el auditor de Hermes en octubre; origen no identificado (no es Hermes ni cua-driver según `grep`) | `auditor_state.json` ✅; hoy nada escucha fuera de localhost ✅ | Medio (histórico) | BLOQUEADO (no reproducible ahora) | `chequeo.py` alerta si vuelve a ocurrir (CRÍTICO "expuestos a la red") |
| S7 | Canva MCP falla OAuth no interactivo en cada arranque del gateway | journal ✅ | Bajo (ruido) | PENDIENTE DE AUTORIZACIÓN | B8 |
| S8 | `browser_harness.daemon` reparentados a systemd (2 × 9 MB) fuera del alcance del limpiador | `/proc`, `ps` ✅ | Bajo | CORREGIDO, PENDIENTE DE PRUEBA | B5 v2 probada en ensayo |
| S9 | Edge TTS: servicio no oficial de Microsoft, sin contrato; Jarvis le envía todo el texto que habla | README oficial ✅ | Medio (privacidad) | APROBADO con condición | Kokoro local como principal para texto sensible (`modelos.json` voz) |
| S10 | Telegram: el bot recibe todo el chat privado; no es E2E | Bot FAQ ✅ | Bajo | APROBADO con condición | No enviar secretos por el bot (regla en `core.md`) |
| S11 | RAM al límite (1,8 GB libres, carga > hilos) por Chrome + claude-desktop; un pico puede degradar a los agentes | `free`, `uptime` ✅ | Medio (disponibilidad) | PENDIENTE DE AUTORIZACIÓN | C2 (RAM 16 GB) o cerrar Chrome al operar; límites del sandbox evitan que las pruebas empeoren esto |
| S12 | Código propio sin control de versiones, mezclado con código de terceros autoactualizable | fase 0 ✅ | Medio (pérdida) | **APROBADO** (resuelto) | Copias en git (`jarvis/`, `hermes/`, `sistema/`), respaldo en disco D |

Lo que está bien ✅: `.env`, `auth.json`, `config.yaml` 600; `vault/` 700; api_server y Ollama solo en localhost; `approvals.mode: smart`; `hooks_auto_accept: false`; `allow_all_users: false`; sin claves en informes, scripts propios, skills ni en el repo de FABLE (escaneo en cada commit y respaldo).

## 2. Controles implementados en FABLE (esta sesión)
- Sandbox con lista blanca de archivos, red aislada, sin escritorio, límites de recursos y banco de 78 pruebas con control negativo.
- Router que **no puede** llamar a un proveedor no verificado ni enviar consultas sensibles a motores que entrenan (pruebas unitarias).
- Chequeo de salud que alerta por permisos abiertos, exposición a red, RAM y huérfanos.
- Escaneo de patrones de claves en cada commit y en cada respaldo a disco D (aborta si detecta uno).

## 3. Orden recomendado de cierre
S2 (B9, privacidad: Gemini entrena con los datos y es el primer fallback) → S3 (3 ajustes de cuenta) → S1 (B1, higiene; ya no urge: no es explotable con los padres en 700) → prueba Nivel 2 del sandbox → B4/B5/B8.
