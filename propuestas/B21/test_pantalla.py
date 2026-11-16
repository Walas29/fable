"""Pruebas de pantalla.sh con systemctl/curl/sleep simulados. No toca systemd real."""
import os, subprocess, tempfile, unittest
from pathlib import Path
SCRIPT = Path.home() / "fable/pantalla.sh"; REAL = Path.home() / ".config/systemd/user"
ANTES = sorted(p.name for p in REAL.rglob("*")) if REAL.exists() else []

class Pantalla(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); h = Path(self.t.name); self.h = h
        (h / ".hermes").mkdir(); self.estado = h / ".hermes/gateway_state.json"; self.estado.write_text('{"active_agents":0}')
        (h / "fable/propuestas").mkdir(parents=True); (h / "fable/propuestas/B21").symlink_to(Path.home() / "fable/propuestas/B21")
        s = h / "stub"; s.mkdir(); self.log = h / "log"; self.u = h / "units"; self.sock = h / "X5"; self.env = h / "environ"
        (s / "systemctl").write_text('#!/bin/sh\necho "$*" >> "$STUBLOG"\ncase "$*" in *"start hermes-pantalla"*) [ -n "$XEPHYR_ABRE" ] && touch "$SOCK";; '
            '*"is-active"*) exit 1;; *MainPID*) echo 1;; *"restart hermes-gateway"*) if [ -f "$U/hermes-gateway.service.d/zz-pantalla-propia.conf" ]; then printf "DISPLAY=$DISP_CON\\n" > "$ENVF"; else printf "DISPLAY=:0\\n" > "$ENVF"; fi;; esac\n')
        (s / "curl").write_text('#!/bin/sh\nif [ -f "$U/hermes-gateway.service.d/zz-pantalla-propia.conf" ]; then echo "$SALUD_CON"; else echo 200; fi\n')
        (s / "sleep").write_text('#!/bin/sh\nexit 0\n')
        (s / "aceptar").write_text('#!/bin/sh\necho "aceptar $*" >> "$STUBLOG"\nexit ${ACEPTAR_RC:-0}\n')
        for f in s.iterdir(): f.chmod(0o755)
    def tearDown(self): self.t.cleanup()
    def sh(self, *a, entrada="SI\n", **env):
        e = dict(os.environ, HOME=str(self.h), PATH=f"{self.h/'stub'}:/usr/bin:/bin", STUBLOG=str(self.log), U=str(self.u), SOCK=str(self.sock),
                 ENVF=str(self.env), XEPHYR_ABRE="1", DISP_CON=":5", SALUD_CON="200", PANTALLA_UNIT_DIR=str(self.u),
                 PANTALLA_SOCK=str(self.sock), PANTALLA_SALUD_URL="http://x", PANTALLA_ENVIRON_FILE=str(self.env), PANTALLA_ACEPTAR=str(self.h / "stub/aceptar"))
        e.update(env); return subprocess.run(["bash", str(SCRIPT), *a], input=entrada, capture_output=True, text=True, env=e)
    def drop(self): return (self.u / "hermes-gateway.service.d/zz-pantalla-propia.conf").exists()
    def test_propia_y_vuelta(self):
        r = self.sh("propia"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("TERMINADO", r.stdout); self.assertTrue(self.drop())
        self.assertTrue((self.u / "hermes-pantalla.service").exists()); self.assertIn("Ya estaba", self.sh("propia").stdout)
        r = self.sh("escritorio"); self.assertEqual(r.returncode, 0); self.assertFalse(self.drop()); self.assertIn("stop hermes-pantalla", self.log.read_text())
    def test_acepta_en_el_vigilante_antes_de_crear(self):
        self.sh("propia"); l = self.log.read_text().splitlines()
        self.assertTrue(l[0].startswith("aceptar hermes-pantalla.service"), l[:2])
    def test_vigilante_no_acepta_no_toca(self):
        r = self.sh("propia", ACEPTAR_RC="2"); self.assertEqual(r.returncode, 3); self.assertFalse(self.drop())
        self.assertFalse((self.u / "hermes-pantalla.service").exists())
    def test_solo_estado_no_cambia(self):
        r = self.sh(entrada=""); self.assertEqual(r.returncode, 0); self.assertIn("escritorio", r.stdout); self.assertFalse(self.log.exists())
    def test_cancelar(self):
        r = self.sh("propia", entrada="no\n"); self.assertIn("Cancelado", r.stdout); self.assertFalse(self.drop()); self.assertFalse(self.log.exists())
    def test_xephyr_no_abre_no_toca_gateway(self):
        r = self.sh("propia", XEPHYR_ABRE=""); self.assertEqual(r.returncode, 4); self.assertFalse(self.drop()); self.assertNotIn("restart hermes-gateway", self.log.read_text())
    def test_pantalla_ocupada(self):
        self.sock.touch(); r = self.sh("propia"); self.assertEqual(r.returncode, 3); self.assertFalse(self.drop())
    def test_gateway_no_vuelve_deshace(self):
        r = self.sh("propia", SALUD_CON="502"); self.assertEqual(r.returncode, 5); self.assertFalse(self.drop()); self.assertNotIn("TERMINADO", r.stdout)
    def test_sin_display_5_deshace(self):
        r = self.sh("propia", DISP_CON=":0"); self.assertEqual(r.returncode, 5); self.assertFalse(self.drop())
    def test_ocupado(self):
        self.estado.write_text('{"active_agents":1}'); r = self.sh("propia"); self.assertEqual(r.returncode, 3); self.assertFalse(self.drop())
    def test_systemd_real_intacto(self):
        self.sh("propia"); self.assertEqual(sorted(p.name for p in REAL.rglob("*")) if REAL.exists() else [], ANTES)

if __name__ == "__main__": unittest.main(verbosity=1)
