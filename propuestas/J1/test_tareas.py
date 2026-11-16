"""Los verificadores distinguen bien de mal (sin modelos, sin red)."""
import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); import tareas as t
FABLE = Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
    def setUp(self): self.d = tempfile.TemporaryDirectory(); self.w = Path(self.d.name); t.preparar(self.w, FABLE)
    def tearDown(self): self.d.cleanup()
    def test_depuracion(self):
        self.assertFalse(t.verificar("depuracion", self.w)[0])
        (self.w / "calc.py").write_text((self.w / "calc.py").read_text().replace("len(xs) + 1", "len(xs)")); self.assertTrue(t.verificar("depuracion", self.w)[0])
    def test_programacion(self):
        self.assertFalse(t.verificar("programacion", self.w)[0])
        (self.w / "primos.py").write_text("def es_primo(n):\n    return n > 1 and all(n % k for k in range(2, int(n**0.5) + 1))\n")
        (self.w / "test_primos.py").write_text("import unittest\nfrom primos import es_primo\nclass T(unittest.TestCase):\n" + "".join(f"    def test_{i}(self): self.assertTrue(es_primo({p}))\n" for i, p in enumerate([2,3,5,7,11,13])))
        self.assertTrue(t.verificar("programacion", self.w)[0])
    def test_analisis(self):
        (self.w / "por_mes.json").write_text(json.dumps({"2026-09": 120.99, "2026-10": 63.75, "2026-11": 199.98})); self.assertTrue(t.verificar("analisis", self.w)[0])
        (self.w / "por_mes.json").write_text(json.dumps({"2026-09": 121})); self.assertFalse(t.verificar("analisis", self.w)[0])
    def test_documentacion(self):
        (self.w / "resumen.md").write_text("# R\n" + "".join(f"- punto {i} bubblewrap\n" for i in range(5)) + "- no cubre computer_use\n"); self.assertTrue(t.verificar("documentacion", self.w)[0])
        (self.w / "resumen.md").write_text("# R\n- uno\n"); self.assertFalse(t.verificar("documentacion", self.w)[0])
    def test_metricas(self):
        log = self.w / "a.log"; log.write_text("x API call #1: model=deepseek-flash provider=deepseek in=1000 out=50 total=1050 latency=2.5s cache=800/1000 (80%)\n"
                                                "y tool delegate_task completed (3s)\nz API call #1: model=nvidia/nemotron-3.5-lightning:free provider=openrouter in=500 out=20 total=520 latency=1.0s cache=0/500\n")
        m = t.metricas(log); self.assertEqual(m["delegaciones"], 1); self.assertEqual(m["modelos"]["deepseek-flash"]["cache"], 800); self.assertEqual(len(m["modelos"]), 2)
if __name__ == "__main__": unittest.main()
