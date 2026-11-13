#!/usr/bin/env python3
"""Pruebas de B7 (salud_fable_jarvis.py). Sin tocar producción: buzón, estado e informes en temporal."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import salud_fable_jarvis as b7  # noqa: E402

AT = [("ATENCIÓN", "771 elementos con o+w")]
CR = [("CRÍTICO", "hermes-gateway: failed")]


class TestDecidir(unittest.TestCase):
    def test_primer_atencion_avisa_y_luego_no_repite(self):
        a, m, e = b7.decidir({}, "ATENCIÓN", AT, 1000)
        self.assertEqual((a, m), (True, "nuevo"))
        a2, m2, _ = b7.decidir(e, "ATENCIÓN", AT, 1000 + 86400 * 3)
        self.assertEqual((a2, m2), (False, "ya-avisado"))

    def test_numeros_que_cambian_no_son_hallazgo_nuevo(self):
        _, _, e = b7.decidir({}, "ATENCIÓN", [("ATENCIÓN", "harness PID 123 (9 MB, 2 h 3 min)")], 0)
        a, _, _ = b7.decidir(e, "ATENCIÓN", [("ATENCIÓN", "harness PID 4567 (11 MB, 3 h 40 min)")], 3600)
        self.assertFalse(a)

    def test_hallazgo_nuevo_avisa(self):
        _, _, e = b7.decidir({}, "ATENCIÓN", AT, 0)
        a, m, _ = b7.decidir(e, "ATENCIÓN", AT + [("ATENCIÓN", "RAM baja")], 60)
        self.assertEqual((a, m), (True, "nuevo"))

    def test_critico_recuerda_cada_6h(self):
        _, _, e = b7.decidir({}, "CRÍTICO", CR, 0)
        self.assertFalse(b7.decidir(e, "CRÍTICO", CR, 6 * 3600 - 1)[0])
        a, m, _ = b7.decidir(e, "CRÍTICO", CR, 6 * 3600)
        self.assertEqual((a, m), (True, "recordatorio"))

    def test_vuelta_a_ok_avisa_una_vez(self):
        _, _, e = b7.decidir({}, "CRÍTICO", CR, 0)
        a, m, e2 = b7.decidir(e, "OK", [], 100)
        self.assertEqual((a, m), (True, "recuperado"))
        self.assertFalse(b7.decidir(e2, "OK", [], 200)[0])

    def test_ok_desde_cero_no_avisa(self):
        self.assertFalse(b7.decidir({}, "OK", [], 0)[0])

    def test_texto_corto_para_voz(self):
        muchos = [("ATENCIÓN", f"cosa {i}") for i in range(9)] + CR
        t = b7.texto_aviso("CRÍTICO", "nuevo", muchos, None)
        self.assertTrue(t.splitlines()[1].startswith("- CRÍTICO"))  # lo crítico primero
        self.assertIn("y 5 más", t)
        self.assertLessEqual(len(t.splitlines()), 1 + b7.MAX_ITEMS_VOZ + 1)


FALSO = '''
class Informe:
    def __init__(s, h): s.hallazgos = h
    @property
    def estado(s):
        n = {x for x, _ in s.hallazgos}
        return "CRÍTICO" if "CRÍTICO" in n else "ATENCIÓN" if "ATENCIÓN" in n else "OK"
import json, os
def chequear():
    return Informe([tuple(x) for x in json.loads(open(os.environ["B7_FALSO"]).read())])
def renderizar(inf, ahora, seg):
    return "# informe falso\\n"
'''


class TestPuntaAPunta(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory(); self.t = Path(self._t.name)
        (self.t / "salud").mkdir(); (self.t / "salud" / "chequeo.py").write_text(FALSO)
        self.env = {**os.environ, "FABLE_SALUD_DIR": str(self.t / "salud"), "FABLE_B7_BUZON": str(self.t / "buzon"),
                    "FABLE_B7_INFORMES": str(self.t / "informes"), "FABLE_B7_ESTADO": str(self.t / "estado.json"),
                    "B7_FALSO": str(self.t / "hallazgos.json")}

    def tearDown(self):
        self._t.cleanup()

    def correr(self, hallazgos):
        (self.t / "hallazgos.json").write_text(json.dumps(hallazgos))
        p = subprocess.run([sys.executable, str(AQUI / "salud_fable_jarvis.py")], env=self.env,
                           capture_output=True, text=True, timeout=60)
        buzon = sorted((self.t / "buzon").glob("*.txt")) if (self.t / "buzon").exists() else []
        return p.returncode, p.stdout, buzon

    def test_secuencia_real_de_una_jornada(self):
        rc, out, bz = self.correr([["OK", "RAM"], ["ATENCIÓN", "B1 latente"]])
        self.assertEqual(rc, 0); self.assertEqual(len(bz), 1); self.assertIn("aviso=sí (nuevo)", out)
        self.assertTrue(list((self.t / "informes").glob("*-b7.md")))  # guarda el informe al avisar
        rc, out, bz = self.correr([["OK", "RAM"], ["ATENCIÓN", "B1 latente"]])
        self.assertEqual(len(bz), 1); self.assertIn("ya-avisado", out)
        # El buzón usa minutos en el nombre: limpiar para contar avisos nuevos sin choque de nombre
        for f in bz: f.unlink()
        rc, out, bz = self.correr([["CRÍTICO", "gateway caído"], ["ATENCIÓN", "B1 latente"]])
        self.assertEqual(len(bz), 1); self.assertIn("CRÍTICO", bz[0].read_text())
        for f in bz: f.unlink()
        rc, out, bz = self.correr([["OK", "todo"]])
        self.assertEqual(len(bz), 1); self.assertIn("volvió a OK", bz[0].read_text())

    def test_chequeo_ausente_es_critico_y_no_revienta(self):
        (self.t / "salud" / "chequeo.py").unlink()
        rc, out, bz = self.correr([])
        self.assertEqual(rc, 0); self.assertEqual(len(bz), 1)
        self.assertIn("no pudo correr", bz[0].read_text())

    def test_buzon_no_escribible_no_guarda_estado(self):
        (self.t / "buzon").write_text("soy un archivo, no un directorio")
        rc, _, _ = self.correr([["ATENCIÓN", "algo"]])
        self.assertEqual(rc, 1); self.assertFalse((self.t / "estado.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=1)
