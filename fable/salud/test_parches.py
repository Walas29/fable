import shutil, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import parches

class T(unittest.TestCase):
    def setUp(self):
        self.h = Path(tempfile.mkdtemp())
        d = self.h / ".config/systemd/user/hermes-gateway.service.d"; d.mkdir(parents=True)
        (d / "b21-encierro.conf").write_text("x"); (d / "zz-pantalla-propia.conf").write_text("x")
        (self.h / ".hermes/scripts").mkdir(parents=True)
        (self.h / ".hermes/config.yaml").write_text("a: 1\n  # >>> E5 inicio\n  # >>> E6 inicio\n")
        (self.h / ".hermes/scripts/auditor.py").write_text("def _crontab_huella():  # FABLE E1: crontab ilegible dentro del encierro\n")
        (self.h / ".openjarvis").mkdir()
        (self.h / ".openjarvis/jarvis_voz.py").write_text("import jarvis_red  # B22\n_devolver_por_nombre(n)\n")
        self.v = lambda h: "7.3.1"
    def tearDown(self): shutil.rmtree(self.h)
    def r(self): return parches.revisar(self.h, version_edge=self.v)
    def test_todo_puesto(self): self.assertEqual(self.r(), [])
    def test_update_pisa_config(self):
        (self.h / ".hermes/config.yaml").write_text("a: 1\n")
        self.assertEqual(self.r(), ["E5 subagentes gratis", "E6 visión de Hermes"])
    def test_jarvis_reemplazado(self):
        (self.h / ".openjarvis/jarvis_voz.py").write_text("print(1)\n")
        self.assertEqual(self.r(), ["B22 modo sin internet", "B23 audio de Chrome"])
    def test_edge_vuelve_a_727(self):
        self.v = lambda h: "7.2.7"; self.assertEqual(self.r(), ["B24 voz de Hermes"])
    def test_edge_desconocido_no_alarma(self):
        self.v = lambda h: None; self.assertEqual(self.r(), [])
    def test_dropins_y_auditor(self):
        (self.h / ".config/systemd/user/hermes-gateway.service.d/b21-encierro.conf").unlink()
        (self.h / ".hermes/scripts/auditor.py").write_text("original\n")
        self.assertEqual(self.r(), ["E1 encierro de Hermes", "parche E1 del vigilante"])
    def test_cada_falta_dice_como_reponer(self):
        for k in ["E1 encierro de Hermes", "E2 pantalla propia", "E5 subagentes gratis", "E6 visión de Hermes",
                  "B22 modo sin internet", "B23 audio de Chrome", "B24 voz de Hermes", "parche E1 del vigilante"]:
            self.assertIn(k, parches.REPONER)

if __name__ == "__main__":
    unittest.main()
