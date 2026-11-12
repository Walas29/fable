---
name: config-validator
description: "Valida configuración crítica al inicio de sesión: modelos :free, approvals smart, skills guard. Solo alerta en fallos."
tags: [config, validation, startup, security, free-models]
---
# Config Validator

Valida configuración crítica de Hermes al inicio de cada sesión. Ejecuta 6 checks y solo notifica si algo falla. **No auto-corrije** — solo alerta por stdout (llega a Telegram) y log.

## Checks
| Check | Clave YAML | Esperado |
|-------|------------|----------|
| Modelo principal | `model.default` | Termina en `:free` |
| Fallback providers | `fallback_providers[*].model` | Terminan en `:free` |
| Auxiliares (si activos) | `auxiliary.*.model` | Terminan en `:free` |
| Approvals mode | `approvals.mode` | `smart` |
| Approvals timeout | `approvals.timeout` | `1800` |
| Skills guard | `skills.guard_agent_created` | `true` |

## Hook de activación
Añadir a `config.yaml`:
```yaml
hooks:
  on_session_start:
    - matcher: "config-validator"
      command: "~/.hermes/skills/config-validator/validate.py"
      timeout: 10
```

## Native backup mechanism (context)
Hermes **also** creates `config.yaml.good.<timestamp>` backups on every successful config load (native code, not this skill). See `references/config-backup-mechanism.md`.

**Key points for debugging:**
- Validator runs first (hook), backup runs after successful parse
- If validator alerts but session continues → a `good` backup may still be made with the invalid config
- If config is corrupt → `corrupt` backup captured, validator never runs
- Use `ls -t ~/.hermes/backups/config/config.yaml.good.*` to find last known good