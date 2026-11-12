#!/usr/bin/env python3
"""auditor.py, pero avisando por el buzón de Jarvis en vez de Telegram.

El trabajo `auditor` apunta a este archivo desde el 4 nov 2026. `auditor.py` no
se modificó: aquí solo se envuelve. Como el auditor calla cuando no hay nada
nuevo, el buzón solo recibe aviso cuando de verdad hay algo que contar.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from buzon_jarvis import envolver  # noqa: E402

envolver("auditor.py", "auditor")
