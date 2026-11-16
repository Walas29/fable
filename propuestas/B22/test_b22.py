"""Pruebas de B22: detector de red y comportamiento de responder() parcheado (extraído del jarvis_voz.py REAL, con dobles)."""
import ast, contextlib, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import jarvis_red, aplicar_red
REAL = Path.home() / ".openjarvis/jarvis_voz.py"
def original():
    """El jarvis_voz.py SIN B22: el real si aún no está instalado; si ya lo está, el del respaldo pre-B22 más reciente."""
    t = REAL.read_text(encoding="utf-8")
    if aplicar_red.MARCA not in t: return t
    import tarfile
    bak = sorted((Path.home() / ".claude/backups").glob("jarvis.*.pre-B22.tar.gz"))[-1]
    with tarfile.open(bak) as tf: return tf.extractfile("jarvis_voz.py").read().decode("utf-8")

class Red(unittest.TestCase):
    def setUp(self): jarvis_red._cache.update(t=-1e9, ok=True)
    def test_con_y_sin_red(self):
        class C:  # conexión de mentira
            def close(self): pass
        self.assertTrue(jarvis_red.hay_internet(forzar=True, conectar=lambda d, t: C()))
        def falla(d, t): raise OSError("sin red")
        self.assertFalse(jarvis_red.hay_internet(forzar=True, conectar=falla))
    def test_cache_corta_sin_red(self):
        n = []
        def falla(d, t): n.append(1); raise OSError
        jarvis_red.hay_internet(forzar=True, conectar=falla, reloj=lambda: 100.0); k = len(n)
        jarvis_red.hay_internet(conectar=falla, reloj=lambda: 105.0); self.assertEqual(len(n), k)       # dentro de 10 s: caché
        jarvis_red.hay_internet(conectar=falla, reloj=lambda: 111.0); self.assertGreater(len(n), k)     # pasado: vuelve a mirar

class HermesMudo(Exception):
    def __init__(self, s): self.segundos = s

def responder_parcheado(red, hermes):
    src = aplicar_red.transformar(original())
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "responder")
    llamadas = {"hermes": 0, "local": [], "dicho": []}
    def ejecutar(*a, **k):
        llamadas["hermes"] += 1
        if hermes == "mudo": raise HermesMudo(300)
        return "respuesta de hermes"
    class J:
        def ask(self, t, agent=None, tools=None): llamadas["local"].append(agent); return "respuesta local"
    g = {"_orden_de_tarea": lambda *a: None, "PALABRAS_ACCION": (), "PALABRAS_CAPACIDAD": (), "PALABRAS_WEB": ("busca",),
         "CONTEXTO_ACCION": "", "CONTEXTO_PRECISION": "", "LOCK": contextlib.nullcontext(), "j": J(), "_con_arbitro": lambda p, d: p,
         "hermes_cliente": type("HC", (), {"configurado": staticmethod(lambda: True), "preguntar": staticmethod(lambda *a, **k: "simple")}),
         "hermes_runs": type("HR", (), {"ejecutar": staticmethod(ejecutar), "HermesMudo": HermesMudo}),
         "jarvis_red": type("JR", (), {"hay_internet": staticmethod(lambda forzar=False: red())}), "print": lambda *a, **k: None}
    exec(compile(ast.Module([fn], []), "responder", "exec"), g)
    return g["responder"], llamadas

class Responder(unittest.TestCase):
    def test_sin_internet_va_directo_al_local(self):
        r, ll = responder_parcheado(lambda: False, "ok")
        self.assertEqual(r("busca el clima", decir=ll["dicho"].append), ("respuesta local", "local"))
        self.assertEqual(ll["hermes"], 0); self.assertEqual(ll["local"], ["simple"])   # sin red tampoco intenta la web
        self.assertTrue(any("internet" in d for d in ll["dicho"]))
    def test_con_internet_sigue_hermes(self):
        r, ll = responder_parcheado(lambda: True, "ok")
        self.assertEqual(r("hola"), ("respuesta de hermes", "hermes")); self.assertEqual(ll["local"], [])
    def test_mudo_y_se_cayo_internet_responde_local(self):
        estados = iter([True, False])
        r, ll = responder_parcheado(lambda: next(estados), "mudo")
        self.assertEqual(r("hola"), ("respuesta local", "local")); self.assertEqual(ll["hermes"], 1)
    def test_mudo_con_internet_mantiene_b14(self):
        r, ll = responder_parcheado(lambda: True, "mudo")
        txt, origen = r("hola"); self.assertEqual(origen, "jarvis"); self.assertIn("5 minutos", txt); self.assertEqual(ll["local"], [])
    def test_instalado_es_exactamente_lo_previsto(self):
        if aplicar_red.MARCA in REAL.read_text(encoding="utf-8"):
            self.assertEqual(REAL.read_text(encoding="utf-8"), aplicar_red.transformar(original()))
    def test_no_se_aplica_dos_veces(self):
        t = aplicar_red.transformar(original())
        with self.assertRaises(ValueError): aplicar_red.transformar(t)

if __name__ == "__main__": unittest.main(verbosity=1)
