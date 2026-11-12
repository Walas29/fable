#!/usr/bin/env python3
"""Auto-evolución: inventario de skills y estado del gateway, con reporte veraz."""
import sys, subprocess, datetime, shutil

REPORT = "/home/walas/.hermes/evolution_report.md"
HERMES = shutil.which("hermes") or "/home/walas/.local/bin/hermes"

def log(msg):
    print(f"[AUTO-EVOL] {msg}")

def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout
    except Exception as e:
        return 1, str(e)

def inventario():
    code, out = run([HERMES, "skills", "list"])
    if code != 0:
        return False, f"error al ejecutar hermes skills list (código {code})"
    habilitadas = out.count("enabled")
    return True, f"{habilitadas} skills habilitadas"

def gateway():
    code, out = run(["systemctl", "--user", "is-active", "hermes-gateway"])
    estado = out.strip() or "desconocido"
    return code == 0, estado

def reporte(resultados):
    now = datetime.datetime.now().isoformat(timespec="seconds")
    ok = all(r[0] for r in resultados.values())
    with open(REPORT, "w") as f:
        f.write(f"# Reporte Auto-Evolución - {now}\n\n")
        for nombre, (exito, detalle) in resultados.items():
            f.write(f"- {nombre}: {'OK' if exito else 'FALLO'} — {detalle}\n")
        f.write("- Investigación web: no disponible desde script independiente "
                "(requiere una sesión de Hermes)\n")
        f.write(f"- Estado: {'TODO OK' if ok else 'CON FALLOS'}\n")
    return ok

def main():
    resultados = {}
    log("Inventario de skills...")
    resultados["Inventario skills"] = inventario()
    log("Estado del gateway...")
    resultados["Gateway"] = gateway()
    for nombre, (exito, detalle) in resultados.items():
        log(f"{nombre}: {'OK' if exito else 'FALLO'} — {detalle}")
    ok = reporte(resultados)
    log(f"Reporte en {REPORT}: {'OK' if ok else 'CON FALLOS'}")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
