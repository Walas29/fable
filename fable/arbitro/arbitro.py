#!/usr/bin/env python3
"""Árbitro de FABLE: decide qué hacer con cada permiso que Hermes pide.  (Fase 3, prototipo)

Hermes emite `approval.request` cuando quiere ejecutar algo delicado. Hoy Jarvis se lo pregunta
siempre a Walter. El árbitro se pone en medio y aplica la Constitución §6:

  negar      -> límites absolutos (credenciales, código de internet, vigilancia, dinero). No se pregunta.
  preguntar  -> Nivel 2-3 o desconocido: decide Walter. Si es de riesgo, la pregunta lo advierte.
  permitir   -> Nivel 0 (solo lectura comprobada). Una sola vez ("once"), nunca "session" ni "always".

Reglas de diseño: lo desconocido se pregunta; un fallo del árbitro niega; toda decisión queda en un
registro con los secretos tapados. Sin dependencias: funciona con cualquier Python 3.9+.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
POLITICA = Path(os.environ.get("FABLE_POLITICA", AQUI / "politica.json"))
REGISTRO_DIR = Path(os.environ.get("FABLE_DECISIONES", AQUI.parent / "memoria" / "episodica" / "decisiones"))
SECRETO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|gsk_[A-Za-z0-9]{8,}|AIza[\w-]{10,}|\b\d{8,10}:AA[\w-]{10,}|"
                     r"(?i:(api[_-]?key|token|secret|password|clave)\s*[=:]\s*)\S+)")
CAMPOS = ("command", "preview", "tool", "tool_name", "action", "reason", "description")
SEPARA = re.compile(r"\s*(?:;|&&|\|\||\||\n)\s*")


@dataclass(frozen=True)
class Decision:
    accion: str          # "permitir" | "preguntar" | "negar"
    nivel: int           # nivel de la Constitución §6 (0-3); 4 = límite absoluto
    regla: str
    motivo: str

    @property
    def riesgo(self) -> bool:
        return self.accion == "preguntar" and self.nivel == 3


def cargar_politica(ruta: Path | None = None) -> dict:
    pol = json.loads(Path(ruta or POLITICA).read_text(encoding="utf-8"))
    for grupo in ("negar", "riesgo"):
        for r in pol[grupo]:
            r["_re"] = re.compile(r["patron"], re.IGNORECASE)
    pol["permitir"]["_re"] = re.compile(pol["permitir"]["prohibido_dentro"], re.IGNORECASE)
    pol["permitir"]["_ordenes"] = sorted(pol["permitir"]["ordenes"], key=len, reverse=True)
    return pol


def texto_de(evento: dict) -> str:
    return " ".join(str(evento[c]) for c in CAMPOS if evento.get(c))


def _solo_lectura(comando: str, pol: dict) -> bool:
    p = pol["permitir"]
    if not comando.strip() or p["_re"].search(comando):
        return False
    raices = [os.path.realpath(os.path.expanduser(r)) for r in p["raices_lectura"]]
    for tramo in SEPARA.split(comando.strip()):
        if not tramo:
            return False
        orden = next((o for o in p["_ordenes"] if tramo == o or tramo.startswith(o + " ")), None)
        if orden is None:
            return False
        for arg in tramo[len(orden):].split():
            if arg.startswith("-"):
                arg = arg.partition("=")[2]      # --opcion=/ruta
                if not arg:
                    continue
            if arg.startswith(".") and not arg.startswith("./"):
                return False                     # archivo oculto o '..' con carpeta de trabajo desconocida
            if "/" in arg or arg.startswith("~"):
                if ".." in arg.split("/"):
                    return False
                ruta = os.path.realpath(os.path.expanduser(arg))
                if arg.startswith(("/", "~")) and not any(ruta == r or ruta.startswith(r + os.sep) for r in raices):
                    return False
    return True


def decidir(evento: dict, pol: dict | None = None) -> Decision:
    """Función pura: mismo evento y misma política -> misma decisión."""
    pol = pol or cargar_politica()
    texto = texto_de(evento)
    for r in pol["negar"]:
        if r["_re"].search(texto):
            return Decision("negar", 4, r["id"], r["motivo"])
    for r in pol["riesgo"]:
        if r["_re"].search(texto):
            return Decision("preguntar", 3, r["id"], r["motivo"])
    comando = str(evento.get("command") or evento.get("preview") or "")
    if _solo_lectura(comando, pol):
        return Decision("permitir", 0, "solo-lectura", "solo lee; no cambia nada")
    return Decision("preguntar", 2, "desconocido", "acción no clasificada")


def tapar(texto: str) -> str:
    return SECRETO.sub(lambda m: (m.group(2) or "") + "[TAPADO]", texto)


def registrar(evento: dict, d: Decision, respuesta: str, ahora: datetime | None = None) -> None:
    ahora = ahora or datetime.now()
    REGISTRO_DIR.mkdir(parents=True, exist_ok=True)
    linea = {"cuando": ahora.isoformat(timespec="seconds"), "accion": d.accion, "nivel": d.nivel, "regla": d.regla,
             "respuesta": respuesta, "que": tapar(texto_de(evento))[:400]}
    with open(REGISTRO_DIR / f"{ahora:%Y-%m}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(linea, ensure_ascii=False) + "\n")


def envolver(preguntar_a_walter, pol: dict | None = None, registro=registrar, al_negar=None):
    """Devuelve un `pedir_permiso(evento)` compatible con hermes_runs.ejecutar().

    preguntar_a_walter(evento, decision) -> "once" o "deny" (la función que ya tiene Jarvis).
    al_negar(evento, decision): aviso opcional cuando el árbitro niega sin preguntar (Walter debe enterarse).
    """
    def pedir_permiso(evento: dict) -> str:
        try:
            d = decidir(evento, pol or cargar_politica())
            if d.accion == "negar":
                resp = "deny"
                if al_negar:
                    try:
                        al_negar(evento, d)
                    except Exception:  # noqa: BLE001 - no poder avisar no cambia la decisión
                        pass
            elif d.accion == "permitir":
                resp = "once"
            else:
                resp = "once" if preguntar_a_walter(evento, d) == "once" else "deny"
        except Exception as e:  # noqa: BLE001 - un fallo del árbitro nunca autoriza
            d, resp = Decision("negar", 4, "error-del-arbitro", f"{e.__class__.__name__}: {e}"), "deny"
        try:
            registro(evento, d, resp)
        except Exception:  # noqa: BLE001 - no poder registrar no cambia la decisión
            pass
        return resp
    return pedir_permiso


if __name__ == "__main__":
    import sys
    d = decidir({"command": " ".join(sys.argv[1:])})
    print(f"{d.accion.upper()} (nivel {d.nivel}, regla {d.regla}): {d.motivo}")
