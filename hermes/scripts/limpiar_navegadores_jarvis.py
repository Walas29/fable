#!/usr/bin/env python3
"""limpiar_navegadores.py, avisando por el buzón de Jarvis.

El trabajo `limpiar-navegadores` apunta a este archivo. Como el limpiador solo
imprime cuando ha matado algo, el buzón solo recibe aviso cuando de verdad hubo
huérfanos — que es justo cuando Walter quiere enterarse, porque significa que una
tarea de navegador falló antes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from buzon_jarvis import envolver  # noqa: E402

envolver("limpiar_navegadores.py", "limpiar-navegadores")
