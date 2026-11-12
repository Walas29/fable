"""Cliente del api_server local de Hermes, para que Jarvis delegue el razonamiento.

Jarvis es la interfaz (Telegram + voz); Hermes razona y ejecuta en Linux Mint.
La conexión es HTTP a 127.0.0.1 contra el gateway de Hermes, que ya está
corriendo como servicio: no se lanza ningún proceso nuevo por mensaje.

Configuración: ~/.openjarvis/hermes.env (HERMES_API_URL, HERMES_API_KEY).
"""
import os

import httpx

CONF = os.path.expanduser("~/.openjarvis/hermes.env")

# Hermes usa herramientas (terminal, archivos, web) y puede tardar.
# connect corto para detectar rápido que el gateway está caído;
# read largo para no cortarle una tarea a medias.
ESPERA = httpx.Timeout(connect=5.0, read=300.0, write=30.0, pool=5.0)

# Encabezado que Hermes expone en /v1/capabilities como session_continuity_header:
# mantiene el hilo de conversación por chat.
CABECERA_SESION = "X-Hermes-Session-Id"


def _conf():
    datos = {}
    if os.path.exists(CONF):
        for linea in open(CONF, encoding="utf-8"):
            if "=" in linea and not linea.strip().startswith("#"):
                k, v = linea.split("=", 1)
                datos[k.strip()] = v.strip().strip('"').strip("'")
    return datos


_C = _conf()
URL = _C.get("HERMES_API_URL", "http://127.0.0.1:8642/v1")
CLAVE = _C.get("HERMES_API_KEY", "")


def configurado():
    """True si hay clave; si no, Jarvis debe responder con su modelo local."""
    return bool(CLAVE)


def disponible(espera=3.0):
    """Comprueba rápido si el gateway de Hermes está escuchando."""
    if not CLAVE:
        return False
    try:
        base = URL.rsplit("/v1", 1)[0]
        return httpx.get(f"{base}/health", timeout=espera).status_code == 200
    except Exception:
        return False


def preguntar(texto, sesion="jarvis-pc"):
    """Manda *texto* a Hermes y devuelve su respuesta.

    *sesion* identifica el hilo: un id estable por chat de Telegram hace que
    Hermes recuerde el contexto entre mensajes. Lanza excepción si falla, para
    que quien llame pueda caer al modelo local.
    """
    if not CLAVE:
        raise RuntimeError(f"falta HERMES_API_KEY en {CONF}")

    r = httpx.post(
        f"{URL}/chat/completions",
        timeout=ESPERA,
        headers={
            "Authorization": f"Bearer {CLAVE}",
            "Content-Type": "application/json",
            CABECERA_SESION: sesion,
        },
        json={
            "model": "hermes-agent",
            "messages": [{"role": "user", "content": texto}],
        },
    )
    r.raise_for_status()
    datos = r.json()
    if "error" in datos:
        raise RuntimeError(str(datos["error"])[:300])
    contenido = datos["choices"][0]["message"].get("content") or ""
    contenido = contenido.strip()
    if not contenido:
        raise RuntimeError("Hermes devolvió una respuesta vacía")
    return contenido
