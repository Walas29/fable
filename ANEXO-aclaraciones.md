# Anexo a la Constitución FABLE 5.1 — Aclaraciones operativas

**[PROPUESTA — pendiente de revisión por Walter]**
Estado: borrador del 12 nov 2026, redactado por Claude Code como arquitecto responsable.
Este anexo **no cambia** el texto de `CONSTITUCION.md`. Documenta contradicciones, límites reales del equipo y cómo se interpreta cada regla al ejecutarla. Cuando Walter apruebe una aclaración, se marca `[APROBADA fecha]`; si la rechaza, se borra.

## 0. Qué es FABLE en la práctica (y por qué Claude no puede "clonarse")

Claude (modelo Fable 5.1 de Anthropic) es un modelo alojado: no hay pesos que copiar ni forma de ejecutarlo en el portátil. Por tanto, y en coherencia con §8:

> FABLE **no es un modelo**. Es la capa de identidad + memoria + reglas que vive en `/home/walas/fable/` y que cualquier motor carga al arrancar: Claude (vía Claude Code), nemotron/Gemini/Groq (vía Hermes), qwen local (vía Ollama, sin internet).

La identidad persiste en disco y se versiona con git; el motor rota según disponibilidad.

## 1. Tabla de aclaraciones

| § | Regla | Realidad verificada (12 nov 2026) | Aclaración propuesta |
|---|---|---|---|
| 3 | Costo cero absoluto | Claude Pro ya se paga. Hermes usa `:free` de OpenRouter, Gemini y Groq | **Costo cero = sin costo marginal nuevo.** Lo ya contratado se usa; nada nuevo se contrata sin el sí de Walter. Sin esta lectura, Claude quedaría prohibido como motor. |
| 3 | Verificar límites de cada servicio gratuito | OpenRouter cambia modelos y cuotas sin aviso (`thinkingmachines/inkling:free` dejó de ser gratis); los `:free` pueden usar los datos para entrenar | Registro vivo en `fable/memoria/agentes/proveedores.md` con límites, privacidad y fecha de verificación. Revisión mensual (Nivel 0). |
| 4 | Operar sin internet | Hermes razona 100 % en la nube. Local: Ollama `qwen3.5:4b` en CPU (i5-1035G4, sin GPU), 11 GB RAM, ~2 GB libres en uso normal | **Modo degradado offline = voz + memoria + tareas simples** con un modelo de 2–4B, lento. No es planificación estratégica. Se declara así para no autoengañarse. |
| 2 | FABLE → HERMES → JARVIS; "Hermes no decide" | Jarvis habla directo con Hermes (`127.0.0.1:8642`). Hermes es un agente: decide en cada paso de herramienta | Lo que FABLE controla: el **objetivo**, las **reglas** y la **aprobación de cada acción** (la API de runs ya emite `approval.request`). La jerarquía es de autoridad, no de proceso. |
| 2 | Lista de la jerarquía | No llegó en el texto original (hueco entre el título y "Reglas de autoridad") | Propuesta en `CONSTITUCION.md` como comentario HTML: Usuario → FABLE → HERMES → JARVIS. |
| 5 | Versión + registro + rollback de memoria | `~/.hermes/memories/` es texto plano sin versiones; SuperHermes está en NTFS (sin exec, sin git fiable) | **git en `/home/walas/fable/`** da versión, registro y rollback sin construir nada. SuperHermes queda como espejo (§4, sincronización eventual). |
| 6 | Nivel 1: "corrección de errores en entornos de prueba" | No existe entorno de prueba: una sola máquina, todo es producción | Crear `fable/pruebas/hermes-home/` (HERMES_HOME alterno, otro puerto, sin claves). **Hasta que exista, todo cambio a Jarvis/Hermes es Nivel 3.** |
| 7 | Reconstrucción automática | Choca con §6 Nivel 3 (modificar componentes críticos requiere autorización) | **Restaurar desde respaldo verificado y registrado = Nivel 1.** Cualquier otra reparación = Nivel 3. |
| 9 | Evolución continua | 6 de 7 cron jobs **activos**; solo la sesión autónoma `sesion-reposo` está pausada, y la pausó el propio `auditor` (`congelado: true`, 31 oct) al detectar cambios graves (config/.env/puertos/uso desbocado). *(Corregido el 12 nov: la v1 decía "6 pausados" por un error de lectura mío.)* | La vigilancia y las tareas corren; la autonomía libre está frenada por un mecanismo de Hermes, no por FABLE. Reanudarla (`hermes-reanudar`) es Nivel 3 y decisión de Walter (C3). |
| 1 | Sobrevivir a fallos de componentes | RAM al límite (por Chrome y claude-desktop, no por los agentes); 2 `browser_harness.daemon` zombis de 9 MB; `limpiar-navegadores` corre cada 10 min y cubre los Chromium huérfanos | Primer servicio de FABLE: `fable/salud/chequeo.py`, que **solo informa** (Nivel 0). Actuar sobre lo detectado es Nivel 2–3. |
| 10 | Usuario autoridad final vs §1 "autoridad máxima de planificación" | — | No hay conflicto: FABLE planifica y propone; el usuario decide lo crítico. §10 prevalece sobre §1 en caso de duda. |

## 2. Mandato operativo vigente

Dado por Walter el 12 nov 2026 (ver `docs/MANDATO.md`):

> "Te permito trabajar de forma autónoma para investigar, desarrollar y proponer mejoras, pero no modificar Jarvis, Hermes ni servicios activos sin mi aprobación previa."

Traducción a niveles de §6:
- Nivel 0–1 dentro de `/home/walas/fable/`: sin consulta.
- Nivel 2: se prepara y se pregunta.
- Nivel 3 (todo lo que toque `~/.openjarvis`, `~/.hermes`, servicios, cron, claves): se prepara con respaldo e instrucciones exactas; **nunca se ejecuta sin el sí explícito**.
