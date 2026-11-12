#!/usr/bin/env python3
"""Pruebas del router de FABLE con motores simulados (no llama a ningún proveedor real).

Ejecutar: python3 -I fable/router/test_router.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import router  # noqa: E402


def motor(nombre, **kw):
    base = {"nombre": nombre, "tipo": "openai", "url": "https://ejemplo.invalid", "modelo": "m",
            "verificado": True, "requiere_internet": False}
    base.update(kw)
    return base


class TestCascada(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        router.CUOTAS = Path(self.tmp.name) / "cuotas.json"
        self.llamadas: list[str] = []

    def tearDown(self):
        self.tmp.cleanup()

    def llamador_que_falla(self, nombres_que_fallan):
        def _ll(m, system, pregunta):
            self.llamadas.append(m["nombre"])
            if m["nombre"] in nombres_que_fallan:
                raise ConnectionError("simulado")
            return f"respuesta de {m['nombre']}"
        return _ll

    def test_cae_al_siguiente_si_el_primero_falla(self):
        motores = [motor("a"), motor("b"), motor("c")]
        r = router.responder("hola", system="S", motores=motores, llamador=self.llamador_que_falla({"a"}))
        self.assertEqual(r.motor, "b")
        self.assertEqual(self.llamadas, ["a", "b"])
        self.assertIn("a: falló", r.intentos[0])

    def test_nunca_llama_a_un_motor_no_verificado(self):
        motores = [motor("nube", verificado=False), motor("local")]
        r = router.responder("hola", system="S", motores=motores, llamador=self.llamador_que_falla(set()))
        self.assertEqual(r.motor, "local")
        self.assertNotIn("nube", self.llamadas)
        self.assertIn("no verificado", r.intentos[0])

    def test_salta_desactivado_y_sin_clave(self):
        motores = [motor("cli", activo=False), motor("conclave", clave_env="CLAVE_INEXISTENTE_XYZ"), motor("local")]
        os.environ.pop("CLAVE_INEXISTENTE_XYZ", None)
        r = router.responder("hola", system="S", motores=motores, llamador=self.llamador_que_falla(set()))
        self.assertEqual(r.motor, "local")
        self.assertEqual(self.llamadas, ["local"])

    def test_sin_internet_solo_queda_el_local(self):
        motores = [motor("nube", requiere_internet=True), motor("local")]
        with mock.patch.object(router, "hay_internet", return_value=False):
            r = router.responder("hola", system="S", motores=motores, llamador=self.llamador_que_falla(set()))
        self.assertEqual(r.motor, "local")
        self.assertIn("sin internet", r.intentos[0])

    def test_respeta_cuota_diaria(self):
        motores = [motor("limitado", limite_dia=2), motor("local")]
        ll = self.llamador_que_falla(set())
        for _ in range(2):
            self.assertEqual(router.responder("x", system="S", motores=motores, llamador=ll).motor, "limitado")
        r = router.responder("x", system="S", motores=motores, llamador=ll)
        self.assertEqual(r.motor, "local")
        self.assertIn("cuota diaria agotada", r.intentos[0])

    def test_todos_fallan_da_error_claro(self):
        motores = [motor("a"), motor("b")]
        with self.assertRaises(RuntimeError) as cm:
            router.responder("x", system="S", motores=motores, llamador=self.llamador_que_falla({"a", "b"}))
        self.assertIn("Ningún motor disponible", str(cm.exception))

    def test_consulta_sensible_salta_motores_que_entrenan(self):
        motores = [motor("gemini", solo_no_sensible=True), motor("local")]
        ll = self.llamador_que_falla(set())
        self.assertEqual(router.responder("x", system="S", motores=motores, llamador=ll).motor, "gemini")
        r = router.responder("x", system="S", motores=motores, llamador=ll, sensible=True)
        self.assertEqual(r.motor, "local")
        self.assertIn("sensible", r.intentos[0])

    def test_config_real_local_primero_y_openrouter_reservado(self):
        motores, orden = router.cargar_config()
        self.assertEqual(orden[0], "ollama-local", "local-first (§4): Ollama va primero")
        por_nombre = {m["nombre"]: m for m in motores}
        self.assertIs(por_nombre["openrouter-free"].get("activo"), False, "la cuota de OpenRouter es de Hermes")
        self.assertTrue(por_nombre["gemini-free"].get("solo_no_sensible"), "Gemini gratis solo para no sensible")
        self.assertFalse(por_nombre["groq-free"].get("verificado"), "Groq condicionado hasta que Walter lea límites y active ZDR")

    def test_config_real_es_valida_y_termina_en_ollama(self):
        motores, orden = router.cargar_config()
        self.assertIn("ollama-local", orden, "el motor local debe estar en la cascada")
        for m in motores:
            self.assertIn("tipo", m)
            self.assertNotIn("clave", m, "modelos.json no debe contener claves")
            for k, v in m.items():
                if isinstance(v, str):
                    self.assertNotRegex(v, r"(sk-or-|sk-ant-|gsk_|AIza)", f"posible clave en {m['nombre']}.{k}")

    def test_identidad_se_antepone(self):
        txt = router.identidad()
        self.assertIn("FABLE", txt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
