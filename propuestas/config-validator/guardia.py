#!/usr/bin/env python3
"""guardia.py — la misma política del config-validator aplicada como BARRERA antes de una petición.

El validador de Hermes solo puede avisar (los hooks de Hermes no abortan inferencias: ver
docs/config-validator-dictamen-2.md). Este módulo demuestra la política como bloqueo real, para
el router de FABLE y para cualquier cliente que lo use: si `autorizar()` no permite, la
petición NO se construye ni se envía. Dos decisiones independientes: costo y datos sensibles.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as v  # noqa: E402


@dataclass
class Decision:
    permitir: bool
    bloqueo_costo: list[str] = field(default_factory=list)
    bloqueo_privacidad: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def autorizar(provider: str, modelo: str, *, base_url: str = "", sensible: bool, lista: dict,
              cfg: dict | None = None, hoy: date | None = None) -> Decision:
    res = v.Resultado()
    v.evaluar_ruta(res, lista, hoy or date.today(), "peticion", provider, modelo, base_url, cfg or {}, sensible, None)
    costo = [f for f in res.fallos if "PRIVACIDAD" not in f]
    priv = [f for f in res.fallos if "PRIVACIDAD" in f]
    return Decision(permitir=not res.fallos, bloqueo_costo=costo, bloqueo_privacidad=priv, avisos=res.avisos)


class PeticionBloqueada(Exception):
    pass


def inferir(cliente, provider: str, modelo: str, mensajes: list, *, sensible: bool, lista: dict,
            base_url: str = "", cfg: dict | None = None, hoy: date | None = None):
    """Única puerta de salida: el cliente HTTP solo se invoca si la guardia permite."""
    d = autorizar(provider, modelo, base_url=base_url, sensible=sensible, lista=lista, cfg=cfg, hoy=hoy)
    if not d.permitir:
        raise PeticionBloqueada("; ".join(d.bloqueo_costo + d.bloqueo_privacidad))
    return cliente.enviar(provider, modelo, mensajes)
