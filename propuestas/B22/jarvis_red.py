"""B22 (FABLE, 16 nov 2026): ¿hay internet? Prueba rápida y barata para que Jarvis, sin red, vaya directo al modelo local
en vez de esperar minutos a un Hermes que solo tiene modelos en la nube. Sin dependencias; nunca lanza excepciones."""
import os, socket, time

DESTINOS = [(h, 443) for h in os.environ.get("JARVIS_RED_HOSTS", "api.deepseek.com,openrouter.ai").split(",") if h]
_cache = {"t": 0.0, "ok": True}


def hay_internet(forzar=False, timeout=2.0, conectar=socket.create_connection, reloj=time.monotonic):
    ahora = reloj()
    vigencia = 30.0 if _cache["ok"] else 10.0
    if not forzar and ahora - _cache["t"] < vigencia:
        return _cache["ok"]
    ok = False
    for destino in DESTINOS:
        try:
            conectar(destino, timeout).close()
            ok = True
            break
        except Exception:  # noqa: BLE001 — DNS, red caída, cortafuegos: todo es «sin internet»
            continue
    _cache.update(t=ahora, ok=ok)
    return ok
