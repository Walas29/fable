#!/usr/bin/env python3
"""Pruebas de B14 (plazo ante un Hermes mudo + árbitro en Jarvis). Sin red externa, sin tocar ~/.openjarvis ni ~/.hermes.

El hermes_runs.py de B14 se ejecuta de verdad contra un Hermes de mentira en un puerto local que imita al real:
manda ": keepalive" aunque el modelo no conteste. Ejecutar con el Python de Jarvis (tiene httpx):
    ~/.openjarvis/src/.venv/bin/python test_b14.py
"""
import ast
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ORIGINAL = AQUI.parent.parent / "jarvis"          # copia fiel de producción (para hermes_cliente.py)


class Falso(BaseHTTPRequestHandler):
    """Hermes de mentira. `guion` = lista de pasos: ("latidos", segundos) | ("evento", dict)."""
    guion, paradas, permisos = [], [], []
    seguir = threading.Event()

    def log_message(self, *a):
        pass

    def _json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
        if self.path == "/v1/runs":
            return self._json({"run_id": "r1"})
        if self.path.endswith("/stop"):
            Falso.paradas.append(time.monotonic()); Falso.seguir.set()
            return self._json({"ok": True})
        if self.path.endswith("/approval"):
            Falso.permisos.append(cuerpo.get("choice")); Falso.seguir.set()
            return self._json({"ok": True})
        self._json({})

    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        try:
            for paso, valor in Falso.guion:
                if paso == "latidos":                       # el modelo no contesta; el servidor sigue vivo
                    fin = time.monotonic() + valor
                    while time.monotonic() < fin and not Falso.seguir.is_set():
                        self.wfile.write(b": keepalive\n\n"); self.wfile.flush(); time.sleep(0.1)
                    if Falso.seguir.is_set() and Falso.paradas:
                        return
                else:
                    self.wfile.write(f"data: {json.dumps(valor)}\n\n".encode()); self.wfile.flush()
                    if valor.get("event") == "approval.request":
                        Falso.seguir.clear(); Falso.seguir.wait(10); Falso.seguir.clear()
        except (BrokenPipeError, ConnectionResetError):
            pass


def cargar_runs(puerto, aviso, maximo):
    """Importa el hermes_runs.py de B14 con un HOME temporal y los plazos pedidos."""
    tmp = tempfile.mkdtemp()
    (Path(tmp) / ".openjarvis").mkdir()
    (Path(tmp) / ".openjarvis" / "hermes.env").write_text(
        f"HERMES_API_URL=http://127.0.0.1:{puerto}/v1\nHERMES_API_KEY" "=clave-de-prueba\n"
        f"HERMES_SILENCIO_AVISO={aviso}\nHERMES_SILENCIO_MAXIMO={maximo}\n")
    casa = os.environ["HOME"]; os.environ["HOME"] = tmp
    try:
        for m in ("hermes_cliente", "hermes_runs"):
            sys.modules.pop(m, None)
        sys.path[:0] = [str(AQUI), str(ORIGINAL)]           # B14 primero; hermes_cliente sale de la copia fiel
        import hermes_runs
        return hermes_runs
    finally:
        os.environ["HOME"] = casa
        del sys.path[:2]


try:
    import httpx  # noqa: F401
    HAY_HTTPX = True
except ImportError:
    HAY_HTTPX = False


@unittest.skipUnless(HAY_HTTPX, "sin httpx: ejecutar con el Python de Jarvis")
class TestPlazoDeSilencio(unittest.TestCase):
    def setUp(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Falso)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        Falso.paradas, Falso.permisos = [], []
        Falso.seguir = threading.Event()
        self.dicho = []

    def tearDown(self):
        Falso.seguir.set(); self.srv.shutdown(); self.srv.server_close()

    def correr(self, guion, aviso=0.4, maximo=1.2, pedir_permiso=None):
        Falso.guion = guion
        hr = cargar_runs(self.srv.server_address[1], aviso, maximo)
        t0 = time.monotonic()
        try:
            return hr, hr.ejecutar("haz algo", sesion="prueba", al_progreso=self.dicho.append, pedir_permiso=pedir_permiso), time.monotonic() - t0
        except Exception as e:  # noqa: BLE001
            return hr, e, time.monotonic() - t0

    def test_hermes_mudo_se_detiene_y_se_avisa(self):
        """El caso del 13 nov: latidos sin fin y ningún evento. Antes: espera indefinida."""
        hr, res, seg = self.correr([("latidos", 30)])
        self.assertIsInstance(res, hr.HermesMudo, res)
        self.assertLess(seg, 4, "debió cortar cerca del plazo (1,2 s), no esperar los 30 s")
        self.assertGreaterEqual(res.segundos, 1)
        self.assertEqual(len(Falso.paradas), 1, "debe mandar stop a Hermes para no dejar el run vivo")
        self.assertEqual(self.dicho.count("Hermes sigue pensando, espero un poco más"), 1)

    def test_original_sin_b14_se_queda_esperando(self):
        """Control negativo: el archivo de producción NO corta (demuestra que la prueba mide lo que dice)."""
        Falso.guion = [("latidos", 3), ("evento", {"event": "run.completed", "output": "tarde"})]
        tmp = tempfile.mkdtemp(); (Path(tmp) / ".openjarvis").mkdir()
        (Path(tmp) / ".openjarvis" / "hermes.env").write_text(
            f"HERMES_API_URL=http://127.0.0.1:{self.srv.server_address[1]}/v1\nHERMES_API_KEY" "=clave-de-prueba\n")
        casa = os.environ["HOME"]; os.environ["HOME"] = tmp
        try:
            for m in ("hermes_cliente", "hermes_runs"):
                sys.modules.pop(m, None)
            sys.path.insert(0, str(ORIGINAL))
            import hermes_runs as viejo
        finally:
            os.environ["HOME"] = casa; sys.path.pop(0)
        t0 = time.monotonic()
        self.assertEqual(viejo.ejecutar("x", sesion="p"), "tarde")
        self.assertGreater(time.monotonic() - t0, 2.5)        # esperó los 3 s enteros: no tiene plazo
        self.assertFalse(hasattr(viejo, "HermesMudo"))

    def test_tarea_larga_pero_viva_no_se_corta(self):
        """Dura más que el plazo, pero hay eventos de trabajo: debe terminar bien."""
        guion = []
        for i in range(5):
            guion += [("latidos", 0.6), ("evento", {"event": "tool.started", "tool": f"paso{i}"})]
        guion += [("evento", {"event": "run.completed", "output": "hecho"})]
        hr, res, seg = self.correr(guion)
        self.assertEqual(res, "hecho")
        self.assertGreater(seg, 2.5)
        self.assertEqual(Falso.paradas, [])

    def test_la_espera_al_permiso_de_walter_no_cuenta(self):
        def walter(ev):
            time.sleep(2.0)                                   # más que el plazo máximo
            return "once"
        hr, res, _ = self.correr([("evento", {"event": "approval.request", "request_id": "a", "command": "x"}),
                                  ("latidos", 0.3), ("evento", {"event": "run.completed", "output": "hecho"})],
                                 pedir_permiso=walter)
        self.assertEqual(res, "hecho"); self.assertEqual(Falso.permisos, ["once"]); self.assertEqual(Falso.paradas, [])

    def test_respuesta_inmediata_sin_avisos(self):
        hr, res, _ = self.correr([("evento", {"event": "run.completed", "output": "ok"})])
        self.assertEqual(res, "ok"); self.assertEqual(self.dicho, [])

    def test_plazos_por_defecto_y_valores_invalidos(self):
        hr = cargar_runs(self.srv.server_address[1], "abc", "-5")
        self.assertEqual((hr.SILENCIO_AVISO, hr.SILENCIO_MAXIMO), (60.0, 300.0))


def funcion_de(archivo, nombre):
    arbol = ast.parse((AQUI / archivo).read_text(encoding="utf-8"))
    nodo = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == nombre)
    return ast.get_source_segment((AQUI / archivo).read_text(encoding="utf-8"), nodo)


class TestJarvisVoz(unittest.TestCase):
    """jarvis_voz.py no se puede importar en pruebas (abre micrófono y modelos): se comprueba por partes."""

    def test_compila_y_solo_cambia_lo_previsto(self):
        import difflib
        nuevo = (AQUI / "jarvis_voz.py").read_text(encoding="utf-8")
        compile(nuevo, "jarvis_voz.py", "exec")
        viejo = (ORIGINAL / "jarvis_voz.py").read_text(encoding="utf-8")
        quitadas = [l[1:] for l in difflib.unified_diff(viejo.splitlines(), nuevo.splitlines(), lineterm="", n=0)
                    if l.startswith("-") and not l.startswith("---")]
        self.assertEqual(len(quitadas), 3, quitadas)            # 2 del permiso y 1 del ejecutar, todas en responder()
        self.assertTrue(all("permiso" in l or "pregunta" in l or "Hermes pide" in l for l in quitadas), quitadas)

    def con_arbitro(self, ruta):
        ns = {"os": os}
        exec(funcion_de("jarvis_voz.py", "_con_arbitro"), ns)
        previo = os.environ.get("FABLE_ARBITRO")
        os.environ["FABLE_ARBITRO"] = ruta
        sys.modules.pop("arbitro", None)
        sys.path[:] = [p for p in sys.path if not p.rstrip("/").endswith("fable/arbitro")]   # sin restos de otra prueba
        try:
            self.preguntas, self.dicho = [], []
            def permiso(evento, decision=None):
                self.preguntas.append(bool(getattr(decision, "riesgo", False))); return "once"
            return ns["_con_arbitro"](permiso, self.dicho.append), permiso
        finally:
            if previo is None:
                os.environ.pop("FABLE_ARBITRO", None)
            else:
                os.environ["FABLE_ARBITRO"] = previo

    def test_con_arbitro_niega_avisa_y_marca_riesgo(self):
        f, _ = self.con_arbitro(str(AQUI.parent.parent / "fable" / "arbitro"))
        import arbitro
        with tempfile.TemporaryDirectory() as t:
            arbitro.REGISTRO_DIR = Path(t)                      # el registro de la prueba no va a la memoria real
            self.assertEqual(f({"command": "cat ~/.hermes/.env"}), "deny")
            self.assertEqual(self.preguntas, [])                # lo prohibido no se pregunta
            self.assertTrue(self.dicho and "prohibido" in self.dicho[0])
            self.assertEqual(f({"command": "rm -rf ~/x"}), "once"); self.assertEqual(self.preguntas, [True])
            self.assertEqual(f({"command": "python3 x.py"}), "once"); self.assertEqual(self.preguntas, [True, False])
            self.assertEqual(len(list(Path(t).glob("*.jsonl"))), 1)

    def test_sin_arbitro_jarvis_pregunta_como_siempre(self):
        f, permiso = self.con_arbitro("/ruta/que/no/existe")
        self.assertIs(f, permiso)
        self.assertEqual(f({"command": "cat ~/.hermes/.env"}), "once")   # igual que hoy: decide Walter

    def test_rama_hermes_mudo_esta_antes_que_la_generica(self):
        fuente = funcion_de("jarvis_voz.py", "responder")
        self.assertLess(fuente.index("except hermes_runs.HermesMudo"), fuente.index("except Exception as e:"))
        self.assertIn('"jarvis"', fuente[fuente.index("except hermes_runs.HermesMudo"):fuente.index("except Exception as e:")])


if __name__ == "__main__":
    unittest.main(verbosity=1)
