#!/usr/bin/env python3
"""Pruebas de B13. Trabajan SOLO sobre copias en un directorio temporal; no escriben en ~/.hermes.

Ejecutar:  python3 test_b13.py
Las pruebas de «código real de Hermes» (TestConElCodigoDeHermes) están DESACTIVADAS por defecto: el lanzador de Hermes
prepara un entorno aislado con descargas (~400 MB, red) en cada ejecución. Se activan con B13_PRUEBAS_HERMES=1.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import b13_parche as bp  # noqa: E402

REAL = Path.home() / ".hermes" / "config.yaml"
ORIGINAL = REAL.read_text(encoding="utf-8")          # solo lectura
VENV = next(iter(glob.glob(str(Path.home() / ".hermes/installs/*/environments/*/venv/bin/python3"))), None)
FUENTE = Path.home() / ".hermes" / "hermes-agent"
ANTES_DEL_TEST = {p: p.stat().st_mtime_ns for p in (REAL, Path.home() / ".hermes/cron/jobs.json", Path.home() / ".hermes/scripts/presencia.py")}


class TestParche(unittest.TestCase):
    def setUp(self):
        if "custom:groq" not in ORIGINAL or "stale_timeout_seconds: 300" in ORIGINAL:
            self.skipTest("el config real ya no está en el estado previo a B13")

    def test_aplica_y_cumple_lo_esperado(self):
        nuevo = bp.parchear(ORIGINAL)
        self.assertEqual(bp.comprobar(nuevo, ORIGINAL), [])

    def test_solo_cambian_las_rutas_previstas(self):
        """Comparación profunda del YAML: ninguna clave fuera de las 8 previstas cambia (más abort_on_summary_failure)."""
        a, b = bp.cargar_yaml(ORIGINAL), bp.parchear(ORIGINAL)
        b = bp.cargar_yaml(b)
        cambios = set()

        def rec(x, y, ruta=()):
            if isinstance(x, dict) and isinstance(y, dict):
                for k in set(x) | set(y):
                    rec(x.get(k, KeyError), y.get(k, KeyError), ruta + (k,))
            elif x != y:
                cambios.add(ruta)
        rec(a, b)
        previstas = {("providers", "openrouter"), ("agent", "api_max_retries"), ("compression", "threshold_tokens"), ("compression", "abort_on_summary_failure"),
                     ("auxiliary", "free_only"), ("auxiliary", "openrouter_model"), ("auxiliary", "compression"),
                     ("fallback_providers",)}
        self.assertEqual(cambios, previstas)

    def test_idempotente_y_no_escribe_si_falla(self):
        nuevo = bp.parchear(ORIGINAL)
        with self.assertRaises(ValueError):
            bp.parchear(nuevo)

    def test_bloque_distinto_aborta_sin_escribir(self):
        with tempfile.TemporaryDirectory() as t:
            cfg = Path(t) / "c.yaml"
            cfg.write_text(ORIGINAL.replace("  threshold: 0.50\n", "  threshold: 0.60\n"))   # H3 ya no coincide
            antes = cfg.read_bytes()
            r = subprocess.run([sys.executable, "-I", str(AQUI / "b13_parche.py"), "--aplicar", str(cfg)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 3)
            self.assertEqual(cfg.read_bytes(), antes)

    def test_sin_secretos_en_el_diff(self):
        import re
        d = bp.diff(ORIGINAL)
        self.assertFalse(re.search(r"(sk-or-|sk-ant-|gsk_[A-Za-z0-9]{8}|AIza|API_KEY=\S{8,}|TOKEN=\S{8,})", d))

    def test_fallback_no_incluye_groq_ni_gemini_ni_modelos_de_pago(self):
        cfg = bp.cargar_yaml(bp.parchear(ORIGINAL))
        for f in cfg["fallback_providers"]:
            self.assertNotIn("groq", f["provider"]); self.assertNotIn("gemini", (f["provider"] + f["model"]).lower())
            self.assertTrue(f["model"].endswith(":free"))
        self.assertTrue(cfg["model"]["default"].endswith(":free"))

    def test_diff_publicado_coincide_con_el_parche(self):
        pub = AQUI / "B13.diff"
        if not pub.exists():
            self.skipTest("B13.diff aún no generado")
        with tempfile.TemporaryDirectory() as t:
            c = Path(t) / "config.yaml"; c.write_text(ORIGINAL)
            r = subprocess.run(["patch", "-s", str(c), str(pub)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(c.read_text(), bp.parchear(ORIGINAL))


class TestEtapas(unittest.TestCase):
    """Aplicación por etapas (auditoría): etapa 1 = H1,H2,H4,H5 (B13_OMITIR=H3); etapa 2 = solo H3 (B13_SOLO=H3)."""

    def setUp(self):
        if "custom:groq" not in ORIGINAL or "stale_timeout_seconds: 300" in ORIGINAL:
            self.skipTest("el config real ya no está en el estado previo a B13")

    def con_entorno(self, texto, **env):
        previo = {k: os.environ.get(k) for k in ("B13_OMITIR", "B13_SOLO")}
        try:
            for k in previo:
                os.environ.pop(k, None)
            os.environ.update(env)
            return bp.parchear(texto)
        finally:
            for k, v in previo.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_etapa1_no_toca_la_compresion(self):
        e1 = self.con_entorno(ORIGINAL, B13_OMITIR="H3")
        a, b = bp.cargar_yaml(ORIGINAL), bp.cargar_yaml(e1)
        self.assertEqual(a["compression"], b["compression"])
        self.assertEqual(b["agent"]["api_max_retries"], 2)
        self.assertEqual(b["providers"]["openrouter"]["stale_timeout_seconds"], 300)
        self.assertTrue(b["auxiliary"]["free_only"])

    def test_etapa1_mas_etapa2_igual_al_parche_completo(self):
        e1 = self.con_entorno(ORIGINAL, B13_OMITIR="H3")
        e2 = self.con_entorno(e1, B13_SOLO="H3")
        self.assertEqual(e2, self.con_entorno(ORIGINAL))

    def test_comprobar_respeta_la_etapa(self):
        e1 = self.con_entorno(ORIGINAL, B13_OMITIR="H3")
        previo = os.environ.get("B13_OMITIR")
        try:
            os.environ["B13_OMITIR"] = "H3"
            self.assertEqual(bp.comprobar(e1, ORIGINAL), [])
            os.environ.pop("B13_OMITIR")
            self.assertTrue(any("threshold_tokens" in m for m in bp.comprobar(e1)))   # sin etapa: falta H3
        finally:
            if previo is not None:
                os.environ["B13_OMITIR"] = previo

    def test_minimo_sin_h3_ni_h4(self):
        """Lo que se instala el 14 nov: H1, H2 y H5. Ni compresión (H3) ni api_max_retries (H4, sin efecto demostrado)."""
        m = self.con_entorno(ORIGINAL, B13_OMITIR="H3 H4")
        a, b = bp.cargar_yaml(ORIGINAL), bp.cargar_yaml(m)
        self.assertEqual(a["compression"], b["compression"])
        self.assertEqual(a["agent"], b["agent"])
        self.assertEqual(b["providers"]["openrouter"], {"stale_timeout_seconds": 300})
        self.assertEqual(b["fallback_providers"], [{"provider": "openrouter", "model": "nvidia/nemotron-3.5-lightning:free"}])
        self.assertTrue(b["auxiliary"]["free_only"])

    def test_bloque_desconocido_aborta(self):
        with self.assertRaises(ValueError):
            self.con_entorno(ORIGINAL, B13_OMITIR="H9")


class TestInstalador(unittest.TestCase):
    """b13.sh sobre una copia: sin permiso no hace nada; con permiso respalda, aplica, verifica y revierte."""

    def setUp(self):
        if "custom:groq" not in ORIGINAL or "stale_timeout_seconds: 300" in ORIGINAL:
            self.skipTest("el config real ya no está en el estado previo a B13")
        self.t = tempfile.TemporaryDirectory()
        self.cfg = Path(self.t.name) / "config.yaml"
        self.cfg.write_text(ORIGINAL); os.chmod(self.cfg, 0o600)
        self.env = dict(os.environ, HERMES_CONFIG=str(self.cfg), B13_BAK_DIR=str(Path(self.t.name) / "bak"),
                        B13_VALIDADOR_INSTALADO=str(AQUI.parent / "config-validator" / "validate.py"))   # simula v2.3 ya instalado

    def tearDown(self):
        self.t.cleanup()

    def sh(self, *a, **extra):
        return subprocess.run(["bash", str(AQUI / "b13.sh"), *a], env=dict(self.env, **extra), capture_output=True, text=True)

    def test_sin_autorizacion_no_toca_nada(self):
        r = self.sh("--aplicar")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.cfg.read_text(), ORIGINAL)

    def test_aplicar_verificar_revertir(self):
        r = self.sh("--aplicar", FABLE_B13_OK="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OK B13", r.stdout)
        self.assertEqual(oct(self.cfg.stat().st_mode & 0o777), "0o600")
        baks = glob.glob(str(Path(self.t.name) / "bak" / "config.yaml.*.pre-B13"))
        self.assertEqual(len(baks), 1)
        r2 = self.sh("--revertir", baks[0])
        self.assertEqual(r2.returncode, 0)
        self.assertEqual(self.cfg.read_text(), ORIGINAL)

    def test_exige_el_validador_v23_antes(self):
        """Con el validador v2.2 (el de producción hoy) B13 no debe aplicarse: daría FALLOS falsos en cada sesión."""
        viejo = Path(self.t.name) / "validate_v22.py"; viejo.write_text("# config-validator v2.2\n")
        r = self.sh("--aplicar", FABLE_B13_OK="1", B13_VALIDADOR_INSTALADO=str(viejo))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("b10.sh", r.stderr)
        self.assertEqual(self.cfg.read_text(), ORIGINAL)

    def test_analizar_distingue_estados(self):
        self.assertIn("se puede aplicar", self.sh("--analizar").stdout)
        self.sh("--aplicar", FABLE_B13_OK="1")
        self.assertIn("YA ESTÁ aplicado", self.sh("--analizar").stdout)

    def test_verificar_con_python_base_de_hermes(self):
        self.sh("--aplicar", FABLE_B13_OK="1")
        base = next(iter(glob.glob(str(Path.home() / ".hermes/tools/python-*/bin/python3"))), None)
        if not base:
            self.skipTest("sin Python base de Hermes")
        r = subprocess.run([base, "-I", str(AQUI / "b13_parche.py"), "--comprobar", str(self.cfg)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


PRUEBA_HERMES = r'''
import json, sys, types
sys.path.insert(0, %(fuente)r)
import yaml_compat_stub  # noqa
'''


def correr_en_hermes(codigo, config_yaml):
    """Ejecuta `codigo` con la venv de Hermes. OJO: con HERMES_HOME nuevo el lanzador instala dependencias (ver aviso arriba)."""
    with tempfile.TemporaryDirectory() as home:
        cfgdict = json.dumps(config_yaml)
        pre = (f"import sys, json, types\nsys.path.insert(0, {str(FUENTE)!r})\nsys.dont_write_bytecode = True\n"
               f"CFG = json.loads({cfgdict!r})\n"
               "import hermes_cli.config as _c\n_c.load_config_readonly = lambda *a, **k: CFG\n")
        r = subprocess.run([VENV, "-B", "-c", pre + codigo], env=dict(os.environ, HERMES_HOME=home, PYTHONDONTWRITEBYTECODE="1"),
                           capture_output=True, text=True, timeout=120)
        return r


# AVISO (13 nov, auditoría): al ejecutar Python con HERMES_HOME nuevo, el lanzador de Hermes PREPARA UN ENTORNO AISLADO y
# DESCARGA/INSTALA dependencias con uv (~400 MB y red) en ese directorio, cada vez. Producción no se toca, pero no es "sin red".
# Por eso estas pruebas quedan DESACTIVADAS por defecto: se activan con  B13_PRUEBAS_HERMES=1  (y con su autorización).
@unittest.skipUnless(os.environ.get("B13_PRUEBAS_HERMES") == "1" and VENV and FUENTE.exists(),
                     "desactivadas: preparan un entorno temporal con descargas (activar con B13_PRUEBAS_HERMES=1)")
class TestConElCodigoDeHermes(unittest.TestCase):
    """Antes/después medidos con el propio código de Hermes (no toca ~/.hermes; SÍ usa red para preparar su entorno temporal)."""

    @classmethod
    def setUpClass(cls):
        if "custom:groq" not in ORIGINAL or "stale_timeout_seconds: 300" in ORIGINAL:
            raise unittest.SkipTest("el config real ya no está en el estado previo a B13")
        cls.antes = bp.cargar_yaml(ORIGINAL)
        cls.despues = bp.cargar_yaml(bp.parchear(ORIGINAL))

    STALE = r'''
from types import SimpleNamespace
from agent.chat_completion_helpers import _cloud_stale_timeout_for
ag = SimpleNamespace(provider="openrouter", model="nvidia/nemotron-3-ultra-550b-a55b:free", run_budget_seconds=None, _run_budget_started_at=None)
kw = {"model": ag.model, "messages": [{"role": "user", "content": "hola"}]}
print(json.dumps({"stale": _cloud_stale_timeout_for(ag, kw)}))
ag2 = SimpleNamespace(provider="openrouter", model="nvidia/nemotron-3.5-lightning:free", run_budget_seconds=None, _run_budget_started_at=None)
kw2 = dict(kw, model=ag2.model)
print(json.dumps({"stale_lightning": _cloud_stale_timeout_for(ag2, kw2)}))
'''

    def stale(self, cfg):
        r = correr_en_hermes(self.STALE, cfg)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        out = {}
        for l in r.stdout.splitlines():
            if l.startswith("{"):
                out.update(json.loads(l))
        return out

    def test_paciencia_antes_600_despues_300(self):
        a, d = self.stale(self.antes), self.stale(self.despues)
        self.assertEqual(a["stale"], 600.0)              # el mínimo fijo de nemotron-3-ultra
        self.assertEqual(d["stale"], 300.0)              # el ajuste explícito gana
        self.assertEqual(a["stale_lightning"], 300.0)    # el de Lightning: 300 s
        self.assertEqual(d["stale_lightning"], 300.0)    # sin cambio para Lightning: ya era 300

    UMBRAL = r'''
from agent.context_compressor import ContextCompressor
cfg = CFG.get("compression", {})
c = ContextCompressor(model="nvidia/nemotron-3-ultra-550b-a55b:free", threshold_percent=float(cfg.get("threshold", 0.5)),
                      threshold_tokens_cap=cfg.get("threshold_tokens"), config_context_length=1000000, provider="openrouter")
print(json.dumps({"umbral": c.preview_threshold_tokens("nvidia/nemotron-3-ultra-550b-a55b:free", 1000000, "openrouter"),
                  "umbral_64k": c.preview_threshold_tokens("qwen-3.8-27b", 64000, "custom:cerebras")}))
'''

    def test_umbral_de_compresion_antes_500000_despues_200000(self):
        res = {}
        for nombre, cfg in (("antes", self.antes), ("despues", self.despues)):
            r = correr_en_hermes(self.UMBRAL, cfg)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            res[nombre] = json.loads([l for l in r.stdout.splitlines() if l.startswith("{")][-1])
        self.assertEqual(res["antes"]["umbral"], 500000)
        self.assertEqual(res["despues"]["umbral"], 200000)
        # Ventanas pequeñas: el tope no las empeora (el suelo de 0,75 ya manda)
        self.assertLessEqual(res["despues"]["umbral_64k"], res["antes"]["umbral_64k"])

    def test_claves_nuevas_son_conocidas_por_esta_version_de_hermes(self):
        r = correr_en_hermes(
            "import hermes_cli.config_defaults as d, json\n"
            "D = d.DEFAULT_CONFIG\n"
            "print(json.dumps({'tt': 'threshold_tokens' in D['compression'], 'amr': 'api_max_retries' in D['agent'],"
            " 'fo': 'free_only' in D['auxiliary'], 'orm': 'openrouter_model' in D['auxiliary'],"
            " 'npt': 'no_progress_timeout' in D['auxiliary']['compression'], 'to': 'timeout' in D['auxiliary']['compression'], 'asf': 'abort_on_summary_failure' in D['compression']}))",
            self.despues)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertEqual(json.loads(r.stdout.strip().splitlines()[-1]), dict(tt=True, amr=True, fo=True, orm=True, npt=True, to=True, asf=True))

    def test_providers_openrouter_no_se_toma_por_proveedor_personalizado(self):
        """Una entrada providers.openrouter sin URL no debe convertirse en un endpoint propio ni dar aviso."""
        r = correr_en_hermes(
            "from hermes_cli.config_providers import providers_dict_to_custom_providers as f\n"
            "print(json.dumps([c['name'] for c in f(CFG['providers'])]))", self.despues)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertEqual(json.loads(r.stdout.strip().splitlines()[-1]), ["groq"])


class TestProduccionIntacta(unittest.TestCase):
    def test_estas_pruebas_no_tocaron_produccion(self):
        for p, mt in ANTES_DEL_TEST.items():
            if p.name == "jobs.json":
                continue   # lo reescribe Hermes solo en cada tick de cron
            self.assertEqual(p.stat().st_mtime_ns, mt, f"{p} cambió durante las pruebas")


if __name__ == "__main__":
    unittest.main(verbosity=2)
