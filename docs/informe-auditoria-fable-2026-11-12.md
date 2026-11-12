# Informe de auditoría técnica — Proyecto FABLE 5.1

**Fecha:** 12 de noviembre de 2026 · **Arquitecto responsable:** Claude Code · **Versión:** 1.0 (fase 0)
**Método:** solo lectura sobre el equipo de Walter (`ps`, `ss`, `systemctl`, `git`, lectura de configuración y código). Ningún archivo de producción fue modificado. Sin credenciales en este documento.

**Leyenda de confiabilidad:** ✅ hecho comprobado en el equipo · 📄 tomado de documentación o memoria previa · 💭 hipótesis / inferencia · ⏳ pendiente de verificar

---

## 1. Estado real de la infraestructura

| Componente | Estado | Evidencia |
|---|---|---|
| Jarvis (`~/.openjarvis/jarvis_voz.py`) | ✅ corriendo, PID 3347, ~4 h, lanzado por autostart | `ps`, `~/.config/autostart/jarvis.desktop` |
| Hermes gateway (`hermes-gateway.service`) | ✅ active (running), PID 1655, api_server `connected` en `127.0.0.1:8642` | `systemctl --user`, `ss -ltnp`, `gateway_state.json` |
| Hermes presencia (`hermes-presencia.service`) | ✅ active, PID 1660 | `systemctl --user` |
| Ollama | ✅ `ollama serve` PID 1921, `127.0.0.1:11434`, modelos `qwen3.5:4b` y `qwen3.5:2b` | `ps`, `ollama list` |
| Telegram | ✅ solo Jarvis (`telegram.env`); gateway de Hermes `disconnected` y `enabled: false` | `gateway_state.json`, `config.yaml` |
| Cron interno de Hermes | ✅ 7 trabajos, **6 activos** (`revision-diaria`, `autoevaluacion-semanal`, `auditor`, `limpiar-navegadores`, `facebook-plan-lunes/jueves`, todos `last_status: ok`), solo `sesion-reposo` pausado desde el 31 oct | `jobs.json` (campo `enabled`), `hermes status` ("6 active, 7 total") |
| Embeddings locales (`ia-embed.service`) | ✅ unidad existe (llama.cpp + `Qwen3-Embedding-0.6B` en `127.0.0.1:8084`) pero está `disabled` e inactiva; nada la consume hoy ⏳ | `systemctl --user`, `~/.config/systemd/user/ia-embed.service` |
| Crontab de usuario | ✅ `*/5 * * * * python3 ~/.openjarvis/puente_cron.py` | `crontab -l` |
| MCP Canva | ✅ habilitado pero falla OAuth no interactivo en cada arranque; se aparca y reintenta | `journalctl --user -u hermes-gateway` |
| Navegador de Hermes | ✅ 2 `browser_harness.daemon` vivos (1 h 26 min y 14 min) | `ps` |
| SuperHermes (memoria larga) | ✅ `/mnt/Datos/SuperHermes/` montado, NTFS, 814 GB libres | `df`, `ls` |
| Hardware | ✅ i5-1035G4 (4C/8T), 11 GB RAM, **1,8 GB disponibles**, load 8,8/8, zram 3,5 GB usados, sin GPU dedicada | `free`, `uptime`, `lspci`, `swapon` |

Versiones ✅: OpenJarvis `1.0.5.dev163+g45504ac` (1 nov 2026, repo limpio) · Hermes `v0.21.7+241.g3b63f7b` (12 oct 2026, repo limpio) · Python sistema 3.12.3, Jarvis 3.13.18, Hermes 3.14.7 · Node sistema 24.22.1, Hermes 26.7.0 · Ollama 0.40.13 · git 2.43.

## 2. Arquitectura actual y sus relaciones

```
 Walter ── voz (mic interno) / Telegram ──► JARVIS  ~/.openjarvis/jarvis_voz.py
                                               │  Whisper small (local) → texto
                                               │
                 ┌─────────────────────────────┼─────────────────────────────────┐
                 │ POST /v1/runs (SSE)         │ escribe skills                  │ lee buzón
                 ▼                             ▼                                 ▼
   HERMES api_server 127.0.0.1:8642   ~/.hermes/skills/<slug>/SKILL.md   ~/.openjarvis/avisos/*.txt
   (hermes_runs.py; respaldo                                                     ▲
    /v1/chat/completions hermes_cliente.py)                                      │
                 │                                       ~/.hermes/scripts/*_jarvis.py (buzon_jarvis.py)
                 ▼                                       ~/.openjarvis/puente_cron.py (*/5 min)
   HERMES gateway (systemd, DISPLAY=:0) ── modelo nemotron :free (OpenRouter) + fallbacks
     ├─ Chromium headed · computer_use (cua-driver) · browser_vault (Fernet)
     ├─ cron interno (6/7 activos) · skills (32) · MCP canva (fallando)
     ├─ memoria corta ~/.hermes/memories/ · estado state.db
     └─ memoria larga /mnt/Datos/SuperHermes/ (skill superhermes)
   hermes-presencia.service: pausa a Hermes cuando Walter usa el PC
   Ollama 11434 (qwen3.5:4b) ◄── Jarvis solo si Hermes no responde
```

Relación de autoridad real ✅: Jarvis → Hermes directo. No existe hoy ninguna capa "FABLE". Hermes decide cada paso con su propio modelo; Jarvis solo narra `tool.started` y reenvía `approval.request` a Walter.

## 3. Problemas y errores encontrados

| # | Problema | Gravedad | Evidencia |
|---|---|---|---|
| P1 | **770 elementos** de `~/.hermes/skills/` y `~/.hermes/memories/USER.md` con permisos **777** (del paquete de Hermes). *Corregido el 12 nov (noche): la v1 decía "29 de 32 carpetas" porque conté solo el primer nivel, y la severidad "Alta" era errónea: `~/.hermes` y `skills` están en 700, así que ningún otro usuario los alcanza* | **Baja (latente)**: regresión fácil al restaurar el tar de respaldo | `find` recursivo + cadena de padres con `stat` ✅ |
| P2 | Código propio (jarvis_voz.py, hermes_runs.py, presencia.py, *_jarvis.py, unidades systemd) sin control de versiones y mezclado con código de terceros que se actualiza solo | Alta (pérdida) | `git status` solo cubre upstream ✅ |
| P3 | Clave del api_server duplicada en `~/.openjarvis/hermes.env` y `~/.hermes/.env`; deben coincidir a mano | Media | comentario en `hermes.env` ✅ |
| P4 | `~/jarvis_voz.py` obsoleto (92 líneas, sin Hermes) junto al activo (839) | Media (confusión) | `wc -l`, `grep -c hermes` ✅ |
| P5 | Dos venvs de Jarvis (`~/.openjarvis/.venv` y `~/.openjarvis/src/.venv`) | Baja (≈1 GB) | `ls` ✅ |
| P6 | MCP `canva` lanza traza de error OAuth en cada arranque del gateway | Baja (ruido) | journal ✅ |
| P7 | 2 `browser_harness.daemon` vivos sin tarea activa (`active_agents: 0`) | Media (RAM) | `ps`, `gateway_state.json` ✅ |
| P8 | `limpiar-navegadores` corre cada 10 min (ok) pero solo mata Chromium cuyo `--user-data-dir` ya no existe: los 2 `browser_harness.daemon` (procesos Python, 2 h 52 min y 1 h 40 min con 0 agentes activos) quedan fuera de su alcance. **Medido ✅: 9 MB cada uno**; no son un problema de RAM, solo zombis | Baja | `jobs.json`, `limpiar_navegadores.py`, `ps` ✅ |
| P8b | **Error de esta auditoría, corregido el 12 nov 12:25:** la v1.0 decía "6 de 7 cron pausados". Causa: leí el valor de `enabled` bajo una etiqueta `paused` que no existe en `jobs.json`. Impacto: B5 y C3 estaban mal planteadas. Corrección: campo `enabled` + `state`, confirmado con `hermes status` | — | `jobs.json` ✅ |
| P9 | Hermes manda audio a Groq para STT teniendo `faster-whisper` instalado localmente | Baja (privacidad/dependencia) | `pip list` del Python de Hermes ✅ |
| P10 | `~/models/Qwen3-Embedding-0.6B-Q8_0.gguf` y `~/llama.cpp/` pertenecen a `ia-embed.service` (embeddings locales, puerto 8084), que está deshabilitado; ningún componente lo usa hoy | Baja (disco; ~640 MB + build) | `ia-embed.service` ✅ |
| P11 | Memoria de Hermes (`memories/`) y de Jarvis (`MEMORY.md` vacío) sin versionado ni rollback | Media | `ls`, sin git ✅ |

## 4. Riesgos técnicos y de seguridad

- **R1 Inyección local de instrucciones (P1) — reevaluado el 12 nov (noche):** las skills y `USER.md` entran al prompt de un agente con `computer_use` y bóveda, pero **no son alcanzables por otro usuario**: `/home/walas` 750, `~/.hermes` 700, `skills` 700 ✅. Un proceso que ya corre como `walas` puede escribirlos con o sin el bit `o+w`. Riesgo **latente**, no actual: lo reabre restaurar `skills-bak-*.tar.gz` (conserva 777) o aflojar un directorio padre. Detalle y corrección en `docs/B1-permisos.md`.
- **R2 Agotamiento de RAM:** 1,8 GB disponibles con Jarvis (Whisper + torch), Ollama, Hermes, 2 harness, Chrome (7 procesos de 0,5–0,7 GB) y claude-desktop. Un Chromium huérfano más puede llevar el equipo a swap total (ya hay 3,5 GB en zram). ✅
- **R3 Pérdida silenciosa de código propio (P2):** un `jarvis update` o actualización de Hermes puede sobrescribir `~/.openjarvis/` o `~/.hermes/scripts/`. Sin git no hay recuperación. ✅ estado; 💭 escenario.
- **R4 Dependencia total de la nube para razonar:** si OpenRouter, Gemini y Groq fallan o cambian condiciones, Hermes no razona; Jarvis cae a `qwen3.5:4b` que no planifica. ✅
- **R5 Datos a terceros (verificado con fuentes oficiales el 12 nov):** Gemini gratis **entrena y revisa humanos** (términos) y es hoy el primer fallback de Hermes; OpenRouter `:free` (proveedor Nvidia) no declara política y depende del opt-out de la cuenta; Groq prohíbe entrenar por contrato (§4.2) y ofrece ZDR; Claude Pro entrena **salvo opt-out en la cuenta**; Edge TTS envía texto a Microsoft sin contrato. Tabla completa: `fable/memoria/agentes/proveedores.md`. ✅ rutas y políticas; ⏳ ajustes de cuenta de Walter.
- **R6 Cuenta de dinero real:** la bóveda de Hermes tiene acceso a `broker.worbit.io`. Regla vigente: entrar y navegar, nunca operar. Un modelo gratuito que confabula es el riesgo. 📄
- **R7 Desincronización de la clave del api_server (P3):** Jarvis deja de hablar con Hermes sin aviso claro. ✅
- **R8 Huérfanos del navegador (P7, P8):** los Chromium huérfanos ya tumbaron el equipo antes (📄 memoria). El limpiador corre cada 10 min y los cubre. Los 2 `browser_harness.daemon` (Python) que quedan fuera ocupan 9 MB cada uno: zombis, no riesgo de RAM. ✅

Lo que está bien ✅: `.env`, `auth.json`, `config.yaml` en 600; `vault/` en 700; api_server solo localhost; `approvals.mode: smart`; `hooks_auto_accept: false`; `allow_all_users: false`; sin claves en informes, scripts propios ni skills (escaneo de patrones).

## 5. Dependencias y puntos únicos de fallo

| Punto único | Qué cae si falla | Mitigación hoy | Mitigación propuesta |
|---|---|---|---|
| `hermes-gateway.service` (PID 1655) | Todo el razonamiento y ejecución | `Restart=always` | Chequeo de salud (A4) + reinicio documentado |
| OpenRouter `:free` | Razonamiento principal | 3 fallbacks (Gemini, OpenRouter, Groq) | Registro de proveedores verificado + router propio con Ollama al final de la cascada |
| Internet | Hermes completo, Edge TTS, Telegram | Kokoro (TTS), Ollama (LLM mínimo) | Declarar modo degradado y probarlo (fase 1) |
| `~/.openjarvis/hermes.env` = `~/.hermes/.env` | Puente Jarvis↔Hermes | Ninguna | Una sola fuente (B4) |
| Micrófono interno + Whisper small | Entrada de voz | Telegram | — |
| Un solo portátil, 11 GB | Todo | swap 24 GB + zram | RAM 16 GB (C2); limpiar huérfanos (B5) |
| `/mnt/Datos` montado | Memoria larga de Hermes | La skill avisa si no está | Espejo en ext4 (`fable/memoria/`) |
| Claude Pro (sesiones con Walter) | Arquitectura/diseño | Hermes + modelos gratis | FABLE en archivos: cualquier motor la carga |

## 6. Oportunidades de optimización

1. **STT local en Hermes** (P9): `faster-whisper` ya está instalado; un cambio de una línea elimina el envío de audio a Groq. Costo: CPU; medir.
2. **Limpieza de zombis del harness** (P7/P8): `limpiar-navegadores` ya corre; la v2 (`propuestas/B5/`) añade los `browser_harness.daemon` con más de 30 min y 0 agentes activos. Valor pequeño (2 × 9 MB): prioridad baja.
3. **Un solo venv de Jarvis** (P5): ≈1 GB de disco.
4. **Kokoro/torch solo bajo demanda**: Jarvis ya carga el TTS local de forma perezosa (📄 código `_kokoro()`); confirmar que torch no se importa al arrancar ⏳.
5. **Whisper `small` compartido**: Jarvis y Hermes podrían usar el mismo modelo en disco (hoy cada uno descarga el suyo) ⏳.
6. **Chrome del usuario**: 7 procesos de 0,5–0,7 GB; no es del proyecto, pero es la mayor palanca de RAM libre.
7. **Memoria versionada con git**: cero costo, rollback inmediato, diff legible.
8. **Cascada de modelos terminada en local**: hoy la cascada de Hermes termina en Groq (nube); añadir Ollama como último escalón da el modo degradado real.

## 7. Arquitectura que recomiendo para FABLE

**Principio:** FABLE no es un proceso nuevo pesado; es **archivos + un router pequeño + un chequeo de salud**, apoyado en lo que ya existe (Hermes ejecuta, Jarvis comunica, git versiona).

```
 Walter ── voz/Telegram ──► JARVIS (sin cambios en fases 0–1)
                                 │ /v1/runs (approval.request, steer, stop)
                                 ▼
 FABLE = /home/walas/fable/ (git)
   ├── CONSTITUCION.md + fable/memoria/ (7 capas de §5)            ← identidad y memoria, independientes del motor
   ├── inyección en HERMES: identidad.md + core.md → SOUL.md       ← fase 1 (B2, con autorización)
   ├── fable/salud/chequeo.py (informa; cron no_agent → buzón)     ← fase 1 (A4) / producción (B7)
   ├── fable/router/ (Claude Code CLI ▸ OpenRouter free ▸ Gemini ▸ Groq ▸ Ollama)  ← fase 1 prototipo, fase 2 real
   └── fable/pruebas/hermes-home/ (HERMES_HOME alterno)            ← habilita Nivel 1
                                 ▼
                      HERMES ejecuta (navegador, computer_use, skills)
                                 │
            memoria FABLE ◄── bitácora episódica, errores, resultados
                                 └── espejo fechado → /mnt/Datos/SuperHermes/respaldos/fable/
```

**Fase 3 (si Walter la aprueba):** orquestador propio en Python entre Jarvis y Hermes que aplica los niveles de §6 a cada `approval.request`, mantiene la memoria episódica automáticamente y lleva Telegram a FABLE (hoy solo en Jarvis).

**Qué se conserva:** Hermes como ejecutor (es maduro, tiene navegador, computer_use, vault, cron, API de runs); Jarvis como interfaz de voz (ya afinado: Whisper small, VAD, buzón); SuperHermes como respaldo.
**Qué se mejora:** memoria (git), seguridad (permisos), cascada de modelos (local al final), observabilidad (salud).
**Qué se reemplaza:** nada en fases 0–2. En fase 3, el acoplamiento directo Jarvis→Hermes pasa por FABLE.

## 8. Alternativas investigadas y comparación

Investigado el 12 nov 2026 (fase 1), sin instalar nada. Fuentes: 📄 oficial del proveedor · 📰 terceros (orientativo) · ✅ medido aquí.

| Área | Veredicto | Evidencia | Descartado y por qué |
|---|---|---|---|
| Abstracción de modelos | **Router propio** (`fable/router/router.py`, 230 líneas, solo stdlib) ✅ hecho y probado (8 pruebas) | Cascada verificado→cuota→internet→local; 0 MB extra de RAM (es un script) | **LiteLLM**: su proxy Python pica en ~359 MB en la prueba oficial y terceros miden 400–770 MB en reposo; necesita PostgreSQL para claves/gasto y la guía oficial pide 4 GB RAM por worker 📄 docs.litellm.ai. Con 1,8 GB libres, no. **Solo `fallback_providers` de Hermes**: sirve para Hermes, pero no termina en local ni aplica cuotas por proveedor. |
| Memoria persistente | **Markdown + git** (hecho) · índice FTS solo si supera ~500 archivos | Versión, diff y rollback gratis; legible por cualquier motor | **mem0**: stack FastAPI + Next.js + Postgres/pgvector, ~2 GB RAM recomendados 📰. **Letta**: es un runtime completo que "posee" el bucle del agente (choca con Hermes) 📰. Ambos añaden servicios y RAM que no hay. |
| Modelo local offline | **`qwen3.5:4b`** se mantiene (instalado, 3,3 GB) como último escalón; **`qwen3.5:2b`** para cuando la RAM libre < 3 GB | Único motor sin internet; cascada probada | Phi-4-mini (3,8B, ~2,3 GB en Q4) es la alternativa citada para razonamiento 📰; probar solo si se amplía la RAM. Sin GPU no hay más margen. |
| Orquestación | **Proceso Python propio** sobre la API de runs de Hermes (fase 3) | Lo específico (`approval.request`, niveles §6, buzón) no lo resuelve ningún framework | LangGraph/CrewAI/AutoGen: dependencias pesadas, sin soporte nativo de la runs API de Hermes. |
| STT de Hermes | **faster-whisper local** (ya instalado en el Python de Hermes) — propuesta B3 | Privacidad y sin cuota (Groq: 28 800 s de audio/día) | Groq Whisper: válido como respaldo; openai-whisper: más lento en CPU. |
| Proveedores en nube | **Groq primero** (sin retención por defecto, ZDR), **OpenRouter `:free`** con cuota de 50/día compartida, **Gemini gratis al final o fuera** (entrena y revisa humanos) 📄 — propuesta B9 | Tabla completa con fuentes en `fable/memoria/agentes/proveedores.md` | Modelos de pago: solo con decisión C1. |
| Ejecución | **Hermes** (actual) | Navegador, computer_use, vault, cron y runs API ya existen | OpenJarvis orchestrator / agente propio: rehacer lo caro sin ganancia. |

## 9. Mejoras que puedo desarrollar sin afectar producción (Nivel 0–1, en `/home/walas/fable/`)

| # | Mejora | Estado |
|---|---|---|
| A1 | Repo git con Constitución íntegra, anexo, `.gitignore` | ✅ hecho (fase 0) |
| A2 | Copia fiel del código propio y unidades (`jarvis/`, `hermes/`, `sistema/`) | ✅ hecho, verificado con `diff` |
| A3 | Memoria por capas poblada con lo auditado | ✅ hecho |
| A8 | Este informe | ✅ v1.0; alternativas (§8) y proveedores ⏳ fase 1 |
| A4 | `fable/salud/chequeo.py`: RAM, carga, discos, servicios, procesos, puertos, exposición a red, permisos, cron, buzón, modelos → `.md` con estado OK/ATENCIÓN/CRÍTICO | ✅ hecho y probado (0,4 s; detectó RAM baja, CPU saturada, 2 daemons zombis, 32 permisos abiertos) |
| A5 | `fable/router/`: cascada verificado → cuota diaria → internet → clave → local; identidad de FABLE como system prompt; `modelos.json` sin claves | ✅ hecho; 8/8 pruebas con motores simulados; `--estado` muestra que hoy usaría Ollama (los de nube están "no verificado" hasta que Walter confirme opt-out/ZDR). No se hizo llamada real (RAM 1,8 GB; cuota OpenRouter 50/día compartida) |
| A6 | `fable/pruebas/hermes-home/`: HERMES_HOME alterno, puerto 8643, locks propios, sin claves | ⚠️ el intento con solo variables de entorno **no aísla**: Hermes instala un runtime por "data root" y escribió `~/.hermes/tools/facts.json` (caché) y `.pyc`. Causa raíz y diseño nuevo en `docs/aislamiento-hermes.md` |
| A6b | **Sandbox v2** `fable/pruebas/hermes-sandbox.sh` (bwrap + `unshare -Urn` + scope systemd): lista blanca de archivos, producción invisible, runtime RO resuelto desde `facts.json`/`selected.json`, red aislada con relay unix opcional a Ollama, sin escritorio, límites 2G/200%/256, guardarraíl `FABLE_SANDBOX_OK` | ✅ **78/78 pruebas automatizadas** (`test_sandbox.sh`, dos ejecuciones, control negativo con 44 fallos fuera del sandbox). No ejecuta `hermes`: Nivel 2 pendiente con plan exacto (`docs/plan-validacion-A6.md`) |
| A11 | `fable/salud/mapa_rutas_hermes.py`: mapa de variables (código) + rutas reales del gateway (`/proc`) + herramientas de aislamiento | ✅ hecho, solo lectura; informe en `fable/salud/informes/` |
| A7 | `respaldos/a-disco-d.sh`: copia fechada de lo versionado + manifiesto sha256 a `/mnt/Datos/SuperHermes/respaldos/fable/` | ✅ hecho; primer respaldo `2026-11-12_1225` (72 archivos) verificado íntegro |
| A9 | `scripts/preparar-permisos.sh`: **muestra** respaldo, `chmod` y rollback de B1, no los ejecuta | ✅ hecho; lista 32 elementos (31 en `skills/`, `memories/USER.md`) |
| A10 | Límites y privacidad de cada proveedor con documentación oficial → `agentes/proveedores.md` | ✅ hecho (OpenRouter, Groq, Google AI Studio oficiales). Pendientes de cuenta: opt-out OpenRouter y ZDR Groq (solo Walter) |
| B-prep | `docs/propuestas-produccion.md`: B1–B9 con respaldo, comando, verificación y rollback; `propuestas/B2` (bloque SOUL), `B4` (código + diff, compila), `B5` (v2 probada en ensayo) | ✅ hecho, nada instalado |

## 10. Mejoras que requieren autorización (Nivel 3) — se preparan aquí, Walter decide

| # | Mejora | Riesgo si no se hace | Instalación (resumen) | Rollback |
|---|---|---|---|---|
| B1 | `chmod 700` a 29 skills y `600` a `memories/USER.md` | Inyección local (R1) | Un comando (lo imprime A9); respaldo de permisos previo | `chmod` inverso desde el respaldo |
| B2 | Inyectar `identidad.md` + `core.md` en `~/.hermes/SOUL.md` | FABLE no existe en Hermes | Editar con respaldo en `~/.claude/backups/`; recarga del gateway ⏳ (`systemctl --user reload` existe en la unidad) | Restaurar `SOUL.md` |
| B3 | `stt.provider` de Hermes → local | Audio a Groq | 1 línea en `config.yaml` con respaldo; medir CPU | Restaurar línea |
| B4 | Clave del api_server en una sola fuente | Desincronización (R7) | `hermes.env` pasa a leer `~/.hermes/.env`; sin cambiar valores | Restaurar `hermes.env` |
| B5 | Ampliar `limpiar_navegadores.py` para que también cierre `browser_harness.daemon` con más de 30 min y 0 agentes activos (lee `active_agents` de `gateway_state.json`). v2 lista y probada en modo ensayo: `propuestas/B5/limpiar_navegadores.py` | Zombis del harness: 9 MB cada uno, riesgo bajo | Copia con respaldo a `~/.hermes/scripts/`; el cron `limpiar-navegadores` ya la ejecuta cada 10 min | Restaurar el original desde el respaldo |
| B6 | Retirar `~/jarvis_voz.py` y `~/.openjarvis/.venv` | Confusión, 1 GB | **Mover** a `~/.claude/backups/` (no borrar) | Mover de vuelta |
| B7 | Chequeo de salud como cron `no_agent` con entrega al buzón | Sin vigilancia | `hermes cron add --script` → `fable/salud/` | `hermes cron remove` |
| B8 | MCP canva: `hermes mcp login canva` interactivo o `enabled: false` | Ruido | 1 línea o 1 comando | Restaurar línea |
| B9 | Mover Gemini del **primer** fallback de Hermes al último (o quitarlo para tareas con datos de Walter) y subir Groq (activando ZDR en su consola) | Términos oficiales del nivel gratis de Gemini: Google usa prompts/respuestas para entrenar y pueden revisarlos humanos (R5) | Editar `fallback_providers` en `config.yaml` con respaldo; ZDR lo activa Walter en console.groq.com (ajuste de cuenta) | Restaurar bloque |

## 11. Plan de implementación por prioridades

| Prioridad | Qué | Nivel | Cuándo |
|---|---|---|---|
| 1 | Fase 0: cimiento (A1–A3, A8 v1) | 0 | ✅ hoy |
| 2 | A4 salud + A9 permisos (muestra) + A10 proveedores | 0–1 | fase 1, inmediato |
| 3 | A6 HERMES_HOME de prueba | 1 | fase 1 |
| 4 | A5 router prototipo + pruebas | 1 | fase 1 |
| 5 | A7 respaldo a disco D | 0 | fase 1 |
| 6 | Cierre de §8 con fuentes; informe v1.1 | 0 | fin de fase 1 |
| 7 | B1 permisos → B9 Gemini al final → B2 SOUL → B7 salud → B4 clave → B3 STT → B6 limpieza → B5 limpiador v2 → B8 canva (detalle y comandos en `docs/propuestas-produccion.md`) | 3 | fase 2, uno por vez, con el sí de Walter |
| 8 | Orquestador FABLE + Telegram en FABLE | 3 | fase 3, diseño aparte |

## 12. Pruebas necesarias para validar cada etapa

- **Fase 0:** `git log` con commit inicial; `diff` de copias sin diferencias; PIDs 3347 y 1655 inalterados; `systemctl --user is-active` ×2 `active`; escaneo de secretos vacío (solo falsos positivos documentados); `CONSTITUCION.md` termina en «Fin de la Constitución de FABLE 5.1».
- **A4 salud:** salida coincide con `free`, `ss`, `systemctl`, `ps`; detecta un harness huérfano real.
- **A5 router:** prueba automatizada: proveedor simulado caído → cae al siguiente; termina en Ollama; nunca llama a un proveedor marcado "no verificado".
- **A6 HERMES_HOME de prueba:** arranca en otro puerto; `~/.hermes/` sin cambios (`find -newer`); se apaga limpio.
- **A7 respaldo:** carpeta fechada en disco D; `sha256sum` coincide; no toca nada fuera de `respaldos/fable/`.
- **B1:** `stat` muestra 700/600; Hermes sigue cargando skills (`hermes skills list` ⏳ o prompt snapshot).
- **B2:** Hermes responde "quién eres" con la identidad FABLE; gateway no reiniciado o reinicio registrado.
- **B3:** una transcripción local correcta; CPU medida; latencia aceptable para Telegram.
- **B5/B7:** `jobs.json` muestra `paused: false`; salida llega al buzón de Jarvis.
- **Siempre:** después de cada B, PIDs/servicios, `journalctl` sin errores nuevos, línea en `CHANGELOG.md`.

## 13. Costos estimados y alternativas gratuitas

| Partida | Costo | Alternativa gratuita |
|---|---|---|
| Todo el software del proyecto (git, Python, scripts, Ollama, Hermes, OpenJarvis) | $0 | — |
| Modelos de Hermes | $0 (`:free`, planes gratis) ⏳ límites | Cascada + Ollama local |
| Claude Pro | Ya pagado por Walter (sin costo marginal) | Hermes con modelos gratis (menor calidad) |
| RAM 16 GB (C2) | Gasto único (precio local ⏳; módulo SO-DIMM DDR4, verificar compatibilidad del S145 ⏳) | Cerrar Chrome al usar los agentes; limpiar huérfanos |
| Modelo de pago para Hermes (decisión previa pendiente) | Variable | Seguir con `:free` y aceptar calidad |

Regla aplicada: nada de lo anterior se contrata ni se compra sin el sí de Walter.

## 14. Decisiones que requieren intervención del propietario

1. **C1 Definición de costo cero:** ¿"sin costo marginal nuevo" (Claude Pro cuenta) o "absoluto"? Cambia si Claude puede ser motor de FABLE.
2. **C2 RAM a 16 GB:** gasto; mayor impacto para el modo local.
3. **C3 Sesión autónoma de Hermes (`sesion-reposo`):** el `auditor` la pausó (`congelado: true`) el 31 oct al detectar cambios graves (config/.env, puertos nuevos en 0.0.0.0:7070/7071, "uso desbocado" de 250–290 llamadas/hora, `inkling:free` con costo). Los 6 cron de vigilancia y tareas sí corren. Decidir si se reanuda con `hermes-reanudar` ahora o cuando FABLE supervise (B7).
4. **C4 Alcance de la fase 3** (orquestador propio, Telegram en FABLE).
5. **C5 Hueco de §2 de la Constitución:** aceptar la jerarquía propuesta o enviar la original.
6. **B1–B9:** cada una, una por vez.
7. **Ajustes de cuenta (solo Walter):** opt-out de entrenamiento en OpenRouter, ZDR en Groq, ajuste de entrenamiento en su cuenta de Claude.
8. **Prueba de Nivel 2 del sandbox** (`docs/aislamiento-hermes.md`, sección 4): ~15 min, sin instalar nada; confirma si Hermes puede probarse sin tocar producción.

## 15. Recomendación final como arquitecto responsable

FABLE debe ser **pequeño y de archivos**, no un cuarto proceso que compita por 1,8 GB de RAM. Lo valioso ya existe: Hermes ejecuta bien, Jarvis escucha bien, SuperHermes respalda. Lo que falta es lo que la Constitución llama identidad, memoria versionada, autonomía por niveles y supervisión, y eso se resuelve con un repositorio git, siete carpetas de memoria, un chequeo de salud y un router corto que termine en local.

Orden que recomiendo (revisado el 12 nov por la noche): **B9 primero** — Gemini gratis entrena con los datos de Walter y hoy es el primer fallback de Hermes: es el único riesgo *activo*. Después **B1** (los 777 son higiene y defensa en profundidad: con los padres en 700 no son explotables hoy). Después **B2** (que Hermes sepa que es parte de FABLE), después **B7** (que FABLE vea lo que pasa). La RAM (C2) es la mejor inversión si Walter quiere un modo local serio; sin ella, el modo offline es de emergencia y hay que decirlo así.

No recomiendo: frameworks de orquestación, servicios de memoria con embeddings, ni cambiar a modelos de pago en esta etapa. Sí recomiendo: investigar en la fase 1, con documentación oficial, qué hacen los proveedores `:free` con los datos, porque la bóveda de Hermes toca una cuenta de dinero real.

---
*Próxima versión (1.1): cierre de §8 con fuentes, resultados de A4–A7, tabla de proveedores verificada.*
