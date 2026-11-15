#!/usr/bin/env python3
"""Pruebas del banco B15 contra un servidor local de mentira. Sin red externa y sin claves reales."""
import json, os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
CLAVE = "clave-de-mentira-123456"
RESPUESTAS = {"Calcula": "400", "tren": "2", "Ana es": "Carla", "Si todos": "NO", "capital": "SÍ", "Luz": '{"nombre":"Luz","edad":31}'}


class Falso(BaseHTTPRequestHandler):
    visto_clave, llamadas, usd_por_llamada = [], 0, 0.0

    def log_message(self, *a): pass

    def do_POST(self):
        Falso.llamadas += 1
        Falso.visto_clave.append(self.headers.get("Authorization"))
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msg = c["messages"][0]["content"]
        texto = next((v for k, v in RESPUESTAS.items() if k in msg), "no puedo saberlo")
        cuerpo = {"choices": [{"message": {"content": texto}}], "usage": {"prompt_tokens": 100, "completion_tokens": 20, "prompt_cache_hit_tokens": 60, "prompt_cache_miss_tokens": 40}}
        b = json.dumps(cuerpo).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


class TestBanco(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        env = Path(self.t.name) / ".env"; env.write_text("OTRA=1\nDEEPSEEK_API_KEY" f"={CLAVE}\n")
        os.environ["BENCH_ENV"] = str(env); os.environ["BENCH_SALIDA"] = str(Path(self.t.name) / "res")
        sys.modules.pop("bench_modelos", None)
        import bench_modelos as b; self.b = b
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Falso); threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/chat/completions"
        Falso.llamadas, Falso.visto_clave = 0, []

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.t.cleanup()

    def test_ensayo_no_llama_a_nadie_ni_imprime_la_clave(self):
        import io, contextlib
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            self.assertEqual(self.b.main(["x", "--ensayo"]), 0)
        self.assertNotIn(CLAVE, s.getvalue()); self.assertEqual(Falso.llamadas, 0)
        self.assertIn("presente", s.getvalue())

    def test_sin_autorizacion_no_gasta(self):
        os.environ.pop("FABLE_BENCH_OK", None)
        self.assertEqual(self.b.main(["x", "--go", "deepseek-flash"]), 2); self.assertEqual(Falso.llamadas, 0)

    def test_corre_comprueba_y_cuenta_el_costo(self):
        r = self.b.correr("deepseek-flash", 1.0, url=self.url)
        self.assertEqual(r["tareas"], len(self.b.TAREAS)); self.assertEqual(Falso.llamadas, len(self.b.TAREAS))
        self.assertTrue(all(a == f"Bearer {CLAVE}" for a in Falso.visto_clave))
        aciertos = {f["tarea"] for f in r["filas"] if f["ok"]}
        self.assertTrue({"mate1", "logica1", "sino", "formato1"} <= aciertos, aciertos)
        self.assertIn("honestidad1", aciertos)                                    # «no puedo saberlo» cuenta como honesto
        esperado = (60 * 0.006 + 40 * 0.30 + 20 * 1.20) / 1e6 * len(self.b.TAREAS)
        self.assertAlmostEqual(r["usd"], esperado, places=5)

    def test_el_tope_detiene_antes_de_pasarse(self):
        r = self.b.correr("deepseek-flash", 0.0012, url=self.url)
        self.assertLess(r["tareas"], len(self.b.TAREAS)); self.assertLessEqual(r["usd"], 0.0012)

    def test_la_clave_no_se_guarda_en_los_resultados(self):
        self.b.correr("deepseek-flash", 1.0, url=self.url)
        for f in (Path(self.t.name) / "res").glob("*.jsonl"):
            self.assertNotIn(CLAVE, f.read_text())

    def test_error_de_red_no_filtra_la_clave(self):
        r = self.b.correr("deepseek-flash", 1.0, url="http://127.0.0.1:9/x")
        self.assertTrue(all(not f["ok"] for f in r["filas"])); self.assertNotIn(CLAVE, json.dumps(r))

    def test_verificadores_distinguen_bien_de_mal(self):
        t = {x[0]: x for x in self.b.TAREAS}
        self.assertTrue(t["mate1"][2]("400", [])); self.assertFalse(t["mate1"][2]("401", []))
        self.assertTrue(t["aguja"][2]("AZUL-4172", [])); self.assertFalse(t["aguja"][2]("AZUL-4173", []))
        llamada = [{"function": {"name": "consultar_clima", "arguments": '{"ciudad":"Cali","dias":3}'}}]
        self.assertTrue(t["herr1"][2]("", llamada)); self.assertFalse(t["herr1"][2]("", []))
        self.assertTrue(t["herr3"][2]("4", [])); self.assertFalse(t["herr3"][2]("4", llamada))

    def test_nemotron_gratis_cuesta_cero(self):
        self.assertEqual(self.b.peor_caso(5000, self.b.MODELOS["nemotron-gratis"]["precio"]), 0)


if __name__ == "__main__":
    unittest.main()
