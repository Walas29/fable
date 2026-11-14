"""Auditoría B13 · punto 1: ¿a qué endpoints llega un auxiliar de Hermes cuando todo falla?

SIN RED y SIN CLAVES REALES. Usa el código real de Hermes (solo lectura) con una configuración que se le pasa por
variable de entorno, claves de mentira y un cliente falso que registra cada intento y lo hace fallar con un
error de pago (402), de límite (429), de conexión o de servidor (500). Así se ve la cadena completa de
reemplazos que Hermes recorrería, y si alguna llega a un modelo o proveedor de pago.

Uso interno: lo ejecuta test_auditoria.py con la venv de Hermes. Variables: CFG_ARCHIVO (JSON), ESCENARIO, TAREA.
Salida: una línea JSON {"tarea":..., "intentos": [[host, modelo], ...], "avisos": [...]}.
"""
import copy
import json
import logging
import os
import sys
import types
from urllib.parse import urlparse

FUENTE = os.path.expanduser("~/.hermes/hermes-agent")
sys.path.insert(0, FUENTE)
sys.dont_write_bytecode = True

cfg_usuario = json.load(open(os.environ["CFG_ARCHIVO"], encoding="utf-8"))
escenario = os.environ.get("ESCENARIO", "402")
tarea = os.environ.get("TAREA", "approval")

import hermes_cli.config as hc  # noqa: E402
import hermes_cli.config_defaults as cd  # noqa: E402


def fusionar(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            fusionar(base[k], v)
        else:
            base[k] = copy.deepcopy(v)
    return base


CFG = fusionar(copy.deepcopy(cd.DEFAULT_CONFIG), cfg_usuario)
hc.load_config_readonly = lambda *a, **k: CFG
hc.load_config = lambda *a, **k: CFG

import httpx  # noqa: E402
import openai  # noqa: E402

PETICION = httpx.Request("POST", "http://falso.invalid/v1/chat/completions")


def error():
    if escenario == "402":
        return openai.APIStatusError("Insufficient credits: payment required", response=httpx.Response(402, request=PETICION, json={"error": {"message": "Insufficient credits"}}), body={"error": {"message": "Insufficient credits"}})
    if escenario == "429":
        return openai.RateLimitError("rate limit exceeded", response=httpx.Response(429, request=PETICION, json={"error": {"message": "rate limit"}}), body={"error": {"message": "rate limit"}})
    if escenario == "500":
        return openai.InternalServerError("server error", response=httpx.Response(500, request=PETICION, json={"error": {"message": "boom"}}), body={"error": {"message": "boom"}})
    return openai.APIConnectionError(request=PETICION)


INTENTOS = []


class ClienteFalso:
    def __init__(self, api_key="", base_url="", **kw):
        self.api_key, self.base_url = api_key, str(base_url)
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._crear))

    def _crear(self, **kw):
        INTENTOS.append([urlparse(self.base_url).netloc or self.base_url, str(kw.get("model"))])
        raise error()

    def close(self):
        pass


for nombre in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY", "DEEPSEEK_API_KEY", "OPENROUTER_API_KEY"):
    os.environ[nombre] = "clave-de-mentira-no-real"

import agent.auxiliary_client as ac  # noqa: E402

ac._create_openai_client = lambda api_key="", base_url="", **kw: ClienteFalso(api_key, base_url)
try:
    import agent.gemini_native_adapter as gna
    gna.GeminiNativeClient = lambda api_key="", base_url="", **kw: ClienteFalso(api_key, base_url or "generativelanguage.googleapis.com")
except Exception:  # noqa: BLE001
    pass

AVISOS = []


class Captura(logging.Handler):
    def emit(self, r):
        m = r.getMessage()
        if any(x in m for x in ("PAID lane", "free_only", "refusing to guess", "falling back", "no fallback available")):
            AVISOS.append(m[:200])


logging.getLogger().addHandler(Captura())
logging.getLogger().setLevel(logging.INFO)

principal = {"provider": CFG["model"].get("provider", "openrouter"), "model": CFG["model"].get("default", ""),
             "base_url": CFG["model"].get("base_url", "https://openrouter.ai/api/v1"), "api_key": "clave-de-mentira-no-real"}
try:
    ac.call_llm(tarea, messages=[{"role": "user", "content": "hola"}], main_runtime=principal, max_tokens=8, timeout=5)
    resultado = "respondió"
except Exception as e:  # noqa: BLE001
    resultado = f"falló: {e.__class__.__name__}"
    if os.environ.get("DEPURAR"):
        import traceback
        print("TRAZA:", "".join(traceback.format_exception(e))[-1800:], file=sys.stderr)
print(json.dumps({"tarea": tarea, "escenario": escenario, "resultado": resultado, "intentos": INTENTOS, "avisos": AVISOS}))
