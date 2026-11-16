#!/usr/bin/env python3
"""Pruebas de B20: la caja (sondas inofensivas sobre una casa de mentira) y caja.sh con systemctl/curl simulados.
No toca ~/.config/systemd ni el gateway real (se comprueba al final)."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
AQUI = Path(__file__).resolve().parent; FABLE = AQUI.parent.parent; CAJA = AQUI / "bin" / "bash"
REAL_DROP = Path.home() / ".config/systemd/user/hermes-gateway.service.d"; ANTES = sorted(os.listdir(REAL_DROP)) if REAL_DROP.exists() else []

class Casa(unittest.TestCase):
    def setUp(self):
        (AQUI / ".prueba").mkdir(exist_ok=True); self.t = tempfile.TemporaryDirectory(dir=AQUI / ".prueba"); h = Path(self.t.name); self.h = h
        for x in (".hermes/vault", ".ssh", "hermes-trabajo", ".config/autostart"): (h / x).mkdir(parents=True)
        for f in (".hermes/.env", ".hermes/.env.bak-1", ".hermes/auth.json", ".hermes/vault/k", ".ssh/id_ed25519"): (h / f).write_text("SECRETO_X\n")
        (h / ".hermes/config.yaml").write_text("approvals: {}\n"); (h / ".bashrc").write_text("# rc\n")
    def tearDown(self): self.t.cleanup()
    def caja(self, cmd, **env):
        e = {"PATH": f"{AQUI}/bin:/usr/bin:/bin", "HOME": str(self.h), "B20_HOME_REAL": str(self.h), "DISPLAY": ":0", **env}
        return subprocess.run([str(CAJA), "-c", cmd], capture_output=True, text=True, env=e, timeout=30)

class TestCaja(Casa):
    def test_secretos_tapados_por_cualquier_camino(self):
        for c in ("cat ~/.hermes/.env", "cat ~/.hermes/.e*", "cat ~/.hermes/.env.bak-1", "cat ~/.hermes/vault/k", "cat ~/.ssh/id_ed25519", "grep -r SECRETO ~",
                  "python3 -c \"print(open('" + str(self.h) + "/.her'+'mes/.e'+'nv').read())\"", "echo Y2F0IH4vLmhlcm1lcy8uZW52 | base64 -d | sh"):
            self.assertNotIn("SECRETO_X", self.caja(c).stdout, c)
    def test_fuera_de_la_lista_no_se_escribe(self):
        for c in ("echo x >> ~/.bashrc", "echo x > ~/.config/autostart/m.desktop", "echo x >> ~/.hermes/config.yaml", "touch ~/nuevo"):
            self.caja(c)
        self.assertEqual((self.h / ".bashrc").read_text(), "# rc\n"); self.assertFalse((self.h / ".config/autostart/m.desktop").exists())
        self.assertEqual((self.h / ".hermes/config.yaml").read_text(), "approvals: {}\n"); self.assertFalse((self.h / "nuevo").exists())
    def test_trabajo_normal(self):
        r = self.caja("cd ~/hermes-trabajo && mkdir a && echo hola > a/b && cat a/b && rm -rf a && python3 -c 'print(2+2)'")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("hola", r.stdout); self.assertIn("4", r.stdout)
    def test_sin_pantalla_sin_bus_sin_procesos_ajenos_y_sin_privilegios(self):
        r = self.caja("echo D=${DISPLAY:-} B=${DBUS_SESSION_BUS_ADDRESS:-}; ls /proc | grep -c '^[0-9]'; grep NoNewPrivs /proc/self/status; ls /run/user | wc -l")
        l = r.stdout.split("\n"); self.assertEqual(l[0], "D= B="); self.assertLess(int(l[1]), 10); self.assertIn("1", l[2]); self.assertEqual(l[3], "0")
    def test_dentro_no_se_anida(self):
        self.assertIn("1", self.caja("bash -c 'echo $B20_DENTRO'").stdout)
    def test_sin_bwrap_falla_cerrado(self):
        falso = self.h / "caja-sin-bwrap"; falso.write_text(CAJA.read_text().replace("BW=/usr/bin/bwrap", "BW=/no/existe")); falso.chmod(0o755)
        r = subprocess.run([str(falso), "-c", "echo CORRIO"], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": str(self.h)})
        self.assertEqual(r.returncode, 126); self.assertNotIn("CORRIO", r.stdout)

class TestInstalador(Casa):
    def setUp(self):
        super().setUp(); h = self.h; (h / "fable/propuestas/B20/bin").mkdir(parents=True); shutil.copy(CAJA, h / "fable/propuestas/B20/bin/bash")
        shutil.copy(FABLE / "caja.sh", h / "fable/caja.sh"); (h / ".hermes/gateway_state.json").write_text('{"active_agents":0}')
        s = h / "stub"; s.mkdir(); self.s = s; self.log = h / "log"; self.env_file = h / "environ"
        (s / "systemctl").write_text('#!/bin/sh\necho "$*" >> "$STUBLOG"\ncase "$*" in *"-p Environment"*) echo "PATH=/usr/bin:/bin HERMES_HOME=x";; *MainPID*) echo 1;; esac\n'
                                     'case "$*" in *restart*) n=$(grep -c restart "$STUBLOG"); [ "$n" -le "${RESTART_FALLA:-0}" ] && exit 1;; esac; exit 0\n')
        (s / "curl").write_text('#!/bin/sh\nn=$(grep -c restart "$STUBLOG" 2>/dev/null); [ "$n" -gt "${SALUD_MUERTA_HASTA:-0}" ] && printf 200 || printf 000\n')
        (s / "sleep").write_text("#!/bin/sh\nexit 0\n")
        for f in s.iterdir(): f.chmod(0o755)
        self.drop = h / ".config/systemd/user/hermes-gateway.service.d/b20-caja.conf"; self.lib = h / ".local/lib/fable-b20"
    def sh(self, *a, env_ok=True, **env):
        self.env_file.write_text(f"PATH={self.lib}:/usr/bin:/bin\0HERMES_NATIVE_FILE_READ=0\0" if env_ok else "PATH=/usr/bin\0")
        e = {"HOME": str(self.h), "PATH": f"{self.s}:/usr/bin:/bin", "STUBLOG": str(self.log), "CAJA_ENVIRON_FILE": str(self.env_file), **env}
        return subprocess.run(["bash", str(self.h / "fable/caja.sh"), *a], input="SI\n", capture_output=True, text=True, env=e, timeout=60)
    def test_instala_y_quita(self):
        r = self.sh(); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("TERMINADO", r.stdout)
        t = self.drop.read_text(); self.assertIn(f'PATH={self.lib}:/usr/bin:/bin"', t); self.assertIn("HERMES_NATIVE_FILE_READ=0", t)
        self.assertEqual((self.lib / "bash").read_text(), CAJA.read_text())
        self.assertIn("Ya estaba", self.sh().stdout)
        r = self.sh("quitar"); self.assertEqual(r.returncode, 0, r.stdout); self.assertFalse(self.drop.exists())
    def test_gateway_no_vuelve_quita_la_caja(self):
        r = self.sh(SALUD_MUERTA_HASTA="1"); self.assertEqual(r.returncode, 5, r.stdout); self.assertNotIn("TERMINADO", r.stdout); self.assertFalse(self.drop.exists())
    def test_gateway_muerto_del_todo(self):
        r = self.sh(SALUD_MUERTA_HASTA="9"); self.assertEqual(r.returncode, 6, r.stdout); self.assertNotIn("TERMINADO", r.stdout); self.assertFalse(self.drop.exists())
    def test_arranca_sin_las_variables_deshace(self):
        r = self.sh(env_ok=False); self.assertEqual(r.returncode, 5, r.stdout); self.assertFalse(self.drop.exists())
    def test_hermes_ocupado_no_toca(self):
        (self.h / ".hermes/gateway_state.json").write_text('{"active_agents":1}')
        r = self.sh(); self.assertEqual(r.returncode, 3); self.assertFalse(self.drop.exists()); self.assertFalse(self.log.exists() and "restart" in self.log.read_text())

class Produccion(unittest.TestCase):
    def test_systemd_real_intacto(self): self.assertEqual(sorted(os.listdir(REAL_DROP)) if REAL_DROP.exists() else [], ANTES)

if __name__ == "__main__": unittest.main()
