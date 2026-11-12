# Hermes Native Config Backup Mechanism

**Not a skill — native Hermes behavior in `hermes_cli/config_backups.py`.**

## What it does
Creates point-in-time copies of `config.yaml` in `~/.hermes/backups/config/` on every config load/write.

## Naming pattern
```
config.yaml.<reason>.<YYYYMMDD-HHMMSS>
```

## Reasons
| Reason | Trigger |
|--------|---------|
| `good` | Config parsed successfully (after merge + validation) |
| `corrupt` | YAML parse failed — snapshot of broken file |
| `pre-migrate` | Before model migration runs |
| `bak.<note>` | User-created (never touched by Hermes) |

## Retention
- Max 5 backups per reason (oldest pruned)
- Skips if byte-identical to newest for that reason
- `backups/` dir excluded from full Hermes backups

## When `good` backups are created
**Two code paths** in every session that loads config cleanly:
1. `config.py:2355` — after full merge (user + defaults + managed + env)
2. `config_effective.py:96` — after confirming parse + cache

## Relation to config-validator
- Validator runs via hook at `on_session_start`
- Backup runs **after** successful parse in the same session init
- If validator fails → session continues but config may be invalid
- If config is corrupt → `corrupt` backup created, validator not reached

## Recovery
List good backups with `ls -t ~/.hermes/backups/config/config.yaml.good.*`

Restore latest good by copying the chosen backup file to `~/.hermes/config.yaml`

## Pitfalls
- **Validator does NOT auto-fix** — only alerts via stdout (Telegram) and log
- **Backup is passive** — does not prevent invalid config from being used
- **Multiple sessions = multiple good backups** — each clean load adds one
- **Corrupt backups are your only record** of what broke the YAML