#!/usr/bin/env python3
"""Pruebas de B16 (motor de Jarvis conmutable). Solo copias y un servidor local de mentira; no toca ~/.hermes."""
import json, os, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import motor_parche as mp  # noqa: E402

REAL = Path.home() / ".hermes" / "config.yaml"
ORIGINAL = REAL.read_text(encoding="utf-8")          # solo lectura
MTIME = REAL.stat().st_mtime_ns
CLAVE = "clave-de-mentira-abcdef"


class TestParche(unittest.TestCase):
    def setUp(self):
        if mp.estado(ORIGINAL) != "gratis":
            self.skipTest("el config real no está en modo gratis")

    def test_ida_y_vuelta_exacta(self):
        d = mp.cambiar(ORIGINAL, "deepseek")
        self.assertEqual(mp.estado(d), "deepseek")
        self.assertEqual(mp.comprobar(d, "deepseek", ORIGINAL), [])
        g = mp.cambiar(d, "gratis")
        self.assertEqual(g, ORIGINAL)
        self.assertEqual(mp.comprobar(g, "gratis", ORIGINAL), [])

    def test_solo_cambian_tres_claves_y_el_principal_sigue_gratis(self):
        a, b = mp.cargar_yaml(ORIGINAL), mp.cargar_yaml(mp.cambiar(ORIGINAL, "deepseek"))
        self.assertEqual({k for k in set(a) | set(b) if a.get(k) != b.get(k)}, {"fallback_providers", "providers", "platforms"})
        self.assertEqual(a["model"], b["model"]); self.assertTrue(b["model"]["default"].endswith(":free"))
        self.assertEqual(a["providers"]["groq"], b["providers"]["groq"])
        self.assertEqual(a["providers"]["openrouter"], b["providers"]["openrouter"])
        self.assertIs(b["platforms"]["telegram"]["enabled"], False)
        self.assertEqual(b["platforms"]["api_server"], {"extra": {"model_routes": {"hermes-agent": {"model": "deepseek-flash", "provider": "deepseek"}}}})

    def test_respaldo_todos_gratis_y_de_ventana_grande(self):
        b = mp.cargar_yaml(mp.cambiar(ORIGINAL, "deepseek"))
        self.assertEqual([f["model"] for f in b["fallback_providers"]],
                         ["nvidia/nemotron-3-ultra-550b-a55b:free", "nvidia/nemotron-3.5-lightning:free"])
        self.assertTrue(all(f["model"].endswith(":free") and "groq" not in f["provider"] for f in b["fallback_providers"]))

    def test_doble_aplicacion_y_estado_mixto_abortan(self):
        d = mp.cambiar(ORIGINAL, "deepseek")
        with self.assertRaises(ValueError):
            mp.cambiar(d, "deepseek")
        with self.assertRaises(ValueError):
            mp.cambiar(ORIGINAL, "gratis")
        medio = ORIGINAL.replace(mp.HUNKS[2][1], mp.HUNKS[2][2], 1)        # solo un bloque puesto
        self.assertEqual(mp.estado(medio), "mixto")

    def test_comprobar_detecta_un_principal_de_pago(self):
        malo = mp.cambiar(ORIGINAL, "deepseek").replace('default: "nvidia/nemotron-3-ultra-550b-a55b:free"', 'default: "deepseek-flash"', 1)
        self.assertTrue(any("principal" in m for m in mp.comprobar(malo, "deepseek")))

    def test_sin_secretos_en_el_diff(self):
        import difflib, re
        d = "".join(difflib.unified_diff(ORIGINAL.splitlines(True), mp.cambiar(ORIGINAL, "deepseek").splitlines(True)))
        self.assertFalse(re.search(r"(sk-[A-Za-z0-9]{8}|gsk" r"_|AI" r"za|_KEY" r"=\S{8,})", d))

    def test_el_validador_v24_lo_acepta_con_aviso_de_pago(self):
        with tempfile.TemporaryDirectory() as t:
            c = Path(t) / "config.yaml"; c.write_text(mp.cambiar(ORIGINAL, "deepseek"))
            r = subprocess.run(["/usr/bin/python3", "-I", str(AQUI.parent / "config-validator" / "validate.py"), "--sin-buzon", "--sin-log"],
                               env=dict(os.environ, HERMES_CONFIG=str(c), CV_BUZON="", CV_LOG="/dev/null", CV_ESTADO=""), capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-600:])
            self.assertIn("RUTA DE PAGO autorizada por Walter", r.stderr)
            self.assertNotIn("  - FALLO", r.stderr)


class Falso(BaseHTTPRequestHandler):
    cuerpo, visto = {}, []

    def log_message(self, *a): pass

    def do_GET(self):
        Falso.visto.append(self.headers.get("Authorization"))
        b = json.dumps(Falso.cuerpo).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


class TestSaldo(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.env = Path(self.t.name) / ".env"; self.env.write_text(f"OTRA=1\nDEEPSEEK_API_KEY" f"={CLAVE}\n")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Falso); threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        Falso.visto = []

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); self.t.cleanup()

    def saldo(self, url=None, env=None):
        r = subprocess.run([sys.executable, "-B", str(AQUI / "saldo_deepseek.py")], capture_output=True, text=True,
                           env=dict(os.environ, SALDO_ENV=str(env or self.env), SALDO_URL=url or f"http://127.0.0.1:{self.srv.server_address[1]}/user/balance"))
        self.assertNotIn(CLAVE, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def test_lee_el_saldo_en_dolares_y_manda_la_clave_solo_en_la_cabecera(self):
        Falso.cuerpo = {"is_available": True, "balance_infos": [{"currency": "CNY", "total_balance": "9.00"}, {"currency": "USD", "total_balance": "3.81"}]}
        s = self.saldo()
        self.assertEqual((s["ok"], s["disponible"], s["usd"]), (True, True, 3.81))
        self.assertEqual(Falso.visto, [f"Bearer {CLAVE}"])

    def test_sin_saldo(self):
        Falso.cuerpo = {"is_available": False, "balance_infos": [{"currency": "USD", "total_balance": "0.00"}]}
        s = self.saldo(); self.assertEqual((s["disponible"], s["usd"]), (False, 0.0))

    def test_sin_clave_o_sin_red_no_revienta_ni_filtra(self):
        vacio = Path(self.t.name) / "vacio.env"; vacio.write_text("OTRA=1\n")
        self.assertEqual(self.saldo(env=vacio)["ok"], False)
        s = self.saldo(url="http://127.0.0.1:9/x"); self.assertEqual((s["ok"], s["usd"]), (False, None))


class TestMotorSh(unittest.TestCase):
    """motor.sh en modo de prueba (no reinicia nada ni toca el auditor), sobre una copia."""

    def setUp(self):
        if mp.estado(ORIGINAL) != "gratis":
            self.skipTest("el config real no está en modo gratis")
        self.t = tempfile.TemporaryDirectory()
        self.c = Path(self.t.name) / "config.yaml"; self.c.write_text(ORIGINAL); os.chmod(self.c, 0o600)
        self.env = dict(os.environ, MOTOR_CONFIG=str(self.c), MOTOR_BAK_DIR=str(Path(self.t.name) / "bak"), MOTOR_PRUEBA="1")

    def tearDown(self):
        self.t.cleanup()

    def sh(self, *a, **extra):
        return subprocess.run(["bash", str(AQUI.parent.parent / "motor.sh"), *a], env=dict(self.env, **extra), capture_output=True, text=True)

    def test_sin_autorizacion_no_cambia(self):
        r = self.sh("deepseek"); self.assertEqual(r.returncode, 2); self.assertEqual(self.c.read_text(), ORIGINAL)

    def test_ida_vuelta_respaldos_y_permisos(self):
        r = self.sh("deepseek", FABLE_B16_OK="1"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("deepseek", self.sh("estado").stdout)
        self.assertEqual(oct(self.c.stat().st_mode & 0o777), "0o600")
        self.assertIn("Ya está", self.sh("deepseek", FABLE_B16_OK="1").stdout)
        r = self.sh("gratis", FABLE_B16_OK="1"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.c.read_text(), ORIGINAL)
        self.assertEqual(len(list((Path(self.t.name) / "bak").glob("config.yaml.*"))), 2)

    def test_config_a_medias_no_se_toca(self):
        self.c.write_text(ORIGINAL.replace(mp.HUNKS[2][1], mp.HUNKS[2][2], 1)); antes = self.c.read_text()
        r = self.sh("deepseek", FABLE_B16_OK="1"); self.assertEqual(r.returncode, 3); self.assertEqual(self.c.read_text(), antes)


class TestProduccionIntacta(unittest.TestCase):
    def test_no_se_toco_el_config_real(self):
        self.assertEqual(REAL.stat().st_mtime_ns, MTIME)


if __name__ == "__main__":
    unittest.main()
