"""Pruebas del parche E5 sobre configs de mentira."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); import subagentes_parche as p
BASE = 'model:\n  default: "x"\ndelegation:\n  max_iterations: 250\n  # model: "comentado"\nterminal:\n  timeout: 120\n'

class Parche(unittest.TestCase):
    def test_ida_y_vuelta_exacta(self):
        n = p.aplicar(BASE); self.assertEqual(p.estado(n), "puesto"); self.assertEqual(p.quitar(n), BASE)
        d = p.cargar_estricto(n)["delegation"]; self.assertEqual(d["model"], p.HIJOS["model"]); self.assertEqual(d["max_iterations"], 250)
        self.assertEqual(d["fallback_providers"][-1]["provider"], "deepseek")   # último respaldo: nunca sin modelo
    def test_no_pisa_modelo_propio(self):
        with self.assertRaises(ValueError): p.aplicar(BASE.replace("  max_iterations: 250\n", "  max_iterations: 250\n  model: y\n"))
    def test_sin_delegation_o_repetida(self):
        with self.assertRaises(ValueError): p.aplicar('model:\n  default: "x"\n')
        with self.assertRaises(ValueError): p.aplicar(BASE + "delegation:\n  a: 1\n")
    def test_marcas_dañadas_rechaza(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "c.yaml"; f.write_text(BASE.replace("delegation:\n", "delegation:\n" + p.INI + "\n"))
            r = subprocess.run([sys.executable, "-I", p.__file__, "aplicar", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 3); self.assertIn(p.INI, f.read_text())
    def test_escribe_y_conserva_permisos(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "c.yaml"; f.write_text(BASE); os.chmod(f, 0o600)
            self.assertEqual(p.main(["x", "aplicar", str(f)]), 0); self.assertEqual(f.stat().st_mode & 0o777, 0o600)
            self.assertEqual(p.main(["x", "aplicar", str(f)]), 0)   # ya estaba: no duplica
            self.assertEqual(f.read_text().count(p.INI), 1); self.assertEqual(p.main(["x", "quitar", str(f)]), 0); self.assertEqual(f.read_text(), BASE)

if __name__ == "__main__": unittest.main(verbosity=1)
