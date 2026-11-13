---
name: config-validator
description: "Hook de inicio de sesión (v2, FABLE): valida costo cero y privacidad de TODAS las rutas de inferencia contra lista-blanca.json. Solo informa; no corrige."
tags: [config, validation, startup, security, free-models, privacy]
---
# Config Validator v2 (FABLE, instalado por B10)

Se ejecuta como hook `on_session_start` en cada sesión de Hermes. **No corrige nada**: informa.

## Qué valida
- Cada ruta que envía datos a un modelo: `model.*`, `fallback_providers`, `auxiliary.*`, `delegation`,
  `cron`, `stt`, `tts`, `memory`, `moa`, `providers.*` (y cualquier `model`/`provider` en sitio no previsto).
- Cada proveedor + modelo debe estar en `lista-blanca.json` con evidencia fechada.
  - **COSTO**: proveedor de pago, no listado o con evidencia vencida → FALLO.
  - **PRIVACIDAD**: proveedor que entrena con los datos en una ruta sensible → FALLO;
    política desconocida y no confirmada en la cuenta → AVISO.
- Políticas: `approvals.mode: smart`, `approvals.timeout: 1800`, `skills.guard_agent_created: true`,
  `hooks_auto_accept: false`.

## Cómo avisa (comprobado en el código de Hermes)
- Hermes solo acepta stdout JSON: con FALLO o error devuelve `{"context": "[config-validator] ..."}`,
  que llega al modelo de la sesión. El texto plano se descarta. **No llega a Telegram.**
- Buzón de Jarvis (`~/.openjarvis/avisos/`): Jarvis lo lee en voz alta y lo manda por Telegram.
  Antirrepetición: solo si el aviso cambió o pasaron 24 h (`~/.hermes/logs/config-validator.estado.json`).
- Log: `~/.hermes/logs/config-validator.log`.

## Códigos de salida
0 = sin fallos (puede haber AVISOS) · 1 = FALLOS de política · 2 = error de entorno (YAML inválido,
archivo ausente, dependencia faltante).

## Si avisa
No cambies la configuración por tu cuenta: informa a Walter. Los cambios de proveedor son Nivel 3.
Para comprobar a mano sin escribir log ni buzón:
`~/.hermes/skills/config-validator/validate.py --sin-log --sin-buzon`

## Native backup mechanism (context)
Hermes **also** creates `config.yaml.good.<timestamp>` backups on every successful config load (native
code, not this skill). See `references/config-backup-mechanism.md`.
- Validator runs first (hook), backup runs after successful parse.
- If config is corrupt → `corrupt` backup captured, validator never runs.
- Use `ls -t ~/.hermes/backups/config/config.yaml.good.*` to find last known good config.
