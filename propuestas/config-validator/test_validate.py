#!/usr/bin/env python3
"""Pruebas del config-validator v2. Sin llamadas de red; configs temporales; nunca toca ~/.hermes.
Ejecutar: python3 -I propuestas/config-validator/test_validate.py
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import validate as v  # noqa: E402

HOY = date(2026, 11, 12)
LISTA = json.loads((AQUI / "lista-blanca.json").read_text())

def _sin_confirmar():
    l = json.loads(json.dumps(LISTA)); l["proveedores"]["groq"]["cuenta_confirmada"] = False; return l


BASE = {
    "model": {"default": "nvidia/nemotron-3-ultra-550b-a55b:free", "provider": "openrouter"},
    "approvals": {"mode": "smart", "timeout": 1800},
    "skills": {"guard_agent_created": True},
    "auxiliary": {"free_only": True},   # v2.3: la base ya incluye la garantía de B13 (las pruebas de aviso la quitan)
}


def cfg(**extra):
    d = json.loads(json.dumps(BASE)); d.update(extra); return d


def fallos(c, lista=LISTA, hoy=HOY, jobs=None):
    r = v.validar(c, lista, hoy, jobs); return r.fallos, r.avisos


class TestCosto(unittest.TestCase):
    def test_config_base_pasa_costo_y_solo_avisa_privacidad(self):
        f, a = fallos(cfg())
        self.assertEqual(f, [], f)
        self.assertTrue(any("privacidad de 'openrouter' desconocida" in x for x in a), a)

    def test_groq_modelo_del_plan_free_pasa_con_aviso_de_cuenta(self):
        c = cfg(providers={"groq": {"api": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY"}},
                fallback_providers=[{"provider": "custom:groq", "model": "qwen/qwen3.8-27b"}])
        f, a = fallos(c, _sin_confirmar())
        self.assertFalse(any("fallback_providers[0]" in x for x in f), f)
        self.assertTrue(any("fallback_providers[0]" in x and "plan Free" in x for x in a), a)

    def test_groq_por_custom_NO_acepta_cualquier_modelo(self):
        c = cfg(providers={"groq": {"api": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY"}},
                fallback_providers=[{"provider": "custom:groq", "model": "llama-3.3-70b-versatile"}])
        f, _ = fallos(c)
        self.assertTrue(any("fallback_providers[0]" in x and "NO está en la lista blanca" in x for x in f), f)

    def test_groq_cuenta_confirmada_quita_el_aviso(self):
        lista = json.loads(json.dumps(LISTA)); lista["proveedores"]["groq"]["cuenta_confirmada"] = True
        c = cfg(fallback_providers=[{"provider": "groq", "model": "qwen/qwen3.8-27b"}])
        f, a = fallos(c, lista)
        self.assertFalse(any("fallback_providers[0]" in x for x in f + a), f + a)

    def test_modelo_de_pago(self):
        f, _ = fallos(cfg(fallback_providers=[{"provider": "openai", "model": "gpt-5.5"}]))
        self.assertTrue(any("DE PAGO" in x for x in f), f)

    def test_openrouter_free_no_listado_es_no_verificado(self):
        f, _ = fallos(cfg(model={"default": "meta/llama-99:free", "provider": "openrouter"}))
        self.assertTrue(any("NO está en la lista blanca" in x for x in f), f)

    def test_local_cualquier_modelo_pasa(self):
        c = cfg(model={"default": "qwen3.5:4b", "provider": "custom", "base_url": "http://127.0.0.1:11434/v1"})
        f, a = fallos(c); self.assertEqual(f, []); self.assertEqual(a, [])

    def test_evidencia_vencida(self):
        lista = json.loads(json.dumps(LISTA))
        lista["proveedores"]["openrouter"]["modelos"]["nvidia/nemotron-3-ultra-550b-a55b:free"]["verificado"] = "2026-01-01"
        f, _ = fallos(cfg(), lista)
        self.assertTrue(any("vencida" in x for x in f), f)

    def test_proveedor_y_modelo_se_validan_juntos(self):
        # mismo modelo gratis de Gemini, pero declarado en openrouter → no existe ahí
        f, _ = fallos(cfg(model={"default": "gemini-3.8-flash", "provider": "openrouter"}))
        self.assertTrue(any("NO está en la lista blanca" in x for x in f), f)


class TestPrivacidad(unittest.TestCase):
    def test_gemini_costo_ok_pero_privacidad_falla_en_ruta_sensible(self):
        f, _ = fallos(cfg(fallback_providers=[{"provider": "gemini", "model": "gemini-3.8-flash"}]))
        self.assertFalse(any("fallback_providers[0]" in x and ("NO VERIFICADO" in x or "DE PAGO" in x) for x in f), f)
        self.assertTrue(any("fallback_providers[0]" in x and "PRIVACIDAD" in x for x in f), f)

    def test_privacidad_confirmada_quita_el_aviso(self):
        lista = json.loads(json.dumps(LISTA)); lista["proveedores"]["openrouter"]["confirmado_por_walter"] = True
        _, a = fallos(cfg(), lista); self.assertEqual(a, [])

    def test_stt_y_tts_son_rutas_sensibles(self):
        c = cfg(stt={"enabled": True, "provider": "groq", "groq": {"model": "whisper-large-v3-turbo"}},
                tts={"provider": "gemini", "gemini": {"model": "gemini-3.1-flash-tts-preview"}})
        f, a = fallos(c, _sin_confirmar())
        self.assertTrue(any("stt.provider" in x and "plan Free" in x for x in a), a)
        self.assertFalse(any("stt.provider" in x for x in f), f)
        self.assertTrue(any("tts.provider" in x and "PRIVACIDAD" in x for x in f), f)


class TestRutasYDesconocidos(unittest.TestCase):
    def test_proveedor_desconocido(self):
        f, _ = fallos(cfg(fallback_providers=[{"provider": "misterio", "model": "x:free"}]))
        self.assertTrue(any("NO AUTORIZADO 'misterio'" in x for x in f), f)

    def test_custom_con_host_desconocido(self):
        c = cfg(providers={"raro": {"api": "https://api.raro.example/v1", "key_env": "K"}},
                fallback_providers=[{"provider": "custom:raro", "model": "m:free"}])
        f, _ = fallos(c); self.assertTrue(any("custom:raro" in x and "NO AUTORIZADO" in x for x in f), f)

    def test_auxiliar_desconocida(self):
        f, _ = fallos(cfg(auxiliary={"telepatia": {"provider": "openrouter", "model": "x:free"}}))
        self.assertTrue(any("auxiliary.telepatia" in x and "DESCONOCIDA" in x for x in f), f)

    def test_auxiliar_conocida_hereda(self):
        r = v.validar(cfg(auxiliary={"approval": {"provider": "auto", "model": ""}}), LISTA, HOY)
        self.assertEqual(r.fallos, [])

    def test_ruta_de_inferencia_no_prevista_falla(self):
        f, _ = fallos(cfg(mi_agente={"model": "gpt-5.5", "provider": "openai"}))
        self.assertTrue(any("mi_agente.model" in x and "DESCONOCIDA" in x for x in f), f)

    def test_delegation_y_cron_jobs(self):
        c = cfg(delegation={"model": "llama-3.3-70b-versatile", "provider": "groq"})
        jobs = [{"name": "noche", "model": "gpt-5.5", "provider": "openai"}]
        f, _ = fallos(c, jobs=jobs)
        self.assertTrue(any(x.startswith("delegation:") for x in f), f)
        self.assertTrue(any("cron.jobs[noche]" in x and "DE PAGO" in x for x in f), f)

    def test_config_incompleta(self):
        f, _ = fallos({"approvals": {"mode": "smart", "timeout": 1800}, "skills": {"guard_agent_created": True}})
        self.assertTrue(any("model.default" in x for x in f) and any("model.provider" in x for x in f), f)

    def test_politicas_de_seguridad(self):
        f, _ = fallos(cfg(approvals={"mode": "yolo", "timeout": 5}, skills={}, hooks_auto_accept=True))
        for s in ("approvals.mode", "approvals.timeout", "guard_agent_created", "hooks_auto_accept"):
            self.assertTrue(any(s in x for x in f), s)


class TestAjustesAuxiliares(unittest.TestCase):
    """v2.3 (B13): free_only / openrouter_model / transient_retries son ajustes, no tareas."""

    def test_ajustes_no_se_toman_por_tareas_desconocidas(self):
        f, _ = fallos(cfg(auxiliary={"free_only": True, "openrouter_model": "nvidia/nemotron-3-ultra-550b-a55b:free",
                                     "transient_retries": 2, "stream_only_base_urls": []}))
        self.assertEqual(f, [], f)

    def test_free_only_activo_no_avisa_de_pago(self):
        _, a = fallos(cfg(auxiliary={"free_only": True, "openrouter_model": "nvidia/nemotron-3-ultra-550b-a55b:free"}))
        self.assertFalse(any("free_only" in x for x in a), a)

    def test_sin_free_only_avisa_del_riesgo_de_pago(self):
        f, a = fallos(cfg(auxiliary={"approval": {"provider": "auto", "model": ""}}))
        self.assertEqual(f, [])
        self.assertTrue(any("free_only" in x and "PAGO" in x for x in a), a)

    def test_openrouter_model_de_pago_falla(self):
        f, _ = fallos(cfg(auxiliary={"free_only": True, "openrouter_model": "google/gemini-3.6-flash"}))
        self.assertTrue(any("auxiliary.openrouter_model" in x for x in f), f)

    def test_tipo_invalido_falla(self):
        f, _ = fallos(cfg(auxiliary={"free_only": "si"}))
        self.assertTrue(any("auxiliary.free_only" in x and "tipo inválido" in x for x in f), f)

    def test_una_tarea_desconocida_sigue_fallando_junto_a_los_ajustes(self):
        f, _ = fallos(cfg(auxiliary={"free_only": True, "telepatia": {"provider": "openrouter", "model": "x:free"}}))
        self.assertTrue(any("auxiliary.telepatia" in x and "DESCONOCIDA" in x for x in f), f)


class TestCoberturaDeHermes(unittest.TestCase):
    """v2.3 (auditoría B13): el validador debe conocer TODAS las tareas auxiliares de la versión de Hermes instalada.
    Lee los valores por defecto de Hermes sin ejecutarlo (ast). Si Hermes añade una tarea nueva, esta prueba falla
    y avisa de que hay que revisarla (en vez de dar un FALLO falso en producción)."""

    SRC = Path.home() / ".hermes/hermes-agent/hermes_cli/config_defaults.py"

    def tareas_de_hermes(self):
        import ast
        if not self.SRC.exists():
            self.skipTest("sin el código de Hermes")
        dc = None
        for n in ast.walk(ast.parse(self.SRC.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "DEFAULT_CONFIG":
                dc = n.value
        aux = next(val for k, val in zip(dc.keys, dc.values) if isinstance(k, ast.Constant) and k.value == "auxiliary")
        return sorted(k.value for k, val in zip(aux.keys, aux.values)
                      if isinstance(k, ast.Constant) and isinstance(val, (ast.Call, ast.Dict)))

    def test_conoce_todas_las_tareas_auxiliares_de_hermes(self):
        faltan = [t for t in self.tareas_de_hermes() if t not in v.AUX_CONOCIDAS]
        self.assertEqual(faltan, [], f"tareas de Hermes que el validador no conoce: {faltan}")

    def test_config_maxima_con_todas_las_tareas_en_auto_no_falla(self):
        aux = {t: {"provider": "auto", "model": ""} for t in self.tareas_de_hermes()}
        aux.update({"free_only": True, "openrouter_model": "nvidia/nemotron-3-ultra-550b-a55b:free", "transient_retries": 2,
                    "stream_only_base_urls": []})
        f, _ = fallos(cfg(auxiliary=aux))
        self.assertEqual(f, [], f)

    def test_tareas_nuevas_con_modelo_de_pago_si_fallan(self):
        for t in ("moa_reference", "curator", "voice_chat"):
            f, _ = fallos(cfg(auxiliary={"free_only": True, t: {"provider": "openrouter", "model": "anthropic/claude-3.5-sonnet"}}))
            self.assertTrue(any(f"auxiliary.{t}" in x for x in f), (t, f))

    def test_provider_auto_o_vacio_en_el_modelo_principal_falla(self):
        """Con model.provider auto Hermes abre la cadena automática (Nous, DeepSeek, Gemini...). Debe saltar la alarma."""
        for prov in ("auto", ""):
            f, _ = fallos(cfg(model={"default": "nvidia/nemotron-3-ultra-550b-a55b:free", "provider": prov}))
            self.assertTrue(f, prov)


class TestPagoAutorizado(unittest.TestCase):
    """v2.4 (B16): DeepSeek como proveedor de pago autorizado por Walter, solo por la ruta de Jarvis."""
    HOY2 = date(2026, 11, 14)
    RUTA = {"api_server": {"extra": {"model_routes": {"hermes-agent": {"model": "deepseek-flash", "provider": "deepseek"}}}}}

    def val(self, c, lista=LISTA):
        r = v.validar(c, lista, self.HOY2); return r.fallos, r.avisos

    def test_ruta_de_jarvis_a_deepseek_pasa_con_aviso_de_pago(self):
        f, a = self.val(cfg(platforms=self.RUTA))
        self.assertEqual(f, [], f)
        self.assertTrue(any("RUTA DE PAGO autorizada por Walter" in x and "deepseek-flash" in x for x in a), a)

    def test_modelo_de_deepseek_no_listado_falla(self):
        c = cfg(platforms={"api_server": {"extra": {"model_routes": {"hermes-agent": {"model": "deepseek-v4-pro", "provider": "deepseek"}}}}})
        f, _ = self.val(c); self.assertTrue(any("NO está autorizado" in x for x in f), f)

    def test_sin_autorizacion_escrita_falla(self):
        l = json.loads(json.dumps(LISTA)); del l["proveedores"]["deepseek"]["autorizacion"]
        f, _ = self.val(cfg(platforms=self.RUTA), l); self.assertTrue(any("sin autorización escrita" in x for x in f), f)

    def test_otro_proveedor_de_pago_sigue_fallando(self):
        c = cfg(platforms={"api_server": {"extra": {"model_routes": {"hermes-agent": {"model": "gpt-5.5", "provider": "openai"}}}}})
        f, _ = self.val(c); self.assertTrue(any("DE PAGO" in x for x in f), f)

    def test_clave_o_base_url_en_la_ruta_fallan(self):
        c = cfg(platforms={"api_server": {"extra": {"model_routes": {"x": {"model": "deepseek-flash", "provider": "deepseek", "api_key": "abc", "base_url": "https://otro.example"}}}}})
        f, _ = self.val(c)
        self.assertTrue(any("clave escrita" in x for x in f) and any("base_url propio" in x for x in f), f)

    def test_ruta_sin_proveedor_hereda_el_principal_gratis(self):
        c = cfg(platforms={"api_server": {"extra": {"model_routes": {"hermes-agent": {"model": "nvidia/nemotron-3-ultra-550b-a55b:free"}}}}})
        f, _ = self.val(c); self.assertEqual(f, [], f)

    def test_modelo_en_otra_plataforma_sigue_siendo_ruta_desconocida(self):
        f, _ = self.val(cfg(platforms={"telegram": {"model": "gpt-5.5", "provider": "openai"}}))
        self.assertTrue(any("platforms.telegram" in x and "DESCONOCIDA" in x for x in f), f)

    def test_deepseek_como_modelo_principal_tambien_exige_autorizacion_y_avisa(self):
        f, a = self.val(cfg(model={"default": "deepseek-flash", "provider": "deepseek"}))
        self.assertEqual(f, [], f); self.assertTrue(any("RUTA DE PAGO" in x for x in a), a)

    def test_evidencia_de_precio_vencida_falla(self):
        r = v.validar(cfg(platforms=self.RUTA), LISTA, date(2027, 3, 1))
        self.assertTrue(any("vencida" in x for x in r.fallos), r.fallos)


class TestEntornoYSalida(unittest.TestCase):
    def ejecutar(self, texto_config: str | None, extra_env=None):
        with tempfile.TemporaryDirectory() as t:
            env = {**os.environ, "CV_LOG": f"{t}/log.txt", "CV_BUZON": f"{t}/buzon", "CV_JOBS": f"{t}/no.json",
                   "CV_LISTA_BLANCA": str(AQUI / "lista-blanca.json"), "CV_HOY": "2026-11-12", "HERMES_HOME": t}
            os.mkdir(f"{t}/buzon")
            if texto_config is not None:
                Path(f"{t}/config.yaml").write_text(texto_config); env["HERMES_CONFIG"] = f"{t}/config.yaml"
            else:
                env["HERMES_CONFIG"] = f"{t}/no-existe.yaml"
            env.update(extra_env or {})
            p = subprocess.run([sys.executable, "-I", str(AQUI / "validate.py")], capture_output=True, text=True, env=env, timeout=60)
            buzon = list(Path(f"{t}/buzon").glob("*.txt"))
            log = Path(f"{t}/log.txt").read_text() if Path(f"{t}/log.txt").exists() else ""
            return p.returncode, p.stdout, p.stderr, [b.read_text() for b in buzon], log

    def test_archivo_ausente_codigo_2(self):
        rc, out, err, buzon, _ = self.ejecutar(None)
        self.assertEqual(rc, 2); self.assertIn("ERROR DE ENTORNO", err); self.assertIn("no existe", err)
        self.assertEqual(json.loads(out)["context"][:19], "[config-validator] ")

    def test_yaml_invalido_codigo_2_sin_contenido(self):
        rc, out, err, _, _ = self.ejecutar("model:\n  default: 'abierto\n  provider: [\nsecreto_api_key: sk-or-v1-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456\n")
        self.assertEqual(rc, 2); self.assertIn("YAML inválido", err)
        self.assertNotIn("ABCDEFGHIJKLMNOPQRSTUVWXYZ", out + err)

    def test_dependencia_faltante_codigo_2(self):
        import validate as vv
        orig = vv.cargar_yaml
        def roto(_): raise vv.ErrorEntorno("dependencia faltante: ni PyYAML ni hermes_yaml disponibles")
        vv.cargar_yaml = roto
        try:
            buf = io.StringIO(); so, se = sys.stdout, sys.stderr; sys.stdout, sys.stderr = buf, io.StringIO()
            try: rc = vv.main(["--sin-log", "--sin-buzon"])
            finally: sys.stdout, sys.stderr = so, se
            self.assertEqual(rc, 2); self.assertIn("dependencia faltante", json.loads(buf.getvalue())["context"])
        finally:
            vv.cargar_yaml = orig

    def test_nunca_imprime_claves(self):
        y = ("model:\n  default: nvidia/nemotron-3-ultra-550b-a55b:free\n  provider: openrouter\n  api_key: sk-or-v1-SECRETOSECRETOSECRETO123456\n"
             "providers:\n  groq:\n    api: https://api.groq.com/openai/v1\n    key_env: GROQ_API_KEY\n    api_key: gsk_SECRETOSECRETOSECRETO12345678\n    default_model: qwen/qwen3.8-27b\n"
             "approvals: {mode: smart, timeout: 1800}\nskills: {guard_agent_created: true}\n")
        rc, out, err, buzon, log = self.ejecutar(y, {"OPENROUTER_API_KEY": "sk-or-v1-ENVSECRETO0000000000000000"})
        self.assertIn(rc, (0, 1))  # lo que se prueba es que NINGÚN secreto se filtra, pase lo que pase
        todo = out + err + "".join(buzon) + log
        for s in ("SECRETOSECRETO", "ENVSECRETO"):
            self.assertNotIn(s, todo)

    def test_fallo_entrega_json_context_buzon_y_log(self):
        y = "model:\n  default: nvidia/nemotron-3-ultra-550b-a55b:free\n  provider: openrouter\nfallback_providers:\n  - provider: gemini\n    model: gemini-3.8-flash\napprovals: {mode: smart, timeout: 1800}\nskills: {guard_agent_created: true}\n"
        rc, out, err, buzon, log = self.ejecutar(y)
        self.assertEqual(rc, 1)
        self.assertIn("PRIVACIDAD", json.loads(out)["context"])
        self.assertEqual(len(buzon), 1); self.assertIn("FALLO", buzon[0])
        self.assertIn("rutas auditadas", log)

    def test_ok_no_imprime_json_ni_buzon(self):
        y = "model:\n  default: qwen3.5:4b\n  provider: custom\n  base_url: http://127.0.0.1:11434/v1\napprovals: {mode: smart, timeout: 1800}\nskills: {guard_agent_created: true}\n"
        rc, out, _, buzon, _ = self.ejecutar(y)
        self.assertEqual(rc, 0); self.assertEqual(out, ""); self.assertEqual(buzon, [])


PY_BASE = sorted(Path.home().glob(".hermes/tools/python-*/bin/python3"))


@unittest.skipUnless(PY_BASE, "sin Python base de Hermes en este equipo")
class TestPythonBaseHermes(unittest.TestCase):
    """v2.2 (lección B11): Hermes puede lanzar el hook con su Python BASE, sin PyYAML/hermes_yaml/ruamel."""
    def correr(self, texto):
        with tempfile.TemporaryDirectory() as t:
            Path(f"{t}/c.yaml").write_text(texto)
            env = {"HOME": str(Path.home()), "PATH": "/usr/bin:/bin", "HERMES_HOME": t, "HERMES_CONFIG": f"{t}/c.yaml",
                   "CV_LISTA_BLANCA": str(AQUI / "lista-blanca.json"), "CV_HOY": "2026-11-12", "CV_JOBS": f"{t}/no.json"}
            p = subprocess.run([str(PY_BASE[0]), str(AQUI / "validate.py"), "--sin-log", "--sin-buzon"], cwd="/",
                               capture_output=True, text=True, env=env, timeout=60)
            return p.returncode, p.stdout + p.stderr

    def test_valida_con_python_base(self):
        rc, out = self.correr("model:\n  default: qwen3.5:4b\n  provider: custom\n  base_url: http://127.0.0.1:11434/v1\n"
                              "approvals: {mode: smart, timeout: 1800}\nskills: {guard_agent_created: true}\n")
        self.assertEqual(rc, 0, out)

    def test_detecta_fallo_con_python_base(self):
        rc, out = self.correr("model:\n  default: nvidia/nemotron-3-ultra-550b-a55b:free\n  provider: openrouter\nfallback_providers:\n"
                              "  - provider: gemini\n    model: gemini-3.8-flash\napprovals: {mode: smart, timeout: 1800}\nskills: {guard_agent_created: true}\n")
        self.assertEqual(rc, 1, out); self.assertIn("gemini", out)

    def test_yaml_invalido_sin_filtrar_secretos_con_python_base(self):
        rc, out = self.correr("model:\n  default: 'abierto\n  provider: [\nk: sk-or-v1-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456\n")
        self.assertEqual(rc, 2); self.assertIn("YAML inválido", out); self.assertNotIn("ABCDEFGHIJKLMNOP", out)


class TestAntirrepeticion(unittest.TestCase):
    """v2.1: el hook corre en cada sesión; el buzón de Jarvis no debe repetir el mismo aviso."""
    GEMINI = ("model:\n  default: nvidia/nemotron-3-ultra-550b-a55b:free\n  provider: openrouter\nfallback_providers:\n"
              "  - provider: gemini\n    model: gemini-3.8-flash\napprovals: {mode: smart, timeout: 1800}\nskills: {guard_agent_created: true}\n")
    OTRO = GEMINI.replace("timeout: 1800", "timeout: 5")  # añade un FALLO distinto -> texto distinto

    def setUp(self):
        self._t = tempfile.TemporaryDirectory(); self.t = Path(self._t.name)
        (self.t / "buzon").mkdir()

    def tearDown(self):
        self._t.cleanup()

    def correr(self, config: str, estado: str | None = None):
        (self.t / "config.yaml").write_text(config)
        env = {**os.environ, "HERMES_HOME": str(self.t), "HERMES_CONFIG": str(self.t / "config.yaml"),
               "CV_LOG": str(self.t / "log.txt"), "CV_BUZON": str(self.t / "buzon"), "CV_JOBS": str(self.t / "no.json"),
               "CV_LISTA_BLANCA": str(AQUI / "lista-blanca.json"), "CV_HOY": "2026-11-12",
               "CV_ESTADO": str(self.t / "estado.json") if estado is None else estado}
        p = subprocess.run([sys.executable, "-I", str(AQUI / "validate.py")], capture_output=True, text=True, env=env, timeout=60)
        return p.returncode, p.stdout, len(list((self.t / "buzon").glob("*.txt")))

    def test_mismo_fallo_dos_sesiones_un_solo_aviso_pero_contexto_siempre(self):
        rc1, out1, n1 = self.correr(self.GEMINI)
        rc2, out2, n2 = self.correr(self.GEMINI)
        self.assertEqual((rc1, rc2), (1, 1)); self.assertEqual((n1, n2), (1, 1))
        self.assertIn("context", json.loads(out2))  # el modelo de la sesión lo sigue viendo

    def test_fallo_distinto_avisa_de_nuevo(self):
        self.correr(self.GEMINI)
        import time; time.sleep(1.1)  # nombres de archivo del buzón tienen resolución de segundos
        _, _, n = self.correr(self.OTRO)
        self.assertEqual(n, 2)

    def test_pasadas_24h_avisa_de_nuevo(self):
        self.correr(self.GEMINI)
        e = json.loads((self.t / "estado.json").read_text()); e["ts"] -= 24 * 3600 + 1
        (self.t / "estado.json").write_text(json.dumps(e))
        import time; time.sleep(1.1)
        _, _, n = self.correr(self.GEMINI)
        self.assertEqual(n, 2)

    def test_estado_corrupto_avisa(self):
        (self.t / "estado.json").write_text("{no es json")
        _, _, n = self.correr(self.GEMINI)
        self.assertEqual(n, 1)

    def test_estado_vacio_desactiva_antirrepeticion(self):
        self.correr(self.GEMINI, estado="")
        import time; time.sleep(1.1)
        _, _, n = self.correr(self.GEMINI, estado="")
        self.assertEqual(n, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
