#!/usr/bin/env python3
"""Mapa de rutas y variables de Hermes — diagnóstico de SOLO LECTURA.

Responde, con evidencia, a "¿dónde escribe Hermes y de qué depende?":
  1. Estático: variables de entorno que el código honra y rutas base (grep del checkout).
  2. Dinámico: el gateway en producción, leído de /proc (cwd, NOMBRES de variables, archivos
     abiertos, árboles mapeados, hijos y procesos reparentados). Nunca imprime valores de variables.
  3. Herramientas de aislamiento disponibles (bwrap, unshare, systemd-run) y si los
     espacios de nombres sin privilegios están permitidos.

No ejecuta `hermes`, no escribe fuera de fable/salud/informes/ (y solo con --guardar).

Uso: python3 mapa_rutas_hermes.py [--guardar]
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HOME = Path.home()
HERMES_HOME = Path(os.environ.get("HERMES_HOME", HOME / ".hermes"))
CHECKOUT = HERMES_HOME / "hermes-agent"
INFORMES = Path(__file__).resolve().parent / "informes"

VARS_AISLAMIENTO = [
    "HERMES_HOME", "HERMES_GATEWAY_LOCK_DIR", "HERMES_DISABLE_LAZY_INSTALLS", "HERMES_INSTALL_ROOT",
    "HERMES_RUNTIME_DIR", "HERMES_MANAGED_DIR", "HERMES_WRITE_SAFE_ROOT", "HERMES_SHARED_AUTH_DIR",
    "HERMES_CUA_DRIVER_CMD", "HERMES_DATA_DIR_SUFFIX", "HERMES_IGNORE_USER_CONFIG", "HERMES_PROFILE",
    "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "TMPDIR",
]


def sh(cmd: list[str], timeout: float = 20) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception as e:  # noqa: BLE001
        return f"<error {e.__class__.__name__}>"


def grep_variables() -> Counter:
    """Cuenta de referencias a HERMES_*/XDG_*/TMPDIR en el código (sin node_modules ni tests)."""
    c: Counter = Counter()
    pat = re.compile(r"\b(HERMES_[A-Z0-9_]+|XDG_[A-Z_]+|TMPDIR)\b")
    for p in CHECKOUT.rglob("*.py"):
        s = str(p)
        if "node_modules" in s or "/tests/" in s or "/tests-js/" in s:
            continue
        try:
            for m in pat.findall(p.read_text(errors="ignore")):
                c[m] += 1
        except OSError:
            pass
    return c


def gateway_pid() -> int | None:
    out = sh(["systemctl", "--user", "show", "-p", "MainPID", "--value", "hermes-gateway"]).strip()
    return int(out) if out.isdigit() and int(out) > 0 else None


def proc_info(pid: int) -> dict:
    d: dict = {"pid": pid}
    p = Path(f"/proc/{pid}")
    try:
        d["cwd"] = os.readlink(p / "cwd")
    except OSError:
        d["cwd"] = "?"
    try:
        d["env_nombres"] = sorted({x.split("=", 1)[0] for x in (p / "environ").read_bytes().decode(errors="ignore").split("\0") if x})
    except OSError:
        d["env_nombres"] = []
    dirs: Counter = Counter()
    try:
        for fd in (p / "fd").iterdir():
            try:
                t = os.readlink(fd)
            except OSError:
                continue
            if t.startswith("/"):
                dirs[str(Path(t).parent)] += 1
    except OSError:
        pass
    d["fd_dirs"] = dirs
    raices: Counter = Counter()
    try:
        for linea in (p / "maps").read_text(errors="ignore").splitlines():
            partes = linea.split()
            if len(partes) >= 6 and partes[5].startswith("/"):
                partes_ruta = Path(partes[5]).parts
                raices["/".join(partes_ruta[:5]).replace("//", "/")] += 1
    except OSError:
        pass
    d["maps_raices"] = raices
    return d


def procesos_hermes() -> list[tuple[int, int, int, int, str]]:
    out = sh(["ps", "-u", str(os.getuid()), "-o", "pid=,ppid=,rss=,etimes=,args="])
    res = []
    for linea in out.splitlines():
        partes = linea.strip().split(None, 4)
        if len(partes) < 5:
            continue
        pid, ppid, rss, et, args = partes
        if str(HERMES_HOME) in args or "browser_harness" in args or "cua-driver" in args:
            res.append((int(pid), int(ppid), int(rss) // 1024, int(et), args[:110]))
    return res


def aislamiento_disponible() -> list[str]:
    lineas = []
    for b in ("bwrap", "unshare", "systemd-run", "docker", "podman", "firejail"):
        ruta = shutil.which(b)
        lineas.append(f"- {b}: {'sí (' + ruta + ')' if ruta else 'no'}")
    for k in ("kernel.unprivileged_userns_clone", "kernel.apparmor_restrict_unprivileged_userns"):
        v = sh(["sysctl", "-n", k]).strip() or "n/a"
        lineas.append(f"- {k}: {v}")
    try:
        lineas.append(f"- user.max_user_namespaces: {Path('/proc/sys/user/max_user_namespaces').read_text().strip()}")
    except OSError:
        pass
    if shutil.which("bwrap"):
        prueba = sh(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
                     "--tmpfs", str(HOME), "--unshare-all", "--die-with-parent", "--", "/bin/sh", "-c",
                     f"ls -A {HOME} | wc -l"]).strip()
        lineas.append(f"- bwrap sin privilegios con HOME vacío: {'funciona' if prueba == '0' else 'falló: ' + prueba}")
    return lineas


def main(argv: list[str]) -> int:
    out: list[str] = [f"# Mapa de rutas de Hermes — {datetime.now():%Y-%m-%d %H:%M}", "",
                      f"HERMES_HOME analizado: `{HERMES_HOME}` · checkout: `{CHECKOUT}`", ""]
    # 1. Estático
    c = grep_variables()
    out.append("## 1. Variables que el código honra (referencias en .py, sin tests)")
    out.append("| Variable | Refs | Para qué (según el código) |")
    out.append("|---|---|---|")
    uso = {
        "HERMES_HOME": "raíz de config, estado, memorias, skills, cron, vault, logs",
        "HERMES_GATEWAY_LOCK_DIR": "directorio de locks del gateway (si no: $XDG_STATE_HOME/hermes/gateway-locks)",
        "HERMES_DISABLE_LAZY_INSTALLS": "=1 impide instalar dependencias/runtimes al vuelo",
        "HERMES_INSTALL_ROOT": "árbol desde el que se ejecuta (checkout)",
        "HERMES_RUNTIME_DIR": "dónde viven python/node empaquetados (tools)",
        "HERMES_MANAGED_DIR": "ámbito gestionado (actualizaciones)",
        "HERMES_WRITE_SAFE_ROOT": "raíces donde el agente puede escribir archivos",
        "HERMES_SHARED_AUTH_DIR": "credenciales compartidas (Nous)",
        "HERMES_CUA_DRIVER_CMD": "binario de computer_use",
        "HERMES_DATA_DIR_SUFFIX": "sufijo del home por defecto (~/.hermes<sufijo>)",
        "HERMES_IGNORE_USER_CONFIG": "=1 ignora config.yaml del usuario",
        "HERMES_PROFILE": "perfil (-p); fija HERMES_HOME",
        "XDG_CONFIG_HOME": "config de terceros (p. ej. cua, lsp)",
        "XDG_STATE_HOME": "locks del gateway por usuario",
        "XDG_CACHE_HOME": "cachés",
        "XDG_DATA_HOME": "datos de terceros",
        "XDG_RUNTIME_DIR": "sockets/runtime de sesión",
        "TMPDIR": "temporales (mkdtemp/mkstemp)",
    }
    for v in VARS_AISLAMIENTO:
        out.append(f"| `{v}` | {c.get(v, 0)} | {uso.get(v, '')} |")
    otras = [f"`{k}`({n})" for k, n in c.most_common(80) if k not in VARS_AISLAMIENTO and n >= 20]
    out.append("")
    out.append("Otras HERMES_* frecuentes: " + ", ".join(otras[:25]))
    out.append("")
    # 2. Dinámico
    pid = gateway_pid()
    out.append("## 2. Gateway en producción (lectura de /proc)")
    if pid:
        d = proc_info(pid)
        out += [f"- PID {pid}, cwd `{d['cwd']}`",
                "- Variables presentes (solo nombres): " + ", ".join(d["env_nombres"]),
                "- Directorios con archivos abiertos:"]
        out += [f"  - {n:3} × `{ruta}`" for ruta, n in d["fd_dirs"].most_common(12)]
        out.append("- Raíces de los archivos mapeados (código y bibliotecas):")
        out += [f"  - {n:3} × `{ruta}`" for ruta, n in d["maps_raices"].most_common(6)]
    else:
        out.append("- gateway no está corriendo (o no se pudo leer MainPID)")
    out.append("")
    out.append("## 3. Procesos de Hermes de este usuario (pid, ppid, MB, minutos)")
    for p, pp, mb, et, args in procesos_hermes():
        marca = " ← reparentado a systemd (huérfano del gateway)" if pp == 1 or (pid and pp != pid and "browser_harness" in args) else ""
        out.append(f"- {p} (ppid {pp}, {mb} MB, {et // 60} min): `{args}`{marca}")
    out.append("")
    out.append("## 4. Herramientas de aislamiento disponibles")
    out += aislamiento_disponible()
    out.append("")
    out.append("_Solo lectura. No se ejecutó `hermes`; nada fue modificado._")
    md = "\n".join(out)
    print(md)
    if "--guardar" in argv:
        INFORMES.mkdir(parents=True, exist_ok=True)
        ruta = INFORMES / f"mapa-rutas-hermes-{datetime.now():%Y-%m-%d_%H%M}.md"
        ruta.write_text(md)
        print(f"Guardado en {ruta}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
