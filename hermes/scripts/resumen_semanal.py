#!/usr/bin/env python3
"""Datos para la autoevaluación semanal: métricas de los últimos 7 días y la cadena de modelos actual."""
import json
import os
from pathlib import Path

try:  # B11 (FABLE, 13 nov 2026): el Python de Hermes no trae PyYAML; yaml_compat busca un cargador
    import yaml
except ModuleNotFoundError:
    import yaml_compat as yaml

HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
HISTORY = HOME / "cron" / "revision_diaria.jsonl"

cfg = yaml.safe_load((HOME / "config.yaml").read_text()) or {}
model = cfg.get("model") or {}
print("CADENA DE MODELOS ACTUAL:")
print(f"- cerebro: {model.get('provider')} / {model.get('default')}")
for i, fb in enumerate(cfg.get("fallback_providers") or [], 1):
    print(f"- respaldo {i}: {fb.get('provider')} / {fb.get('model')}")
print("\nMÉTRICAS DIARIAS (últimos 7 días):")
lines = HISTORY.read_text().splitlines()[-7:] if HISTORY.exists() else []
print("\n".join(lines) if lines else "(sin datos todavía)")
