#!/usr/bin/env python3
"""Regresión de chequeo.py::chequear_cron (13 nov 2026: auditor roto ~19 h sin detectarse)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chequeo as ch  # noqa: E402


def correr(jobs):
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "cron").mkdir()
        (Path(t) / "cron" / "jobs.json").write_text(json.dumps({"jobs": jobs}))
        orig, ch.HERMES = ch.HERMES, Path(t)
        try:
            inf = ch.Informe(); ch.chequear_cron(inf)
        finally:
            ch.HERMES = orig
    return inf


AHORA = datetime.now().astimezone()


class TestCron(unittest.TestCase):
    def test_vigilancia_rota_por_yaml_es_critico(self):
        inf = correr([{"id": "a", "name": "auditor", "enabled": True, "last_status": "error",
                       "last_error": "Traceback...\nModuleNotFoundError: No module named 'yaml'", "last_run_at": AHORA.isoformat()}])
        crit = [t for n, t in inf.hallazgos if n == "CRÍTICO"]
        self.assertTrue(any("auditor" in t and "yaml" in t and "B11" in t for t in crit), inf.hallazgos)

    def test_cron_bloqueado_por_config_avisa(self):
        inf = correr([{"id": "r", "name": "sesion-reposo", "enabled": True, "last_status": "blocked_config",
                       "last_error": "[blocked_config] delivery platform 'telegram' has no gateway credentials", "last_run_at": AHORA.isoformat()}])
        self.assertTrue(any(n == "ATENCIÓN" and "sesion-reposo" in t and "blocked_config" in t for n, t in inf.hallazgos), inf.hallazgos)

    def test_otro_cron_fallido_es_atencion(self):
        inf = correr([{"id": "b", "name": "facebook-plan-lunes", "enabled": True, "last_status": "error",
                       "last_error": "timeout", "last_run_at": AHORA.isoformat()}])
        self.assertTrue(any(n == "ATENCIÓN" and "facebook-plan-lunes" in t for n, t in inf.hallazgos))
        self.assertFalse(any(n == "CRÍTICO" for n, _ in inf.hallazgos))

    def test_pausado_con_error_no_cuenta(self):
        inf = correr([{"id": "c", "name": "sesion-reposo", "enabled": False, "state": "paused", "last_status": "error"}])
        self.assertFalse(any("falló" in t for _, t in inf.hallazgos))

    def test_ejecucion_en_el_futuro_avisa_reloj(self):
        inf = correr([{"id": "d", "name": "auditor", "enabled": True, "last_status": "ok",
                       "last_run_at": (AHORA + timedelta(hours=3)).isoformat()}])
        self.assertTrue(any("futuro" in t and "B12" in t for _, t in inf.hallazgos))

    def test_todo_bien_sin_hallazgos_de_cron(self):
        inf = correr([{"id": "e", "name": "auditor", "enabled": True, "last_status": "ok", "last_run_at": AHORA.isoformat()}])
        self.assertFalse(any(("falló" in t or "futuro" in t) for _, t in inf.hallazgos))



def dep(yaml_ok=True, enabled=True, ultima=None, informe=None, ahora=None):
    """Monta un Hermes y un hermes-trabajo de mentira y corre chequear_dependencias."""
    import os
    with tempfile.TemporaryDirectory() as t:
        h = Path(t) / "h"; (h / "cron").mkdir(parents=True); (h / "scripts").mkdir()
        (h / "scripts" / "yaml_compat.py").write_text("")
        (h / "cron" / "jobs.json").write_text(json.dumps({"jobs": [{"name": "sesion-reposo", "enabled": enabled}]}))
        if ultima:
            (h / "cron" / "reposo_state.json").write_text(json.dumps({"ultima": ultima.isoformat(timespec="seconds")}))
        w = Path(t) / "w"; (w / "informes").mkdir(parents=True)
        if informe:
            f = w / "informes" / "x.md"; f.write_text("x"); os.utime(f, (informe.timestamp(), informe.timestamp()))
        o = (ch.HERMES, ch.TRABAJO, ch.PY_SISTEMA)
        ch.HERMES, ch.TRABAJO, ch.PY_SISTEMA = h, w, ("/usr/bin/python3" if yaml_ok else "/bin/false")
        try:
            inf = ch.Informe(); ch.chequear_dependencias(inf, ahora)
        finally:
            ch.HERMES, ch.TRABAJO, ch.PY_SISTEMA = o
    return inf.hallazgos


class TestDependencias(unittest.TestCase):
    T = datetime(2026, 11, 13, 20, 0)

    def test_falta_pyyaml_es_critico(self):
        self.assertTrue(any(n == "CRÍTICO" and "PyYAML" in t for n, t in dep(yaml_ok=False)))

    def test_todo_bien_no_avisa(self):
        self.assertEqual(dep(ultima=self.T - timedelta(hours=5), informe=self.T - timedelta(hours=4.5), ahora=self.T), [])

    def test_sesion_sin_informe_avisa_tras_la_gracia(self):
        h = dep(ultima=self.T - timedelta(hours=4), informe=self.T - timedelta(days=13), ahora=self.T)
        self.assertTrue(any(n == "ATENCIÓN" and "no dejó informe" in t for n, t in h), h)

    def test_sesion_reciente_aun_en_gracia_no_avisa(self):
        self.assertEqual(dep(ultima=self.T - timedelta(hours=1), informe=None, ahora=self.T), [])

    def test_dias_sin_sesiones_avisa(self):
        h = dep(ultima=self.T - timedelta(days=5), informe=self.T - timedelta(days=5) + timedelta(hours=1), ahora=self.T)
        self.assertTrue(any("no hay sesiones desde hace 5 días" in t for _, t in h), h)

    def test_reposo_pausada_no_avisa(self):
        self.assertEqual(dep(enabled=False, ultima=self.T - timedelta(days=9), ahora=self.T), [])



RUTA_DS = """platforms:
  api_server:
    extra:
      model_routes:
        hermes-agent:
          model: deepseek-flash
          provider: deepseek
"""


def motor(config, respuesta=None):
    llamadas = []
    def consultar():
        llamadas.append(1); return respuesta
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "config.yaml").write_text(config)
        o, ch.HERMES = ch.HERMES, Path(t)
        try:
            inf = ch.Informe(); ch.chequear_motor(inf, consultar)
        finally:
            ch.HERMES = o
    return inf, llamadas


class TestMotorDePago(unittest.TestCase):
    def test_sin_motor_de_pago_no_consulta_nada(self):
        inf, llamadas = motor("model:\n  default: x:free\n", {"ok": True})
        self.assertEqual((inf.hallazgos, llamadas), ([], []))

    def test_saldo_normal_no_avisa_y_lo_muestra(self):
        inf, llamadas = motor(RUTA_DS, {"ok": True, "disponible": True, "usd": 3.81})
        self.assertEqual(inf.hallazgos, []); self.assertEqual(len(llamadas), 1)
        self.assertIn("saldo real 3.81 USD", inf.secciones[-1])

    def test_saldo_bajo_avisa(self):
        inf, _ = motor(RUTA_DS, {"ok": True, "disponible": True, "usd": 0.4})
        self.assertTrue(any(n == "ATENCIÓN" and "bajo" in t for n, t in inf.hallazgos), inf.hallazgos)

    def test_saldo_agotado_avisa_del_respaldo_gratuito(self):
        inf, _ = motor(RUTA_DS, {"ok": True, "disponible": False, "usd": 0.0})
        self.assertTrue(any("respaldo gratuito" in t for _, t in inf.hallazgos), inf.hallazgos)

    def test_fallo_de_red_avisa_que_no_esta_vigilado(self):
        inf, _ = motor(RUTA_DS, {"ok": False, "error": "URLError: sin red"})
        self.assertTrue(any("no está vigilado" in t for _, t in inf.hallazgos), inf.hallazgos)



class Seguridad(unittest.TestCase):
    def test_avisa_altos_sin_ordenes(self):
        u = [(0, "s", "terminal", "ALTO", "toca secretos", "cat ~/.hermes/.env"), (0, "s", "terminal", "normal", "", "ls")]
        inf = ch.Informe(); ch.chequear_seguridad(inf, revisar=lambda d: (u, []))
        avisos = [t for n, t in inf.hallazgos if n == "ATENCIÓN" and "riesgo alto" in t]
        self.assertEqual(len(avisos), 1); self.assertIn("toca secretos", avisos[0]); self.assertNotIn(".env", avisos[0])
    def test_sin_altos_no_avisa(self):
        inf = ch.Informe(); ch.chequear_seguridad(inf, revisar=lambda d: ([], []))
        self.assertFalse([t for n, t in inf.hallazgos if "riesgo alto" in t])

if __name__ == "__main__":
    unittest.main(verbosity=1)
