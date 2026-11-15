#!/usr/bin/env python3
"""B16 — conmutador del motor de Jarvis: `deepseek` (de pago, autorizado por Walter) o `gratis`.  (FABLE, 14 nov 2026)

Solo cambia ~/.hermes/config.yaml, en 3 bloques exactos. Qué hace el modo `deepseek`:
  R1  ruta del api_server: lo que pide Jarvis (alias «hermes-agent») va a deepseek-flash por DeepSeek directo.
      Los trabajos cron y `hermes chat` NO pasan por el api_server: siguen en el modelo gratuito.
  R2  respaldo: Nemotron Ultra (gratis) y después Lightning. Si DeepSeek falla o se acaba el saldo, Jarvis cae al
      mismo modelo gratuito de hoy, no a uno peor. Hermes salta la entrada idéntica al modelo en uso.
  R3  paciencia de DeepSeek: 180 s sin datos (el código de Hermes le pone 600 s por defecto).
`gratis` deshace exactamente los tres. Si un bloque no está tal cual, aborta sin escribir.

Uso:  python3 -I motor_parche.py estado|diff-deepseek|deepseek|gratis <config.yaml>
Códigos: 0 bien · 2 uso · 3 bloque no encontrado (nada cambiado) · 4 el resultado no pasa la comprobación
"""
from __future__ import annotations

import difflib
import os
import sys

HUNKS = [
    ("R2", """en 81 llamadas).
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
""", """en 81 llamadas).
  # B16 (14 nov 2026): con Jarvis en DeepSeek, el primer respaldo es el Nemotron Ultra gratuito (el motor de antes);
  # Hermes salta esta entrada cuando el modelo en uso ya es ese mismo (trabajos cron).
  - provider: openrouter
    model: nvidia/nemotron-3-ultra-550b-a55b:free
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
"""),
    ("R3", """  openrouter:
    stale_timeout_seconds: 300
""", """  openrouter:
    stale_timeout_seconds: 300
  # B16 (14 nov 2026): DeepSeek contesta en 1-3 s (banco B15); 180 s sin datos es ya un fallo. Sin esto Hermes espera 600 s.
  deepseek:
    stale_timeout_seconds: 180
"""),
    ("R1", """platforms:
  telegram:
    enabled: false
""", """platforms:
  telegram:
    enabled: false
  # B16 (14 nov 2026): MOTOR DE JARVIS. Jarvis pide el modelo «hermes-agent»; esta ruta lo manda a DeepSeek (DE PAGO,
  # autorizado por Walter, tope = saldo prepago). Cron y `hermes chat` no pasan por aquí: siguen gratis.
  # Volver a gratis:  bash ~/fable/motor.sh gratis
  api_server:
    extra:
      model_routes:
        hermes-agent:
          model: deepseek-flash
          provider: deepseek
"""),
]
RUTA = ("platforms", "api_server", "extra", "model_routes", "hermes-agent")
ESPERADO_DEEPSEEK = {"model": "deepseek-flash", "provider": "deepseek"}


def cargar_yaml(texto: str):
    try:
        import yaml
        return yaml.safe_load(texto)
    except ImportError:
        sys.path.insert(0, os.path.expanduser("~/.hermes/scripts"))
        import yaml_compat
        return yaml_compat.safe_load(texto)


def obtener(d, ruta):
    for k in ruta:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def estado(texto: str) -> str:
    """'deepseek' | 'gratis' | 'mixto' (a medias: no tocar sin revisar)."""
    puestos = sum(1 for _, _v, n in HUNKS if n in texto)
    return "deepseek" if puestos == len(HUNKS) else "gratis" if puestos == 0 else "mixto"


def cambiar(texto: str, modo: str) -> str:
    pares = [(v, n) if modo == "deepseek" else (n, v) for _, v, n in HUNKS]
    for (a, _b), (hid, _, _) in zip(pares, HUNKS):
        if texto.count(a) != 1:
            raise ValueError(f"{hid}: el bloque debe aparecer exactamente una vez y aparece {texto.count(a)}")
    for a, b in pares:
        texto = texto.replace(a, b, 1)
    return texto


def comprobar(texto: str, modo: str, original: str | None = None) -> list[str]:
    cfg, malos = cargar_yaml(texto), []
    ruta = obtener(cfg, RUTA)
    fb = [(f.get("provider"), f.get("model")) for f in cfg.get("fallback_providers") or []]
    if fb and fb[-1] == ("openrouter", "particle-ai/particle-1:free"):
        fb = fb[:-1]          # B17: respaldo independiente (otro fabricante) al final de la cadena; no afecta al motor
    if modo == "deepseek":
        if ruta != ESPERADO_DEEPSEEK:
            malos.append(f"ruta de Jarvis: {ruta!r}")
        if fb != [("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free"), ("openrouter", "nvidia/nemotron-3.5-lightning:free")]:
            malos.append(f"respaldo: {fb!r}")
        if obtener(cfg, ("providers", "deepseek", "stale_timeout_seconds")) != 180:
            malos.append("falta providers.deepseek.stale_timeout_seconds: 180")
    else:
        if ruta is not None or obtener(cfg, ("platforms", "api_server")) is not None:
            malos.append("sigue habiendo ruta de api_server")
        if fb != [("openrouter", "nvidia/nemotron-3.5-lightning:free")]:
            malos.append(f"respaldo: {fb!r}")
        if obtener(cfg, ("providers", "deepseek")) is not None:
            malos.append("sigue providers.deepseek")
    # Nunca debe cambiar: el modelo principal (cron) sigue gratis, y Telegram del gateway sigue apagado
    m = cfg.get("model", {})
    if not str(m.get("default", "")).endswith(":free") or m.get("provider") != "openrouter":
        malos.append(f"el modelo principal dejó de ser gratuito: {m.get('default')!r}")
    if obtener(cfg, ("platforms", "telegram", "enabled")) is not False:
        malos.append("platforms.telegram.enabled cambió")
    if original is not None:
        ant = cargar_yaml(original)
        for k in set(ant) | set(cfg):
            if k not in ("fallback_providers", "providers", "platforms") and ant.get(k) != cfg.get(k):
                malos.append(f"{k}: NO debía cambiar")
    return malos


def main(argv):
    if len(argv) != 3 or argv[1] not in ("estado", "diff-deepseek", "deepseek", "gratis"):
        print(__doc__); return 2
    cfg = argv[2]; texto = open(cfg, encoding="utf-8").read()
    if argv[1] == "estado":
        print(estado(texto)); return 0
    modo = "deepseek" if argv[1] in ("deepseek", "diff-deepseek") else "gratis"
    try:
        nuevo = cambiar(texto, modo)
    except ValueError as e:
        print(f"PROBLEMA: {e}. No se tocó nada.", file=sys.stderr); return 3
    if argv[1] == "diff-deepseek":
        sys.stdout.write("".join(difflib.unified_diff(texto.splitlines(True), nuevo.splitlines(True), "a/config.yaml", "b/config.yaml", n=2))); return 0
    malos = comprobar(nuevo, modo, texto)
    if malos:
        print("PROBLEMA: el resultado no pasa la comprobación:\n  " + "\n  ".join(malos), file=sys.stderr); return 4
    tmp = cfg + ".b16.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(nuevo)
    os.chmod(tmp, os.stat(cfg).st_mode & 0o777); os.replace(tmp, cfg)
    print(f"Motor de Jarvis: {modo}"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
