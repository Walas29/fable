"""E2 frente al vigilante REAL de Hermes (auditor.py, solo importado; casa de mentira): el servicio nuevo dispara alarma grave
sin aceptarlo y deja de dispararla tras aceptar_unidad.py, sin tocar congelado ni avisados. No toca el estado real."""
import importlib.util, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
REAL = Path("/home/walas"); SCRIPTS = REAL / ".hermes/scripts"; ACEPTAR = REAL / "fable/propuestas/comun/aceptar_unidad.py"

class Vigilante(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); h = Path(self.t.name); self.h = h
        u = h / ".config/systemd/user"; u.mkdir(parents=True); (h / ".hermes/cron").mkdir(parents=True)
        for p in (REAL / ".config/systemd/user").glob("*.service"): (u / p.name).write_text("")
        (h / ".hermes/cron/jobs.json").write_text((REAL / ".hermes/cron/jobs.json").read_text())
        os.environ.update(HOME=str(h), HERMES_HOME=str(h / ".hermes"))
        sys.path.insert(0, str(SCRIPTS))
        spec = importlib.util.spec_from_file_location("auditor_prueba", SCRIPTS / "auditor.py"); self.a = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.a)
        self.estado = h / ".hermes/cron/auditor_state.json"
        self.estado.write_text(json.dumps({"base": {"units": self.a.snapshot()["units"], "config": "x"}, "avisados": ["previo"], "congelado": False}))
        (u / "hermes-pantalla.service").write_text("")   # lo que crea pantalla.sh
    def tearDown(self): os.environ["HOME"] = str(REAL); self.t.cleanup()
    def nuevos(self):
        base = json.loads(self.estado.read_text())["base"]["units"]; return set(self.a.snapshot()["units"]) - set(base)
    def test_sin_aceptar_es_alarma_y_aceptado_no(self):
        self.assertEqual(self.nuevos(), {"hermes-pantalla.service"})   # el riesgo encontrado: alarma grave
        r = subprocess.run([sys.executable, "-I", str(ACEPTAR), "hermes-pantalla.service"], env=dict(os.environ), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(self.nuevos(), set())
        st = json.loads(self.estado.read_text()); self.assertEqual(st["avisados"], ["previo"]); self.assertIs(st["congelado"], False); self.assertEqual(st["base"]["config"], "x")
        r = subprocess.run([sys.executable, "-I", str(ACEPTAR), "hermes-pantalla.service"], env=dict(os.environ), capture_output=True, text=True)
        self.assertIn("ya estaba", r.stdout)
    def test_nombre_invalido_no_toca(self):
        antes = self.estado.read_text()
        r = subprocess.run([sys.executable, "-I", str(ACEPTAR), "../x"], env=dict(os.environ), capture_output=True, text=True)
        self.assertEqual(r.returncode, 2); self.assertEqual(self.estado.read_text(), antes)

if __name__ == "__main__": unittest.main(verbosity=1)
