"""Pruebas de encierro.sh con systemctl/curl/sleep/pgrep simulados y una casa de mentira. No toca systemd real."""
import os, subprocess, tempfile, unittest
from pathlib import Path
FABLE = Path.home() / "fable"; SCRIPT = FABLE / "encierro.sh"; CONF = FABLE / "propuestas/B21/gateway-encierro.conf"
AUD_REAL = Path.home() / ".hermes/scripts/auditor.py"
REAL_DIR = Path.home() / ".config/systemd/user/hermes-gateway.service.d"; ANTES = sorted(os.listdir(REAL_DIR)) if REAL_DIR.exists() else []

class Instalador(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); h = Path(self.t.name); self.h = h
        (h / ".hermes").mkdir(); self.estado = h / ".hermes/gateway_state.json"; self.estado.write_text('{"active_agents":0}')
        s = h / "stub"; s.mkdir(); self.log = h / "log"; self.dir = h / "dropin"
        (s / "systemctl").write_text('#!/bin/sh\necho "$*" >> "$STUBLOG"\ncase "$*" in *MainPID*) echo 1;; *restart*) touch "$ESTADO";; esac\n')
        (s / "curl").write_text('#!/bin/sh\nif [ -f "$DROPDIR/b21-encierro.conf" ]; then echo "$SALUD_CON"; else echo "$SALUD_SIN"; fi\n')
        (s / "sleep").write_text('#!/bin/sh\nexit 0\n'); (s / "pgrep").write_text('#!/bin/sh\nexit 0\n')
        (h / "prueba.sh").write_text('#!/bin/sh\necho "ok    a"\necho "ok    b"\nexit ${PRUEBA_RC:-0}\n')
        for f in s.iterdir(): f.chmod(0o755)
        self.status = h / "status"; self.status.write_text("Name:\tx\nNoNewPrivs:\t1\n")
        self.jobs = h / "jobs.json"
        self.aud = h / "auditor.py"; self.aud.write_text(AUD_REAL.read_text()); self.bak = h / "bak"
        self.mount = h / "mountinfo"; self.mount.write_text("1 2 0:1 /home/walas /home/walas ro,nosuid,relatime - ext4 /dev/x rw\n")
    def tearDown(self): self.t.cleanup()
    def sh(self, *a, entrada="SI\n", **env):
        e = dict(os.environ, HOME=str(self.h), PATH=f"{self.h/'stub'}:/usr/bin:/bin", STUBLOG=str(self.log), ESTADO=str(self.estado),
                 DROPDIR=str(self.dir), SALUD_CON="200", SALUD_SIN="200", ENCIERRO_CASA=str(self.h), ENCIERRO_SRC=str(CONF),
                 ENCIERRO_PRUEBA=str(self.h / "prueba.sh"), ENCIERRO_DROPIN_DIR=str(self.dir), ENCIERRO_SALUD_URL="http://x",
                 ENCIERRO_STATUS_FILE=str(self.status), ENCIERRO_MOUNTINFO_FILE=str(self.mount), ENCIERRO_AUDITOR=str(self.aud), ENCIERRO_BAK_DIR=str(self.bak), ENCIERRO_JOBS=str(self.jobs))
        corre = env.pop("CRON_CORRE", "1")
        import json as _j, datetime as _d
        t = (_d.datetime.now() + _d.timedelta(minutes=5 if corre == "1" else -60)).isoformat()
        self.jobs.write_text(_j.dumps({"jobs": [{"id": "a", "last_run_at": t}]}))
        e.update(env); return subprocess.run(["bash", str(SCRIPT), *a], input=entrada, capture_output=True, text=True, env=e)
    def puesto(self):
        p = (self.dir / "b21-encierro.conf").exists()
        if not p: self.assertEqual(self.aud.read_text(), AUD_REAL.read_text())   # sin encierro, vigilante intacto
        return p
    def test_instala_y_quita(self):
        r = self.sh(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("TERMINADO", r.stdout); self.assertTrue(self.puesto())
        self.assertEqual((self.dir / "b21-encierro.conf").read_text(), CONF.read_text())
        self.assertIn("FABLE E1: crontab ilegible", self.aud.read_text()); self.assertEqual(len(list(self.bak.glob("auditor.py.*.pre-E1"))), 1)
        self.assertIn("Ya estaba puesto", self.sh().stdout)
        r = self.sh("quitar"); self.assertEqual(r.returncode, 0); self.assertFalse(self.puesto())
    def test_cancelar_no_cambia_nada(self):
        r = self.sh(entrada="no\n"); self.assertIn("Cancelado", r.stdout); self.assertFalse(self.puesto()); self.assertFalse(self.log.exists())
    def test_prueba_previa_falla_no_toca(self):
        r = self.sh(PRUEBA_RC="1"); self.assertEqual(r.returncode, 3); self.assertNotIn("TERMINADO", r.stdout); self.assertFalse(self.puesto())
    def test_hermes_ocupado_no_toca(self):
        self.estado.write_text('{"active_agents":2}'); r = self.sh(); self.assertEqual(r.returncode, 3); self.assertFalse(self.puesto())
    def test_otra_casa_no_toca(self):
        r = self.sh(ENCIERRO_CASA="/home/otro"); self.assertEqual(r.returncode, 3); self.assertFalse(self.puesto())
    def test_gateway_no_vuelve_deshace(self):
        r = self.sh(SALUD_CON="502"); self.assertEqual(r.returncode, 5); self.assertIn("funciona como antes", r.stdout)
        self.assertNotIn("TERMINADO", r.stdout); self.assertFalse(self.puesto())
    def test_gateway_muerto_del_todo(self):
        r = self.sh(SALUD_CON="000", SALUD_SIN="000"); self.assertEqual(r.returncode, 6); self.assertFalse(self.puesto())
    def test_sin_no_new_privs_deshace(self):
        self.status.write_text("NoNewPrivs:\t0\n"); r = self.sh(); self.assertEqual(r.returncode, 5); self.assertFalse(self.puesto())
    def test_casa_escribible_deshace(self):
        self.mount.write_text("1 2 0:1 / /home/walas rw,relatime - ext4 /dev/x rw\n"); r = self.sh(); self.assertEqual(r.returncode, 5); self.assertFalse(self.puesto())
    def test_cron_no_arranca_deshace(self):
        r = self.sh(CRON_CORRE="0"); self.assertEqual(r.returncode, 5); self.assertIn("cron", r.stdout); self.assertFalse(self.puesto())
    def test_vigilante_distinto_no_toca(self):
        self.aud.write_text("print('otro')\n"); r = self.sh(); self.assertEqual(r.returncode, 3)
        self.assertFalse((self.dir / "b21-encierro.conf").exists()); self.assertEqual(self.aud.read_text(), "print('otro')\n")
    def test_systemd_real_intacto(self):
        self.sh(); self.assertEqual(sorted(os.listdir(REAL_DIR)) if REAL_DIR.exists() else [], ANTES)

if __name__ == "__main__": unittest.main(verbosity=1)
