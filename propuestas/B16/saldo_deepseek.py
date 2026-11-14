#!/usr/bin/env python3
"""Saldo real de la cuenta de DeepSeek (GET /user/balance, documentado). No gasta. La clave se lee de ~/.hermes/.env
por su nombre y NUNCA se imprime. Salida: una línea JSON {"ok":bool,"disponible":bool,"usd":float|null,"error":str|null}."""
import json, os, sys, urllib.request
from pathlib import Path

ENV = Path(os.environ.get("SALDO_ENV", Path.home() / ".hermes" / ".env"))
URL = os.environ.get("SALDO_URL", "https://api.deepseek.com/user/balance")


def consultar(timeout: float = 8.0) -> dict:
    clave = None
    try:
        for l in ENV.read_text(encoding="utf-8").splitlines():
            if l.startswith("DEEPSEEK_API_KEY="):
                clave = l.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    if not clave:
        return {"ok": False, "disponible": False, "usd": None, "error": "falta DEEPSEEK_API_KEY en .env"}
    try:
        req = urllib.request.Request(URL, headers={"Authorization": f"Bearer {clave}", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
        usd = next((float(b["total_balance"]) for b in d.get("balance_infos", []) if b.get("currency") == "USD"), None)
        return {"ok": True, "disponible": bool(d.get("is_available")), "usd": usd, "error": None,
                "monedas": [b.get("currency") for b in d.get("balance_infos", [])]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "disponible": False, "usd": None, "error": f"{type(e).__name__}: {str(e).replace(clave, '[CLAVE]')[:100]}"}


if __name__ == "__main__":
    print(json.dumps(consultar(), ensure_ascii=False))
