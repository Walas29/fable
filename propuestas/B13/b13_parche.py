#!/usr/bin/env python3
"""B13 — parche de configuración del motor de IA de Hermes.  (FABLE, 13 nov 2026)  PROPUESTA: NO APLICADO.

Fuente única de los cambios. Lo usan b13.sh (instalar/revertir), test_b13.py (pruebas) y la generación de
B13.diff. Cada cambio reemplaza un BLOQUE DE TEXTO EXACTO que debe aparecer exactamente una vez; si no, aborta
sin escribir nada (mismo criterio que B9).

Uso:
  python3 -I b13_parche.py --diff    <config.yaml>                 # diff unificado, no escribe nada
  python3 -I b13_parche.py --aplicar <config.yaml> [--salida X]    # escribe en el mismo archivo o en X
  python3 -I b13_parche.py --comprobar <config.yaml>               # ¿el YAML tiene los valores de B13?
Códigos: 0 bien · 2 uso · 3 un bloque no está tal cual (no se tocó nada) · 4 el resultado no pasa la comprobación
"""
from __future__ import annotations

import difflib
import os
import sys

# (id, título, texto viejo exacto, texto nuevo)
HUNKS: list[tuple[str, str, str, str]] = [
    ("H1", "orden del respaldo: Groq fuera de la cadena del agente principal",
     """fallback_providers:
  # B9 (13 nov 2026): Gemini retirado — su nivel gratis entrena con los datos (términos oficiales).
  # Orden por privacidad: Groq (Services Agreement §4.2: no entrena) primero, OpenRouter después.
  - provider: custom:groq
    model: qwen/qwen3.8-27b
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
""",
     """fallback_providers:
  # B9 (13 nov 2026): Gemini retirado — su nivel gratis entrena con los datos (términos oficiales).
  # B13 (13 nov 2026): Groq sale de esta cadena. Su plan Free admite 7.000 tokens/min de entrada y Hermes
  # envía 21.000-230.000 por llamada: HTTP 413 medido el 13 nov a las 11:11, nunca puede contestar al agente.
  # Sigue en `auxiliary` (tareas pequeñas). Respaldo único: Nemotron Lightning (gratis, mediana 9,6 s medida en 81 llamadas).
  - provider: openrouter
    model: nvidia/nemotron-3.5-lightning:free
"""),

    ("H2", "paciencia ante un flujo mudo de OpenRouter: 600 s -> 300 s",
     """providers:
  groq:
    api: https://api.groq.com/openai/v1
    key_env: GROQ_API_KEY
    default_model: qwen/qwen3.8-27b
""",
     """providers:
  groq:
    api: https://api.groq.com/openai/v1
    key_env: GROQ_API_KEY
    default_model: qwen/qwen3.8-27b
  # B13 (13 nov 2026): sin este ajuste Hermes espera 600 s sin recibir datos antes de dar por colgada una
  # llamada a nemotron-3-ultra (mínimo fijo del código) y reintenta api_max_retries veces: el 13 nov, 18:34-19:05,
  # una sola llamada costó 31 min (3 intentos de ~10 min). Un valor explícito aquí tiene prioridad sobre ese
  # mínimo y también fija el tiempo de lectura del flujo. 300 s es el escalón que el propio Hermes usa para
  # contextos de más de 100.000 tokens. Medido: 17 de 1.731 llamadas duraron más de 240 s (10 de ellas entre 247 y
  # 262 s, que 240 s habría arriesgado cortar) y solo 7 más de 300 s. Cuenta el silencio, no el tiempo total.
  openrouter:
    stale_timeout_seconds: 300
"""),

    ("H3", "compresión: tope absoluto de contexto y sin recortes sin resumir",
     """
  threshold: 0.50
""",
     """
  threshold: 0.50

  # B13 (13 nov 2026): tope absoluto. Con ventana de 1.000.000 de tokens el umbral de 0,50 equivale a 500.000
  # y nunca actúa: la sesión de Jarvis llegó a 265.000 tokens por llamada (media medida 134.000). Se comprime
  # al menor entre el porcentaje y este número. Primera etapa conservadora; bajar a 150.000 solo tras medir
  # cuánto tarda el resumen con el modelo gratuito.
  threshold_tokens: 200000
  # Si el resumen falla (error, sin datos, tiempo agotado), NO recortar el historial con un marcador «resumen no
  # disponible» (así se descartaron 507 de 583 mensajes de Jarvis el 13 nov, 11:11): dejar la sesión como está.
  # Los mensajes compactados sí quedan en la base de datos (marcados, con su texto, buscables), pero ya no estarían en el
  # contexto vivo. Coste: si el resumen falla, la sesión no se compacta hasta /compress o /new.
  abort_on_summary_failure: true
"""),

    ("H4", "reintentos antes de pasar al respaldo: 3 -> 2",
     """
  max_turns: 500
""",
     """
  max_turns: 500

  # B13 (13 nov 2026): intentos sobre el mismo proveedor antes de pasar al respaldo (por defecto 3). Con la
  # paciencia de 300 s (H2) el peor caso pasa de 30 min a 10 min. Con 1 serían 5 min, pero un solo corte de red
  # conmutaría ya.
  api_max_retries: 2
"""),

    ("H5", "auxiliares: garantía de costo cero y paciencia del resumen de compresión",
     """auxiliary:
  approval:
    provider: custom:groq
    model: qwen/qwen3.8-27b
""",
     """auxiliary:
  # B13 (13 nov 2026): garantía de costo cero para los auxiliares. En esta versión de Hermes el reemplazo por defecto ya
  # es un modelo :free, pero la documentación de Hermes aún dice «de pago» y el 15 oct 2026 se intentó una vía de pago
  # (`anthropic/claude-3.5-sonnet`; falló con 404, sin cargo). Con free_only solo se admiten modelos :free, también
  # tras una actualización de Hermes. Las demás cadenas automáticas (DeepSeek, Gemini, Nous) están cerradas mientras
  # model.provider sea explícito (hoy «openrouter»); el validador v2.3 da FALLO si pasa a «auto» o queda vacío.
  free_only: true
  openrouter_model: "nvidia/nemotron-3-ultra-550b-a55b:free"
  # El resumen de compresión hereda el modelo principal (razonador) y con 200 mil tokens de entrada puede tardar más
  # que los 60 s sin datos y 120 s totales por defecto. El resumen puede llegar a 10.000 tokens de salida y Nemotron
  # genera 20-51 tokens/s [medido] = 200-500 s: por eso 600 s totales (el mismo techo que usa Hermes para comprimir).
  compression:
    timeout: 600
    no_progress_timeout: 180
  approval:
    provider: custom:groq
    model: qwen/qwen3.8-27b
"""),
]

# Valores que debe tener el YAML tras el parche: (ruta, valor esperado)
ESPERADO = [   # (ruta, valor esperado, bloque que lo produce)
    (("providers", "openrouter", "stale_timeout_seconds"), 300, "H2"),
    (("agent", "api_max_retries"), 2, "H4"),
    (("compression", "threshold_tokens"), 200000, "H3"),
    (("compression", "abort_on_summary_failure"), True, "H3"),
    (("auxiliary", "free_only"), True, "H5"),
    (("auxiliary", "openrouter_model"), "nvidia/nemotron-3-ultra-550b-a55b:free", "H5"),
    (("auxiliary", "compression", "timeout"), 600, "H5"),
    (("auxiliary", "compression", "no_progress_timeout"), 180, "H5"),
    (("fallback_providers",), [{"provider": "openrouter", "model": "nvidia/nemotron-3.5-lightning:free"}], "H1"),
]
# Lo que NO debe cambiar (se compara con el YAML original)
INTACTO = [
    ("model",), ("telegram",), ("tts",), ("mcp_servers",), ("platforms",), ("hooks",), ("delegation",),
    ("auxiliary", "approval"), ("auxiliary", "title_generation"), ("auxiliary", "mcp"),
    ("providers", "groq"), ("compression", "enabled"), ("compression", "threshold"), ("compression", "target_ratio"),
    ("agent", "max_turns"), ("agent", "reasoning_effort"),
]


def cargar_yaml(texto: str):
    try:
        import yaml
        return yaml.safe_load(texto)
    except ImportError:  # Python base de Hermes: sin PyYAML
        sys.path.insert(0, os.path.expanduser("~/.hermes/scripts"))
        import yaml_compat
        return yaml_compat.safe_load(texto)


def seleccion() -> list[str]:
    """Bloques a aplicar. Por defecto los 5. B13_OMITIR=H3 → etapa 1 (sin compresión). B13_SOLO=H3 → etapa 2 (solo H3)."""
    ids = [h[0] for h in HUNKS]
    solo = [x for x in os.environ.get("B13_SOLO", "").replace(",", " ").split() if x]
    omitir = [x for x in os.environ.get("B13_OMITIR", "").replace(",", " ").split() if x]
    desconocidos = [x for x in solo + omitir if x not in ids]
    if desconocidos:
        raise ValueError(f"bloque(s) desconocido(s): {desconocidos}")
    return [i for i in ids if (not solo or i in solo) and i not in omitir]


def parchear(texto: str) -> str:
    """Devuelve el texto con los cambios seleccionados. Lanza ValueError si algún bloque no está exactamente una vez."""
    sel = seleccion()
    hunks = [h for h in HUNKS if h[0] in sel]
    for hid, _titulo, viejo, _nuevo in hunks:
        n = texto.count(viejo)
        if n != 1:
            raise ValueError(f"{hid}: el bloque debe aparecer exactamente una vez y aparece {n}")
    for _hid, _titulo, viejo, nuevo in hunks:
        texto = texto.replace(viejo, nuevo, 1)
    return texto


def obtener(d, ruta):
    for k in ruta:
        if not isinstance(d, dict) or k not in d:
            return KeyError
        d = d[k]
    return d


def comprobar(texto: str, original: str | None = None) -> list[str]:
    """Lista de problemas (vacía = bien)."""
    cfg = cargar_yaml(texto)
    malos = []
    sel = seleccion()
    for ruta, esperado, hid in ESPERADO:
        if hid not in sel:
            continue
        got = obtener(cfg, ruta)
        if got != esperado:
            malos.append(f"{'.'.join(ruta)}: esperaba {esperado!r}, hay {got!r}")
    if original is not None:
        ant = cargar_yaml(original)
        for ruta in INTACTO:
            if obtener(cfg, ruta) != obtener(ant, ruta):
                malos.append(f"{'.'.join(ruta)}: NO debía cambiar")
    return malos


def diff(texto: str, etiqueta: str = "config.yaml") -> str:
    nuevo = parchear(texto)
    return "".join(difflib.unified_diff(texto.splitlines(True), nuevo.splitlines(True),
                                        f"a/{etiqueta}", f"b/{etiqueta}", n=3))


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("--diff", "--aplicar", "--comprobar"):
        print(__doc__)
        return 2
    cfg = argv[2]
    texto = open(cfg, encoding="utf-8").read()
    if argv[1] == "--comprobar":
        malos = comprobar(texto)
        print("\n".join(malos) if malos else "OK: el YAML tiene los valores de B13")
        return 4 if malos else 0
    try:
        if argv[1] == "--diff":
            sys.stdout.write(diff(texto))
            return 0
        nuevo = parchear(texto)
    except ValueError as e:
        print(f"PROBLEMA: {e}. No se tocó nada.", file=sys.stderr)
        return 3
    malos = comprobar(nuevo, texto)
    if malos:
        print("PROBLEMA: el resultado no pasa la comprobación:\n  " + "\n  ".join(malos), file=sys.stderr)
        return 4
    destino = argv[argv.index("--salida") + 1] if "--salida" in argv else cfg
    tmp = destino + ".b13.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(nuevo)
    os.chmod(tmp, os.stat(cfg).st_mode & 0o777)
    os.replace(tmp, destino)
    print(f"Aplicado a {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
