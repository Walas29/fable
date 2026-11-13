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


if __name__ == "__main__":
    unittest.main(verbosity=1)
