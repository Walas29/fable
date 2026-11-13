#!/usr/bin/env python3
"""Pruebas de B5 con procesos reales de mentira (nunca toca los de Hermes)."""
import json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def falso(nueva_sesion):
    # Mismo aspecto que el daemon real: ejecutable python y "browser_harness.daemon" en los argumentos
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)", "browser_harness.daemon-PRUEBA"],
                            start_new_session=nueva_sesion)


class TestB5(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["HERMES_HOME"] = self.tmp.name
        os.environ["B5_HARNESS_MAX_SEG"] = "1"
        for m in ("limpiar_navegadores",):
            sys.modules.pop(m, None)
        import limpiar_navegadores as ln
        self.ln = ln

    def tearDown(self):
        self.tmp.cleanup()

    def estado(self, activos, pid=None):
        (Path(self.tmp.name) / "gateway_state.json").write_text(json.dumps({"active_agents": activos, "pid": pid}))

    def mios(self, p):
        return [c for c in self.ln.candidatos() if c[0] == p.pid]

    def test_detecta_y_mata_harness_viejo_sin_agentes(self):
        p = falso(True); time.sleep(2.2); self.estado(0)
        try:
            self.assertEqual(len(self.mios(p)), 1)
            self.ln.matar(p.pid)
            self.assertEqual(p.wait(timeout=5), -15)
        finally:
            p.kill()

    def test_no_toca_si_hay_agentes_activos_o_estado_desconocido(self):
        p = falso(True); time.sleep(2.2)
        try:
            self.estado(1); self.assertEqual(self.mios(p), [])
            (Path(self.tmp.name) / "gateway_state.json").unlink(); self.assertEqual(self.mios(p), [])
        finally:
            p.kill()

    def test_no_toca_harness_joven(self):
        os.environ["B5_HARNESS_MAX_SEG"] = "1800"; sys.modules.pop("limpiar_navegadores"); import limpiar_navegadores as ln
        p = falso(True); time.sleep(1); self.estado(0)
        try:
            self.assertEqual([c for c in ln.candidatos() if c[0] == p.pid], [])
        finally:
            p.kill()

    def test_grupo_compartido_con_gateway_mata_solo_el_proceso(self):
        # "gateway" de mentira y harness en el MISMO grupo: el gateway debe sobrevivir
        gw = subprocess.Popen([sys.executable, "-c",
            "import subprocess,sys,time; h=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)','browser_harness.daemon-PRUEBA']); print(h.pid,flush=True); time.sleep(120)"],
            stdout=subprocess.PIPE, text=True, start_new_session=True)
        hpid = int(gw.stdout.readline())
        try:
            self.estado(0, gw.pid)
            self.assertEqual(os.getpgid(hpid), os.getpgid(gw.pid))
            self.ln.matar(hpid); time.sleep(1)
            self.assertIsNone(gw.poll(), "el gateway de mentira murió")
            self.assertFalse(Path(f"/proc/{hpid}/cmdline").exists() and b"sleep" in Path(f"/proc/{hpid}/cmdline").read_bytes()
                             and "Z" not in Path(f"/proc/{hpid}/stat").read_text().split(")")[1].split()[0])
        finally:
            try: os.kill(hpid, 9)
            except OSError: pass
            gw.kill()


if __name__ == "__main__":
    unittest.main()
