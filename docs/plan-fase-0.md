# Proyecto FABLE 5.1 — Auditoría, mejoras y plan completo

Fecha: 12 nov 2026 · Arquitecto responsable: Claude Code · Estado: **plan; nada ejecutado todavía**.
Auditoría realizada en solo lectura (anexo al final). Sin credenciales en este documento.

## Context

Walter entregó la Constitución FABLE 5.1 (cerebro central persistente que dirige a Hermes y Jarvis, costo cero, local-first, memoria independiente del modelo) y un brief que me nombra arquitecto con iniciativa propia: auditar, investigar, proponer y desarrollar en aislamiento; él decide qué entra en producción. Primero había que saber qué hay en el equipo y qué entorno queda autorizado. Eso está resuelto: este plan fija el entorno, lo que no se toca, las mejoras priorizadas, la arquitectura recomendada, las fases y cómo se verifica cada una.

---

## 1. Entorno autorizado y elementos intocables

**Autorizado (única zona de escritura):** `/home/walas/fable/` — carpeta nueva, ext4, con git. Hoy no existe; se crea en la fase 0.

**Intocables durante todo el proyecto salvo autorización explícita por escrito de Walter (Nivel 3):**
- `~/.openjarvis/` (Jarvis en producción, PID 3347) y `~/.hermes/` (Hermes, gateway PID 1655).
- `/mnt/Datos/SuperHermes/` (memoria larga de Hermes; solo lectura; NTFS sin exec).
- Servicios `hermes-gateway.service`, `hermes-presencia.service`, autostart `jarvis.desktop`, crontab de usuario y los 7 cron jobs internos de Hermes.
- Todo `.env`, `auth.json`, `vault/`, `telegram.env`, `hermes.env`.
- La Constitución: se copia íntegra; cualquier propuesta va en un anexo separado marcado `[PROPUESTA — pendiente de revisión]`.

**Regla de trabajo:** copiar, nunca mover. Verificar al final de cada fase que los PIDs 3347 y 1655 siguen siendo los mismos (nada se reinició).

## 2. Respuesta a "¿te puedes clonar?" — NO

Claude (Fable 5.1) es un modelo alojado; no hay pesos que copiar ni forma de ejecutarlo en el portátil. Lo viable, y es lo que la propia Constitución §8 pide: **FABLE es una capa de identidad + memoria en archivos locales** que cualquier motor carga al arrancar (Claude cuando Walter trabaja conmigo; nemotron/Gemini/Groq vía Hermes con internet; qwen local vía Ollama sin internet). La identidad persiste en disco; el motor rota.

## 3. Hallazgos nuevos de la auditoría ampliada (hechos comprobados)

Además de lo del informe anterior (anexo A1–A10):

1. **Seguridad — permisos abiertos:** 29 de las 32 carpetas de `~/.hermes/skills/` y `~/.hermes/memories/USER.md` están en `777` (cualquier proceso del equipo puede escribirlas). Las skills y USER.md entran al prompt de Hermes: es un vector de inyección de instrucciones local. Los `.env`, `config.yaml`, `auth.json` y `vault/` sí están bien (600/700).
2. **Hardware saturado, pero no por Jarvis/Hermes:** load average 8,8 en 8 hilos lógicos (4 núcleos físicos), 1,8 GB de RAM disponible, zram 3,5 GB en uso. Los mayores consumidores son Chrome (7 procesos de 500–740 MB) y claude-desktop. Hay swapfile de 24 GB + zram 5,7 GB. GPU: Intel Iris Plus integrada (sin CUDA): la inferencia local es solo CPU.
3. **Dependencias Jarvis** (venv Python 3.13): `faster-whisper 1.2.1`, `ctranslate2 4.8.4`, `edge-tts 7.3.1`, `kokoro 0.9.4` (arrastra `torch 2.15 CPU` ≈ 1 GB en disco y ~400 MB en RAM al cargar), `onnxruntime 1.31`, `httpx 0.28`, `openai 2.54`. Dos venvs duplicados (`~/.openjarvis/.venv` y `~/.openjarvis/src/.venv`).
4. **Hermes ya tiene `faster-whisper` instalado** en su Python 3.14: la STT por Groq (nube) podría ser local sin instalar nada (hoy `stt.provider: groq`).
5. **api_server de Hermes** escucha solo en `127.0.0.1:8642` (verificado con `ss`), `approvals.mode: smart`, `allow_all_users: false`. Correcto.
6. **Documentación previa útil:** `~/informe-integracion-jarvis-hermes-2026-11-03.md` (28 KB), `~/informe-jarvis-asistente-2026-11-04.md`, `~/informe-hermes-2026-10-30.md`, `~/plan-edge-tts-jarvis-2026-11-03.md`. Se copian a `fable/docs/historico/`.
7. **Hueco en la Constitución:** entre el título `## 2. JERARQUÍA DEL ECOSISTEMA (INQUEBRANTABLE)` y «Reglas de autoridad:» no llegó la lista de la jerarquía. Propuesta (a revisar por Walter): `1. Usuario (autoridad final) → 2. FABLE (planifica, prioriza, evalúa) → 3. HERMES (ejecuta) → 4. JARVIS (comunica)`.

## 4. Crítica técnica de la Constitución frente a la realidad

| Regla | Realidad en el equipo | Aclaración que propongo (anexo, no cambio del texto) |
|---|---|---|
| §3 Costo cero absoluto | Claude Pro ya se paga; Hermes usa `:free` de OpenRouter/Gemini/Groq | Definir "costo cero" = **sin costo marginal nuevo**. Si no, Claude queda prohibido como motor. |
| §3 Verificar límites de cada gratuito | OpenRouter `:free` cambia cuotas y modelos sin aviso (`inkling:free` dejó de serlo); los `:free` pueden entrenar con los datos | Registro `fable/memoria/agentes/proveedores.md` con límites, privacidad y fecha de verificación. Revisión mensual (Nivel 0). |
| §4 Operar sin internet | Hermes razona 100 % en nube; local solo Ollama `qwen3.5:4b` en CPU, 1,8 GB RAM libres | El modo offline real = voz + memoria + tareas simples con 2–4B, lento. No es planificación. Decirlo explícito. |
| §2 FABLE→HERMES→JARVIS | Jarvis habla directo con Hermes (8642); Hermes decide cada paso | "Hermes no decide" es ficción: es un agente. Lo que FABLE controla: objetivo, reglas y **aprobación de cada acción** (la API de runs ya emite `approval.request`). |
| §5 Versión + rollback de memoria | Texto plano sin versiones en `~/.hermes/memories/`; SuperHermes en NTFS | **git** en ext4 da versión, registro y rollback gratis. SuperHermes queda como espejo (§4 sincronización eventual). |
| §6 Nivel 1 "entorno de prueba" | No existe: todo es producción | Crear `fable/pruebas/hermes-home/` (HERMES_HOME alterno, puerto distinto). Hasta entonces, todo cambio a Jarvis/Hermes es Nivel 3. |
| §7 Reconstrucción automática vs §6 Nivel 3 | Contradicción | Restaurar desde respaldo verificado y registrado = Nivel 1; cualquier otra reparación = Nivel 3. |
| §9 Evolución continua | 6/7 cron jobs pausados; Canva MCP falla OAuth en cada arranque | La autonomía está congelada; reactivarla es decisión de Walter. |
| §1 Sobrevivir a fallos | 2 `browser_harness.daemon` vivos, `limpiar-navegadores` pausado, equipo al límite | Primer servicio de FABLE: chequeo de salud que solo **informa** (Nivel 0). |

## 5. Mejoras propuestas, priorizadas

### A. Las desarrollo yo en `/home/walas/fable/` sin tocar producción (Nivel 0–1)

| # | Mejora | Valor | Cómo se verifica |
|---|---|---|---|
| A1 | Repo git con Constitución íntegra, anexo de aclaraciones, `.gitignore` de secretos | Identidad persistente y versionada (§5) | `git log`; `grep -rE 'KEY=|TOKEN='` vacío |
| A2 | Copia fiel del código propio (`jarvis/`, `hermes/`, `sistema/`) | Deja de depender de que un `update` no lo pise | `diff` sin diferencias con los originales |
| A3 | Memoria por capas (`fable/memoria/`) poblada con lo auditado: agentes, proveedores, trampas conocidas | Continuidad entre sesiones y motores (§5) | Archivos existen; un motor nuevo responde bien a "¿qué es Hermes y dónde vive?" leyendo solo la memoria |
| A4 | `fable/salud/chequeo.py`: RAM, carga, puertos 8642/11434, servicios, harness huérfanos, permisos 777, cuota de proveedores → informe `.md` | Anti-fragilidad §7 sin tocar nada | Ejecutarlo a mano; compara con `ps`/`ss`/`systemctl` |
| A5 | `fable/router/` prototipo: abstracción de modelos (Ollama local / OpenRouter free / Claude Code CLI) con prueba de disponibilidad y caída en cascada; probado contra Ollama local y, si hay cuota, OpenRouter | Independencia de proveedor §8 | Prueba automatizada: apagar un proveedor simulado → cae al siguiente |
| A6 | `fable/pruebas/hermes-home/`: HERMES_HOME alterno con `config.yaml` mínimo, **otro puerto**, sin claves de producción | Habilita Nivel 1 (§6) | Arranca `hermes` con `HERMES_HOME` apuntando ahí y no toca `~/.hermes` |
| A7 | `fable/respaldos/a-disco-d.sh`: copia fechada de memoria + docs a `/mnt/Datos/SuperHermes/respaldos/fable/` (crear subcarpeta, no tocar lo demás) | §4 sincronización eventual | Carpeta fechada aparece; `sha256sum` coincide |
| A8 | Informe de 15 secciones en `fable/docs/informe-auditoria-fable-2026-11-12.md` + investigación de alternativas con fuentes oficiales | Entregable del brief | Secciones 1–15 presentes; cada afirmación marcada hecho / fuente / hipótesis |
| A9 | Script `fable/scripts/preparar-permisos.sh` que **muestra** (no ejecuta) los `chmod` para cerrar los 777 | Prepara B1 sin ejecutarla | Imprime la lista; no cambia nada |

### B. Requieren autorización de Walter (Nivel 3) — las preparo, él decide

| # | Mejora | Riesgo si no se hace | Cómo se instala |
|---|---|---|---|
| B1 | `chmod 700` a las 29 skills y `600` a `USER.md` | Inyección local de instrucciones a Hermes | Un comando listado por A9; respaldo previo en `~/.claude/backups/` |
| B2 | Inyectar `fable/memoria/identidad.md` + `core.md` en `~/.hermes/SOUL.md` | FABLE no existe en el motor de Hermes | Edición con respaldo; `hermes` recarga sin reinicio del gateway (`systemctl --user reload`, verificar) |
| B3 | STT de Hermes a local (`stt.provider` → faster-whisper ya instalado) | Dependencia de Groq y envío de audio a terceros | Cambio de 1 línea en `config.yaml` con respaldo; medir CPU |
| B4 | Unificar la clave del api_server en una sola fuente (hoy duplicada en `hermes.env` y `.env`) | Desincronización silenciosa | `hermes.env` → lee de `~/.hermes/.env`; sin cambiar valores |
| B5 | Activar `limpiar-navegadores` y `auditor` (cron de Hermes, hoy pausados) | Chromium huérfanos tumban el equipo | `hermes cron resume <id>` |
| B6 | Retirar `~/jarvis_voz.py` obsoleto y el venv duplicado `~/.openjarvis/.venv` | Lanzar la versión vieja por error; 1 GB de disco | Mover a `~/.claude/backups/` (no borrar) |
| B7 | Chequeo de salud (A4) como cron `no_agent` de Hermes con entrega al buzón de Jarvis | FABLE no vigila nada en producción | `hermes cron add --script` apuntando a `fable/salud/` |
| B8 | Cerrar o arreglar el MCP `canva` (OAuth falla en cada arranque) | Ruido y reintentos | `hermes mcp login canva` interactivo, o `enabled: false` |

### C. Decisiones que solo Walter puede tomar

1. **Definición de costo cero** (sin costo marginal vs. absoluto). Cambia si Claude puede ser motor de FABLE.
2. **RAM:** el equipo está al límite con 11 GB. Ampliar a 16 GB es gasto (Nivel 3) y la mejora de mayor impacto para el modo local.
3. **Reactivar la autonomía de Hermes** (cron jobs pausados) o mantenerla congelada hasta que FABLE la supervise.
4. **Alcance de la fase 2** (orquestador propio entre Jarvis y Hermes, con Telegram en FABLE) una vez validada la fase 1.
5. **Hueco de §2** de la Constitución: aceptar la jerarquía propuesta o enviar la original.

## 6. Arquitectura recomendada

```
 Walter ── voz/Telegram ──► JARVIS (~/.openjarvis; sin cambios en fases 0–1)
                                 │ /v1/runs (approval.request, steer, stop)
                                 ▼
 FABLE (identidad + memoria en ~/fable, git) ──► inyectada en HERMES (SOUL + prompt)      [fase 1, B2]
   │                                             ▲
   ├── salud/chequeo.py (informa)                │ api_server 127.0.0.1:8642
   ├── router/ (Ollama ▸ OpenRouter free ▸ Claude Code CLI; cascada por disponibilidad)  [fase 2]
   └── orquestador propio entre Jarvis y Hermes; aprueba/niega acciones según §6         [fase 2]
                                                 ▼
                                      HERMES ejecuta (navegador headed, computer_use, skills)
                                                 │
                          memoria FABLE ◄── bitácora, resultados, errores
                                 │
                                 └── espejo fechado → /mnt/Datos/SuperHermes/respaldos/fable/
```

**Alternativas a evaluar durante A8 (con documentación oficial, sin instalar nada):**
- *Abstracción de modelos:* router propio en Python (~200 líneas, cero dependencias) vs. LiteLLM (completo pero pesado para 11 GB) vs. usar el propio router de Hermes (`fallback_providers`, ya existe). Hipótesis inicial: router propio para FABLE + `fallback_providers` de Hermes para la ejecución.
- *Memoria:* markdown + git + índice SQLite FTS (como SuperHermes) vs. Letta/MemGPT o mem0 (añaden servicio y RAM). Hipótesis: markdown + git; FTS solo si la memoria supera ~500 archivos.
- *Modelos locales para CPU y ≤2 GB libres:* `qwen3.5:2b`/`4b` (instalados) vs. alternativas de 1–3B cuantizadas. Hipótesis: 4b es el techo real con la RAM actual.
- *Orquestación:* proceso Python propio vs. frameworks (LangGraph, CrewAI). Hipótesis: propio; los frameworks suman dependencias sin resolver lo específico (runs API de Hermes).
Cada alternativa se cierra en el informe con: fuente oficial, requisitos, costo real, veredicto.

## 7. Fases

**Fase 0 — Cimiento (tras aprobar este plan; Nivel 0; sin tocar producción)**
1. `mkdir ~/fable && git init`; mover la sesión a esa carpeta (`change_directory`).
2. A1: `CONSTITUCION.md` (dos partes unidas sin cambiar una palabra; hueco de §2 marcado con la propuesta entre `[PROPUESTA…]`), `ANEXO-aclaraciones.md` (tabla §4), `README.md`, `.gitignore`.
3. A2: copias a `jarvis/`, `hermes/`, `sistema/` + `docs/historico/` con los 4 informes previos.
4. A3: esqueleto `fable/memoria/{identidad,core}.md`, `proyectos/`, `episodica/`, `semantica/`, `agentes/{jarvis,hermes,proveedores}.md`, `evolucion/CHANGELOG.md`, poblados con lo auditado.
5. A8: informe de 15 secciones (borrador completo con lo ya verificado; la parte de alternativas se completa en fase 1).
6. Commit inicial. Verificación de fase (sección 8).

**Fase 1 — Desarrollo aislado (Nivel 0–1, iniciativa propia dentro de `~/fable`)**
1. A4 chequeo de salud. 2. A5 router prototipo con pruebas. 3. A6 HERMES_HOME de prueba. 4. A7 respaldo a disco D. 5. A9 script de permisos (solo muestra). 6. Investigación de alternativas (sección 6) y cierre del informe. 7. Preparar B1–B8 como instrucciones exactas + respaldo, sin ejecutar.
Entrega: informe final + lista "desarrollado y probado en aislamiento" vs. "pendiente de autorización".

**Fase 2 — Integración en producción (solo lo que Walter autorice, una mejora por vez)**
Orden sugerido por riesgo/beneficio: B1 → B2 → B5 → B7 → B4 → B3 → B6 → B8. Cada una: respaldo → cambio → prueba → verificación de PIDs/servicios → registro en `evolucion/CHANGELOG.md` → rollback documentado.

**Fase 3 — Orquestador FABLE (diseño aparte tras validar fase 2)**
Proceso propio entre Jarvis y Hermes, Telegram en FABLE, memoria episódica automática.

## 8. Verificación de la fase 0 (criterio de "terminado")

- `git -C ~/fable log --oneline` → 1 commit.
- `diff -r` de `jarvis/`, `hermes/`, `sistema/` contra los originales → sin diferencias.
- `ps -o pid,etime -p 3347,1655` → mismos PIDs y uptime continuo.
- `systemctl --user is-active hermes-gateway hermes-presencia` → `active` ×2.
- `grep -rlE '(sk-or-|sk-ant-|gsk_|AIza|[0-9]{9,10}:AA|API_KEY=|TOKEN=)' ~/fable` → vacío.
- `ls -la ~/.openjarvis ~/.hermes` → fechas de modificación sin cambios por esta sesión (salvo archivos de estado que escriben solos).
- `CONSTITUCION.md` termina en «Fin de la Constitución de FABLE 5.1».

## 9. Entregable: estructura del informe (15 secciones del brief)

`~/fable/docs/informe-auditoria-fable-2026-11-12.md`: 1 Estado real · 2 Arquitectura actual · 3 Problemas y errores · 4 Riesgos técnicos y de seguridad · 5 Dependencias y puntos únicos de fallo · 6 Oportunidades · 7 Arquitectura recomendada · 8 Alternativas y comparación · 9 Mejoras sin afectar producción (A) · 10 Mejoras con autorización (B) · 11 Plan por prioridades · 12 Pruebas por etapa · 13 Costos y alternativas gratuitas · 14 Decisiones del propietario (C) · 15 Recomendación final. Cada dato marcado: **hecho comprobado / fuente / hipótesis / no verificado**.

---

# ANEXO — Auditoría de descubrimiento (solo lectura)

## A1. Jarvis — ubicación

| Qué | Ruta |
|---|---|
| Raíz (datos + código propio) | `/home/walas/.openjarvis/` |
| Código base OpenJarvis (git, `open-jarvis/OpenJarvis`, commit `45504ac`, 1 nov 2026, `1.0.5.dev163`, limpio) | `/home/walas/.openjarvis/src/` |
| Venv que corre Jarvis (Python 3.13.18) | `/home/walas/.openjarvis/src/.venv/` |
| Venv del CLI `jarvis` (duplicado) | `/home/walas/.openjarvis/.venv/` |
| **Programa activo** | `/home/walas/.openjarvis/jarvis_voz.py` (839 líneas, 10 nov) |
| Puente a Hermes | `hermes_runs.py` (runs/SSE), `hermes_cliente.py` (chat/completions, respaldo) |
| Otros propios | `jarvis_tareas.py`, `voz_edge.py`, `puente_cron.py`, `jarvis.sh` |

Obsoletos: `~/jarvis_voz.py` (1 nov, 92 líneas, sin Hermes); `~/jarvis.sh` (ya apunta bien, redundante).

## A2. Hermes — ubicación

| Qué | Ruta |
|---|---|
| HERMES_HOME | `/home/walas/.hermes/` |
| Código (git `NousResearch/hermes-agent`, `v0.21.7+241.g3b63f7b`, 12 oct 2026, limpio) | `/home/walas/.hermes/hermes-agent/` |
| Python / Node propios | `~/.hermes/tools/python-3.14.7+…/`, `~/.hermes/tools/node-26.7.0-…/` |
| Binario | `~/.local/bin/hermes` → `~/.hermes/hermes-agent/.hermes/bin/hermes` |
| Scripts propios | `~/.hermes/scripts/` (`presencia.py`, `buzon_jarvis.py`, `revision_diaria_jarvis.py`, `auditor_jarvis.py`, `limpiar_navegadores_jarvis.py`, `tts_hermes*.py`) |
| Memoria larga | `/mnt/Datos/SuperHermes/` (skill `~/.hermes/skills/superhermes/superhermes.py`) |
| Salidas de trabajo | `~/hermes-trabajo/` |

Una sola instalación (`~/.hermes/installs/5f1dacf39031e9ba`).

## A3. Separadas: `~/.openjarvis/` y `~/.hermes/`, unidas por código propio en ambas y SuperHermes.

## A4. Tecnologías
**Jarvis:** Python 3.13; faster-whisper `small` int8 CPU 4 hilos + Silero VAD; Edge TTS → Kokoro; sounddevice/soundfile/pactl; httpx; OpenJarvis (motor ollama, SQLite).
**Hermes:** Python 3.14 (8 438 .py) + Node 26 (TS/JS) + Rust; gateway systemd + api_server; SQLite; Chromium headed; computer_use; vault Fernet; MCP canva (fallando); 32 skills.

## A5. Ejecución (verificado)
Jarvis: autostart `~/.config/autostart/jarvis.desktop` → `~/.openjarvis/jarvis.sh`; PID 3345→3347; crontab `*/5 * * * * python3 ~/.openjarvis/puente_cron.py`.
Hermes: `hermes-gateway.service` (PID 1655, drop-in `pantalla.conf` DISPLAY=:0), `hermes-presencia.service` (PID 1660); `127.0.0.1:8642` connected; Telegram del gateway disabled; 2 `browser_harness.daemon`; cron interno 7 jobs, 6 pausados (`revision-diaria`, `autoevaluacion-semanal`, `auditor`, `limpiar-navegadores`, `facebook-plan-lunes/jueves`), activo solo `sesion-reposo`.
Otros: `ollama serve` (PID 1921, `127.0.0.1:11434`).

## A6. Modelos
Jarvis: delega en Hermes; respaldo Ollama `qwen3.5:4b` (también `2b`); STT Whisper small local; TTS Edge→Kokoro.
Hermes: `nvidia/nemotron-3-ultra-550b-a55b:free` (OpenRouter); fallback `gemini-3.8-flash` → `nemotron-3.5-lightning:free` → `qwen/qwen3.8-27b` (Groq); auxiliares Groq; STT Groq; TTS Gemini `Kore`. SOUL: solo gratis.
Sin uso verificado: `~/models/Qwen3-Embedding-0.6B-Q8_0.gguf`, `~/llama.cpp/`.

## A7. Memorias y configuraciones
Jarvis `~/.openjarvis/`: `config.toml`; `hermes.env`, `telegram.env` (600); `SOUL.md`, `USER.md`, `MEMORY.md` (vacío), `memory.db`, `procedimientos.json`; `avisos/`; `.state/`.
Hermes `~/.hermes/`: `config.yaml` (128 KB) + 7 bak; `.env` + 2 bak; `SOUL.md`; `memories/MEMORY.md`, `USER.md`; `state.db`, `sessions/`, `logs/`, `vault/`, `auth.json`; `cron/jobs.json`, `cron/output/`; `skills/`; enlaces `roadmap.md`, `test-10dias.md` → SuperHermes.
SuperHermes `/mnt/Datos/SuperHermes/`: `memoria/` (12), `bitacora/`, `archivos/`, `registros/`, `respaldos/`, `fundacion/` (11), `superhermes.db`.
Claude: `~/.claude/projects/-home-walas/memory/jarvis-hermes-arquitectura.md`.

## A8. Conexiones (verificadas en código)
```
 Walter ─ voz/Telegram ─► JARVIS jarvis_voz.py (PID 3347)
   ├─► 127.0.0.1:8642 /v1/runs (SSE) — hermes_runs.py; respaldo /v1/chat/completions — hermes_cliente.py
   │     clave ~/.openjarvis/hermes.env = API_SERVER_KEY de ~/.hermes/.env (duplicada)
   ├─► escribe skills en ~/.hermes/skills/<slug>/SKILL.md — jarvis_tareas.py
   └─◄ buzón ~/.openjarvis/avisos/ ◄ ~/.hermes/scripts/*_jarvis.py (buzon_jarvis.py) y puente_cron.py (*/5 min, cron/output facebook-plan)
 HERMES gateway (PID 1655) ─ api_server 8642 ─ nemotron :free ─ DISPLAY=:0 ─ SuperHermes
 Ollama 11434 ◄ Jarvis solo si Hermes no responde
```

## A9. Instalación activa
Jarvis: `~/.openjarvis/jarvis_voz.py` (proceso vivo, autostart, único que importa `hermes_runs`). Hermes: `~/.hermes/hermes-agent/` + HERMES_HOME `~/.hermes/` (servicio running, puerto 8642 por PID 1655, un solo `installs/`).

## A10. Riesgos
RAM 11 GB / 1,8 GB disponibles; carga 8,8/8; Canva MCP OAuth falla; 6/7 cron pausados; 2 harness vivos; `~/jarvis_voz.py` obsoleto; `/mnt/Datos` NTFS sin exec.

## A11. Seguridad y permisos
Bien: `.env` 600, `auth.json` 600, `config.yaml` 600, `vault/` 700, `hermes.env`/`telegram.env` 600, api_server solo localhost, `approvals.mode: smart`, `allow_all_users: false`. Mal: 29/32 skills y `memories/USER.md` en 777. Secretos solo en los `.env` esperados (el escaneo de patrones no halló claves en informes, scripts propios ni skills).

## A12. Hardware
Lenovo IdeaPad S145, i5-1035G4 (4 núcleos/8 hilos, 1,1 GHz base), 11 GB RAM, Iris Plus G4 (sin CUDA), disco raíz 232 GB (131 libres), `/mnt/Datos` 932 GB (814 libres), swapfile 24 GB + zram 5,7 GB (3,5 usados). Consumo principal: Chrome y claude-desktop, no Jarvis/Hermes.

## A13. Dependencias y versiones
Sistema: Python 3.12.3, Node 24.22.1 (nvm), Ollama 0.40.13, git 2.43. Jarvis venv: ver §3.3. Hermes Python 3.14.7 con faster-whisper 1.2.1 y openai-whisper. OpenJarvis exige `python <3.14`; Hermes trae el suyo (3.14): no comparten entorno, correcto.
