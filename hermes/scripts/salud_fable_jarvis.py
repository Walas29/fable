#!/usr/bin/env python3
"""B7 — chequeo de salud de FABLE como cron `no_agent` de Hermes, con aviso al buzón de Jarvis.

Se instala en ~/.hermes/scripts/ (los cron de Hermes no aceptan argumentos). Corre
~/fable/fable/salud/chequeo.py (SOLO LECTURA: no modifica nada) y decide si avisar a Walter:

  * CRÍTICO           -> avisa si el hallazgo es nuevo; si persiste, recuerda cada 6 h.
  * ATENCIÓN          -> avisa solo cuando aparece algo nuevo (no repite lo ya avisado).
  * vuelve a OK       -> avisa una vez ("todo volvió a OK").
  * error del chequeo -> se trata como CRÍTICO (con la misma antirrepetición).

"Nuevo" se mide por la huella de los hallazgos con los números normalizados (PIDs, MB, minutos
cambian cada hora y no son un problema nuevo). Estado en ~/fable/fable/salud/informes/.estado-b7.json.
Cuando avisa, guarda el informe completo en ~/fable/fable/salud/informes/ y lo menciona.
Hermes guarda el stdout de cada ejecución (una línea de resumen).

Variables para pruebas: FABLE_SALUD_DIR, FABLE_B7_BUZON, FABLE_B7_ESTADO, FABLE_B7_INFORMES.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

SALUD = Path(os.environ.get("FABLE_SALUD_DIR", Path.home() / "fable" / "fable" / "salud"))
BUZON = Path(os.environ.get("FABLE_B7_BUZON", Path.home() / ".openjarvis" / "avisos"))
INFORMES = Path(os.environ.get("FABLE_B7_INFORMES", SALUD / "informes"))
ESTADO = Path(os.environ.get("FABLE_B7_ESTADO", INFORMES / ".estado-b7.json"))
RECORDAR_CRITICO_SEG = 6 * 3600
MAX_ITEMS_VOZ = 5


def huella(items: list[tuple[str, str]]) -> str:
    norm = sorted(f"{n}|{re.sub(r'[0-9]+([.,][0-9]+)?', '#', t)}" for n, t in items)
    return hashlib.sha256("\n".join(norm).encode("utf-8")).hexdigest()


def decidir(previo: dict, estado: str, problemas: list[tuple[str, str]], ahora: float) -> tuple[bool, str, dict]:
    """Función pura: (avisar, motivo, estado_nuevo). `problemas` = hallazgos CRÍTICO/ATENCIÓN."""
    if estado == "OK":
        nuevo = {"estado": "OK", "huella": "", "ts_aviso": previo.get("ts_aviso", 0)}
        if previo.get("estado") not in (None, "OK"):
            nuevo["ts_aviso"] = ahora
            return True, "recuperado", nuevo
        return False, "ok", nuevo
    h = huella(problemas)
    if h != previo.get("huella"):
        return True, "nuevo", {"estado": estado, "huella": h, "ts_aviso": ahora}
    if estado == "CRÍTICO" and ahora - float(previo.get("ts_aviso", 0)) >= RECORDAR_CRITICO_SEG:
        return True, "recordatorio", {"estado": estado, "huella": h, "ts_aviso": ahora}
    return False, "ya-avisado", dict(previo)


def texto_aviso(estado: str, motivo: str, problemas: list[tuple[str, str]], informe: Path | None) -> str:
    if motivo == "recuperado":
        return "Salud FABLE: todo volvió a OK."
    cab = f"Salud FABLE: {estado}" + (" (sigue sin resolverse)" if motivo == "recordatorio" else "") + "."
    orden = sorted(problemas, key=lambda x: x[0] != "CRÍTICO")
    lineas = [f"- {n}: {t}" for n, t in orden[:MAX_ITEMS_VOZ]]
    if len(orden) > MAX_ITEMS_VOZ:
        lineas.append(f"- y {len(orden) - MAX_ITEMS_VOZ} más")
    if informe:
        lineas.append(f"Informe: {informe}")
    return "\n".join([cab] + lineas)


def leer_estado() -> dict:
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_estado(d: dict) -> None:
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    tmp = ESTADO.with_suffix(".tmp")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    os.replace(tmp, ESTADO)


def cargar_chequeo():
    ruta = SALUD / "chequeo.py"
    spec = importlib.util.spec_from_file_location("fable_chequeo", ruta)
    if spec is None or spec.loader is None or not ruta.is_file():
        raise FileNotFoundError(f"no encuentro {ruta}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    inicio = time.time()
    informe_md = None
    try:
        ch = cargar_chequeo()
        inf = ch.chequear()
        estado = inf.estado
        problemas = [(n, t) for n, t in inf.hallazgos if n != "OK"]
        informe_md = ch.renderizar(inf, datetime.now(), time.time() - inicio)
    except Exception as e:  # noqa: BLE001 — un fallo del chequeo también es noticia
        estado, problemas = "CRÍTICO", [("CRÍTICO", f"el chequeo de salud no pudo correr ({e.__class__.__name__})")]

    previo = leer_estado()
    avisar, motivo, nuevo = decidir(previo, estado, problemas, time.time())
    ruta_inf = None
    if avisar:
        if informe_md and motivo != "recuperado":
            try:
                INFORMES.mkdir(parents=True, exist_ok=True)
                ruta_inf = INFORMES / f"{datetime.now():%Y-%m-%d_%H%M}-b7.md"
                ruta_inf.write_text(informe_md, encoding="utf-8")
            except OSError:
                ruta_inf = None
        try:
            BUZON.mkdir(parents=True, exist_ok=True)
            (BUZON / f"{datetime.now():%Y%m%d-%H%M}-salud-fable.txt").write_text(
                texto_aviso(estado, motivo, problemas, ruta_inf) + "\n", encoding="utf-8")
        except OSError as e:
            print(f"salud-fable: no pude escribir en el buzón ({e.__class__.__name__})", file=sys.stderr)
            return 1  # sin guardar estado: se reintenta en la próxima hora
    guardar_estado(nuevo)
    print(f"salud-fable: {estado} · {len(problemas)} hallazgo(s) · aviso={'sí' if avisar else 'no'} ({motivo})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
