#!/usr/bin/env python3
"""Vigila que las correcciones instaladas sigan puestas (auditoría 16 nov 2026, R3).  SOLO LECTURA.

Una actualización de Hermes (`hermes update`) o de Jarvis puede pisar archivos y deshacer en silencio una corrección.
Cada entrada dice qué comprobar y cómo reponerla. B19 y B20 ya los vigila chequear_seguridad.
  python3 parches.py      imprime lo que falta (vacío = todo puesto)
"""
import glob, json, re, sys
from pathlib import Path

HOME = Path.home()
HERMES, JARVIS = HOME / ".hermes", HOME / ".openjarvis"
DROPINS = HOME / ".config/systemd/user/hermes-gateway.service.d"
REPONER = {
    "E1 encierro de Hermes": "bash ~/fable/encierro.sh",
    "E2 pantalla propia": "bash ~/fable/pantalla.sh propia",
    "E5 subagentes gratis": "bash ~/fable/subagentes.sh economico",
    "E6 visión de Hermes": "bash ~/fable/vision.sh activar",
    "B22 modo sin internet": "bash ~/fable/modo-sin-red.sh",
    "B23 audio de Chrome": "python3 ~/fable/propuestas/B23/aplicar_audio.py aplicar (y reabrir Jarvis)",
    "B24 voz de Hermes": "bash ~/fable/voz-hermes.sh actualizar",
    "parche E1 del vigilante": "python3 -I ~/fable/propuestas/B21/auditor_crontab.py aplicar ~/.hermes/scripts/auditor.py",
}


def _leer(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _version_edge_hermes(home: Path) -> str | None:
    """edge-tts del entorno que usa Hermes: lo dice installs/*/facts.json (packages.venv.environment); si no, /proc/<pid>/maps
    del gateway (no legible dentro del encierro E1). None si no se puede saber."""
    env = None
    for f in sorted(glob.glob(str(home / ".hermes/installs/*/facts.json"))):
        try:
            env = json.loads(_leer(Path(f)) or "{}")["packages"]["venv"]["environment"]
            break
        except (KeyError, ValueError, TypeError):
            continue
    if not env:
        try:
            pid = json.loads(_leer(home / ".hermes/gateway_state.json") or "{}").get("pid")
            env = re.search(r"(/\S+/environments/[^/]+/venv)", _leer(Path(f"/proc/{pid}/maps"))).group(1)
        except (AttributeError, ValueError, TypeError):
            return None
    d = glob.glob(f"{env}/lib/python3*/site-packages/edge_tts-*.dist-info")
    return d[0].rsplit("edge_tts-", 1)[1].removesuffix(".dist-info") if d else None


def revisar(home: Path = HOME, version_edge=None) -> list[str]:
    hermes, jarvis = home / ".hermes", home / ".openjarvis"
    dropins = home / ".config/systemd/user/hermes-gateway.service.d"
    cfg, voz = _leer(hermes / "config.yaml"), _leer(jarvis / "jarvis_voz.py")
    falta = []
    if not (dropins / "b21-encierro.conf").is_file(): falta.append("E1 encierro de Hermes")
    if not (dropins / "zz-pantalla-propia.conf").is_file(): falta.append("E2 pantalla propia")
    if "# >>> E5 inicio" not in cfg: falta.append("E5 subagentes gratis")
    if "# >>> E6 inicio" not in cfg: falta.append("E6 visión de Hermes")
    if "import jarvis_red  # B22" not in voz: falta.append("B22 modo sin internet")
    if "_devolver_por_nombre" not in voz: falta.append("B23 audio de Chrome")
    v = (version_edge or _version_edge_hermes)(home)
    if v is not None and v == "7.2.7": falta.append("B24 voz de Hermes")
    if "FABLE E1: crontab ilegible" not in _leer(hermes / "scripts/auditor.py"): falta.append("parche E1 del vigilante")
    return falta


if __name__ == "__main__":
    f = revisar()
    for x in f:
        print(f"FALTA {x} → {REPONER[x]}")
    sys.exit(1 if f else 0)
