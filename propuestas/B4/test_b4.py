#!/usr/bin/env python3
"""Pruebas de B4 con archivos .env de mentira (nunca lee los reales).
Ejecutar con el Python de Jarvis (tiene httpx): ~/.openjarvis/src/.venv/bin/python test_b4.py"""
import importlib, os, sys, tempfile, unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def cargar(jarvis_env, hermes_env):
    d = tempfile.mkdtemp()
    home = Path(d); (home / ".openjarvis").mkdir(); (home / "h").mkdir()
    if jarvis_env is not None:
        (home / ".openjarvis" / "hermes.env").write_text(jarvis_env)
    if hermes_env is not None:
        (home / "h" / ".env").write_text(hermes_env)
    os.environ["HOME"] = str(home); os.environ["HERMES_HOME"] = str(home / "h")
    sys.modules.pop("hermes_cliente", None)
    return importlib.import_module("hermes_cliente")


class TestB4(unittest.TestCase):
    def test_clave_propia_tiene_prioridad(self):
        m = cargar("HERMES_API_URL=http://x/v1\nHERMES_API_KEY" "=de-jarvis\n", "API_SERVER_KEY" "=de-hermes\n")
        self.assertEqual((m.CLAVE, m.URL), ("de-jarvis", "http://x/v1"))

    def test_sin_clave_propia_usa_la_de_hermes(self):
        m = cargar("HERMES_API_URL=http://x/v1\n", "OTRA=1\nAPI_SERVER_KEY" "='de-hermes'\n")
        self.assertEqual(m.CLAVE, "de-hermes")

    def test_sin_hermes_env_de_jarvis(self):
        m = cargar(None, "API_SERVER_KEY" "=de-hermes\n")
        self.assertEqual((m.CLAVE, m.URL), ("de-hermes", "http://127.0.0.1:8642/v1"))

    def test_sin_ninguna_clave_da_error_claro(self):
        m = cargar("HERMES_API_URL=http://x/v1\n", "OTRA=1\n")
        self.assertEqual(m.CLAVE, "")
        fn = next(getattr(m, n) for n in dir(m) if callable(getattr(m, n)) and "falta HERMES_API_KEY" in (getattr(getattr(m, n), "__code__", None) and str(getattr(m, n).__code__.co_consts) or ""))
        with self.assertRaises(RuntimeError):
            fn("hola")


if __name__ == "__main__":
    unittest.main()
