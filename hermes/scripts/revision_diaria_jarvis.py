#!/usr/bin/env python3
"""revision_diaria.py, pero avisando por el buzón de Jarvis en vez de Telegram.

El trabajo `revision-diaria` apunta a este archivo desde el 4 nov 2026.
`revision_diaria.py` no se modificó: aquí solo se envuelve.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from buzon_jarvis import envolver  # noqa: E402

envolver("revision_diaria.py", "revision-diaria")
