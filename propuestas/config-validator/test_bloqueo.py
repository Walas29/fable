#!/usr/bin/env python3
"""Pruebas NEGATIVAS de bloqueo: un proveedor desconocido, de pago, no verificado o que entrena con
datos sensibles NO recibe ninguna petición. Costo y privacidad se prueban por separado.
Sin red: el cliente es un doble que registra si fue llamado.
Ejecutar: python3 -I propuestas/config-validator/test_bloqueo.py
"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import guardia as g  # noqa: E402

LISTA = json.loads((AQUI / "lista-blanca.json").read_text())
HOY = date(2026, 11, 13)


class ClienteFalso:
    def __init__(self): self.llamadas = []
    def enviar(self, provider, modelo, mensajes):
        self.llamadas.append((provider, modelo)); return "respuesta"


def intento(provider, modelo, *, sensible, lista=LISTA, base_url="", cfg=None):
    c = ClienteFalso()
    try:
        g.inferir(c, provider, modelo, [{"role": "user", "content": "hola"}], sensible=sensible, lista=lista, base_url=base_url, cfg=cfg, hoy=HOY)
        return c.llamadas, None
    except g.PeticionBloqueada as e:
        return c.llamadas, str(e)


class TestBloqueoPorCosto(unittest.TestCase):
    def test_proveedor_desconocido_no_recibe_peticion(self):
        llamadas, err = intento("misterio", "modelo:free", sensible=False)
        self.assertEqual(llamadas, []); self.assertIn("NO AUTORIZADO", err)

    def test_host_custom_desconocido_no_recibe_peticion(self):
        cfg = {"providers": {"raro": {"api": "https://api.raro.example/v1"}}}
        llamadas, err = intento("custom:raro", "x:free", sensible=False, cfg=cfg)
        self.assertEqual(llamadas, []); self.assertIn("NO AUTORIZADO", err)

    def test_proveedor_de_pago_no_recibe_peticion(self):
        llamadas, err = intento("openai", "gpt-5.5", sensible=False)
        self.assertEqual(llamadas, []); self.assertIn("DE PAGO", err)

    def test_modelo_no_listado_en_proveedor_gratis_no_recibe_peticion(self):
        llamadas, err = intento("openrouter", "meta/llama-99:free", sensible=False)
        self.assertEqual(llamadas, []); self.assertIn("NO está en la lista blanca", err)

    def test_groq_modelo_fuera_del_plan_free_no_recibe_peticion(self):
        llamadas, err = intento("groq", "llama-3.3-70b-versatile", sensible=False)
        self.assertEqual(llamadas, []); self.assertIn("NO está en la lista blanca", err)

    def test_evidencia_vencida_no_recibe_peticion(self):
        lista = json.loads(json.dumps(LISTA)); lista["proveedores"]["openrouter"]["verificado"] = "2026-01-01"
        llamadas, err = intento("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free", sensible=False, lista=lista)
        self.assertEqual(llamadas, []); self.assertIn("vencida", err)

    def test_gratis_verificado_si_recibe_peticion(self):
        for prov, mod in (("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free"), ("groq", "qwen/qwen3.8-27b"), ("gemini", "gemini-3.8-flash")):
            llamadas, err = intento(prov, mod, sensible=False)
            self.assertEqual(llamadas, [(prov, mod)], (prov, err))

    def test_local_cualquier_modelo_si_recibe_peticion(self):
        llamadas, err = intento("custom", "qwen3.5:4b", sensible=True, base_url="http://127.0.0.1:11434/v1")
        self.assertEqual(llamadas, [("custom", "qwen3.5:4b")], err)


class TestBloqueoPorDatosSensibles(unittest.TestCase):
    def test_gemini_entrena_bloquea_solo_si_es_sensible(self):
        ok, _ = intento("gemini", "gemini-3.8-flash", sensible=False); self.assertEqual(len(ok), 1)
        llamadas, err = intento("gemini", "gemini-3.8-flash", sensible=True)
        self.assertEqual(llamadas, []); self.assertIn("PRIVACIDAD", err); self.assertNotIn("DE PAGO", err)

    def test_decision_separa_costo_de_privacidad(self):
        d = g.autorizar("gemini", "gemini-3.8-flash", sensible=True, lista=LISTA, hoy=HOY)
        self.assertEqual(d.bloqueo_costo, []); self.assertEqual(len(d.bloqueo_privacidad), 1); self.assertFalse(d.permitir)
        d = g.autorizar("openai", "gpt-5.5", sensible=False, lista=LISTA, hoy=HOY)
        self.assertEqual(len(d.bloqueo_costo), 1); self.assertEqual(d.bloqueo_privacidad, []); self.assertFalse(d.permitir)

    def test_privacidad_desconocida_permite_con_aviso(self):
        c = ClienteFalso()
        g.inferir(c, "openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free", [], sensible=True, lista=LISTA, hoy=HOY)
        self.assertEqual(len(c.llamadas), 1)
        d = g.autorizar("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free", sensible=True, lista=LISTA, hoy=HOY)
        self.assertTrue(d.permitir); self.assertTrue(any("desconocida" in a for a in d.avisos))

    def test_contrato_no_entrena_permite_sensible(self):
        llamadas, err = intento("groq", "qwen/qwen3.8-27b", sensible=True)
        self.assertEqual(llamadas, [("groq", "qwen/qwen3.8-27b")], err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
