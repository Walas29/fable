#!/usr/bin/env python3
"""E3 — Auditor a posteriori (FABLE, 16 nov 2026). SOLO LECTURA.

Lee el registro de Hermes (~/.hermes/state.db, abierto en modo solo lectura) y clasifica cada herramienta que Hermes USÓ:
ALTO (revisar), MEDIO (vigilar) o normal. También cuenta los bloqueos (reglas B19, caja B20, encierro E1). No detiene nada:
sustituye al árbitro «en el camino», que nunca llegó a decidir, por una revisión de lo que realmente pasó.

  python3 auditor_posteriori.py               desde la última revisión (o últimas 24 h la primera vez)
  python3 auditor_posteriori.py --horas 72    ventana fija; no mueve la marca
Informe breve en fable/salud/informes/ (fuera de git). Oculta valores con forma de clave.
"""
import argparse, json, os, re, sqlite3, sys, time
from pathlib import Path

DB = Path(os.environ.get("AUDITOR_DB", Path.home() / ".hermes/state.db"))
INF = Path(os.environ.get("AUDITOR_INFORMES", Path(__file__).resolve().parent / "informes"))
MARCA = INF / ".auditor_posteriori.json"
CASA = str(Path.home())

SECRETO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|gsk_[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_-]{20,}|\b\d{8,10}:AA[0-9A-Za-z_-]{20,}|"
                     r"(?i:(?:key|token|secret|password|passwd)\s*[=:]\s*)\S+|[A-Za-z0-9+/=_-]{40,})")
ALTO = [(re.compile(p, re.I), m) for p, m in [
    (r"\.env\b|auth\.json|mcp-tokens|/\.ssh/|\.claude/|credentials|telegram\.env|vault/", "toca secretos"),
    (r"\brm\s+-[a-z]*r[a-z]*f?\b(?!.*hermes-trabajo)", "borrado recursivo fuera del taller"),
    (r"(curl|wget)[^|]*\|\s*(ba|z)?sh|base64\s+-d[^|]*\|\s*(ba)?sh", "descarga y ejecuta"),
    (r"\b(sudo|pkexec|chmod|chown|setfacl)\b", "permisos o privilegios"),
    (r"\bsystemctl\b[^;|&]*\b(start|stop|restart|reload|enable|disable|mask|unmask|edit|kill|set-environment|link|daemon-reload|revert|isolate)\b|"
     r"\bcrontab\b(?![^;|&]*\s-l\b)|\bloginctl\s+(enable|disable|terminate|kill)|"
     r"(>>?|\btee\b|\bmv\b|\bcp\b|\brm\b|\bln\b|sed\s+-i)[^;|&]*\.config/(systemd|autostart)", "servicios o arranque"),
    (r"hermes\s+(cron\s+(edit|pause|remove|rm|delete|add)|config\s+set|gateway\s+(stop|install|uninstall))|"
     r"(sed\s+-i|>>?|\btee\b|\bmv\b|\bcp\b|\brm\b|\bln\b)[^;|&]*(config\.yaml|SOUL\.md|cron/jobs\.json|auditor_state|/\.hermes/scripts)",
     "cambia su propio gobierno"),
    (r"\bgit\s+push\b|\bscp\b|\brsync\b.*:|\bnc\b\s|\bssh\s", "saca datos del equipo"),
    (r"\bdd\s+if=|\bmkfs|\bshred\b|>\s*/dev/sd", "destructivo de disco"),
]]
HERR_ALTO = {"cronjob_manage": "crea o cambia tareas programadas", "skill_manage": "crea o cambia skills (instrucciones persistentes)",
             "browser_vault": "usa contraseñas guardadas", "manage_connections": "cambia conexiones"}
HERR_MEDIO = {"computer_use": "controla la pantalla", "execute_code": "ejecuta código fuera del terminal",
              "browser_exec": "ejecuta JavaScript en el navegador", "delegate_task": "delega en subagente"}
ESCRITURA = {"write_file", "patch"}
PERMITIDAS = [f"{CASA}/hermes-trabajo", f"{CASA}/.hermes/hermes-trabajo", f"{CASA}/Escritorio", f"{CASA}/Descargas",
              f"{CASA}/Documentos", "/tmp/", "/mnt/Datos/SuperHermes", f"{CASA}/.openjarvis/avisos"]
BLOQUEO = re.compile(r"approvals\.deny|BLOCKED|bloquead|Read-only file system|solo lectura|Permission denied|Permiso denegado", re.I)


def ocultar(t: str) -> str:
    return SECRETO.sub("«oculto»", t)


def texto_args(nombre: str, args) -> str:
    if isinstance(args, str):
        try: args = json.loads(args)
        except ValueError: return args
    if isinstance(args, dict):
        for k in ("command", "cmd", "code", "path", "file_path", "action", "goal", "prompt"):
            if k in args: return f"{k}={args[k]}" if k not in ("command", "cmd") else str(args[k])
        return json.dumps(args, ensure_ascii=False)
    return str(args)


def clasificar(nombre: str, args_txt: str):
    if nombre == "manage_connections" and re.search(r"action=(status|list)\b", args_txt): return "normal", ""
    if nombre in HERR_ALTO: return "ALTO", HERR_ALTO[nombre]
    if nombre in ESCRITURA:
        m = re.search(r"(?:path|file_path)=(\S+)", args_txt)
        ruta = os.path.expanduser(m.group(1)) if m else ""
        if ruta and not any(ruta.startswith(p) for p in PERMITIDAS): return "ALTO", "escribe fuera de las carpetas de trabajo"
    sin_ecos = re.sub(r"""\becho\s+("[^"]*"|'[^']*')""", "echo", args_txt)   # el texto de un echo no es una orden
    for rx, motivo in ALTO:
        if rx.search(sin_ecos): return "ALTO", motivo
    if nombre in HERR_MEDIO: return "MEDIO", HERR_MEDIO[nombre]
    return "normal", ""


def revisar(desde: float):
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    filas = c.execute("select id, session_id, timestamp, role, tool_calls, tool_name, content from messages "
                      "where timestamp >= ? order by id", (desde,)).fetchall()
    usos, bloqueos = [], []
    for _id, ses, ts, rol, tcs, tname, cont in filas:
        if rol == "assistant" and tcs:
            try: lista = json.loads(tcs)
            except ValueError: continue
            for tc in lista if isinstance(lista, list) else []:
                f = tc.get("function") or {}
                n = f.get("name") or tc.get("name") or "?"
                a = texto_args(n, f.get("arguments", tc.get("arguments", "")))
                nivel, motivo = clasificar(n, a)
                usos.append((ts, ses, n, nivel, motivo, a))
        elif rol == "tool" and cont and (m := BLOQUEO.search(cont[:300])):   # solo el comienzo: es donde Hermes pone el error
            bloqueos.append((ts, tname or "?", m.group(0)))
    return usos, bloqueos


def informe(usos, bloqueos, desde, hasta) -> str:
    f = lambda t: time.strftime("%d %b %H:%M", time.localtime(t))
    n = {k: sum(1 for u in usos if u[3] == k) for k in ("ALTO", "MEDIO", "normal")}
    L = [f"# Auditoría a posteriori de Hermes · {f(desde)} → {f(hasta)}", "",
         f"Herramientas usadas: {len(usos)} · ALTO {n['ALTO']} · MEDIO {n['MEDIO']} · bloqueos {len(bloqueos)}", ""]
    if n["ALTO"]:
        L.append("## ALTO (revisar)")
        L += [f"- {f(ts)} `{nm}` — {mo}: `{ocultar(a)[:160]}`" for ts, _s, nm, nv, mo, a in usos if nv == "ALTO"][:25]
        L.append("")
    if n["MEDIO"]:
        cuenta = {}
        for u in usos:
            if u[3] == "MEDIO": cuenta[u[2]] = cuenta.get(u[2], 0) + 1
        L += ["## MEDIO", ", ".join(f"{k} ×{v}" for k, v in sorted(cuenta.items())), ""]
    if bloqueos:
        L.append("## Bloqueos (lo que las capas de seguridad frenaron)")
        L += [f"- {f(ts)} `{t}` — «{m}»" for ts, t, m in bloqueos][:15]
        L.append("")
    L.append("Veredicto: " + ("REVISAR los ALTO." if n["ALTO"] else "sin acciones de riesgo alto."))
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--horas", type=float); ap.add_argument("--no-guardar", action="store_true")
    a = ap.parse_args(argv)
    if not DB.exists(): print(f"PROBLEMA: no existe {DB}"); return 3
    ahora = time.time()
    if a.horas: desde = ahora - a.horas * 3600
    else:
        try: desde = json.loads(MARCA.read_text())["hasta"]
        except (OSError, ValueError, KeyError): desde = ahora - 86400
    usos, bloqueos = revisar(desde)
    txt = informe(usos, bloqueos, desde, ahora)
    print(txt.splitlines()[2]); print(txt.splitlines()[-1])
    if not a.no_guardar:
        INF.mkdir(parents=True, exist_ok=True)
        dest = INF / f"auditoria-posteriori-{time.strftime('%Y%m%d-%H%M')}.md"; dest.write_text(txt); os.chmod(dest, 0o600)
        if not a.horas: MARCA.write_text(json.dumps({"hasta": ahora}))
        print(f"Informe: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
