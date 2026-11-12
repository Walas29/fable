#!/usr/bin/env python3
"""Buzón de Jarvis: la vía por la que un trabajo de cron le avisa a Walter.

Hermes dejó Telegram el 3 de noviembre de 2026 (`platforms.telegram.enabled: false`),
así que `--deliver telegram` ya no entrega nada. El canal que sí llega es Jarvis:
un `.txt` en ~/.openjarvis/avisos/ que Jarvis vigila, lee en voz alta y manda al
celular.

`envolver()` corre un script existente SIN MODIFICARLO, reimprime su salida tal
cual (para que Hermes siga registrando lo mismo que antes) y, solo si produjo
algo, la deja en el buzón. Si el script falla, el fallo sube como antes y NO se
escribe aviso: el auditor corre cada 10 minutos y un fallo persistente llenaría
el buzón de copias del mismo error.
"""
import contextlib
import datetime as dt
import io
import os
import runpy
import sys
from pathlib import Path

AVISOS = Path.home() / ".openjarvis" / "avisos"


def dejar_aviso(nombre, texto):
    """Escribe un aviso en el buzón. Devuelve la ruta, o None si no había nada."""
    texto = (texto or "").strip()
    if not texto:
        return None
    AVISOS.mkdir(parents=True, exist_ok=True)
    destino = AVISOS / f"{dt.datetime.now():%Y%m%d-%H%M}-{nombre}.txt"
    destino.write_text(texto + "\n", encoding="utf-8")
    return destino


def envolver(script, nombre):
    """Corre ~/.hermes/scripts/<script> y manda su salida al buzón de Jarvis."""
    ruta = Path(__file__).resolve().parent / script
    capturado = io.StringIO()
    try:
        with contextlib.redirect_stdout(capturado):
            runpy.run_path(str(ruta), run_name="__main__")
    except SystemExit as e:              # el script original terminó por su cuenta
        if e.code not in (0, None):
            sys.stdout.write(capturado.getvalue())
            raise
    salida = capturado.getvalue()
    sys.stdout.write(salida)             # Hermes registra exactamente lo de siempre
    dejar_aviso(nombre, salida)
