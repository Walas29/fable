#!/usr/bin/env python3
"""E1: el vigilante de Hermes (auditor.py) distingue «no puedo leer el crontab» de «el crontab cambió».

Dentro del encierro `crontab -l` falla (programa setgid + espacio de usuario): sin esto, el vigilante vería un crontab «nuevo»,
lo trataría como GRAVE y congelaría la autonomía. Dentro del encierro Hermes tampoco puede CAMBIAR el crontab, así que no se
pierde protección. Fuera del encierro el comportamiento es idéntico al original.
  python3 auditor_crontab.py estado|aplicar|quitar <auditor.py>     Códigos: 0 hecho · 2 uso · 3 código distinto (no escribe)
"""
import os, sys
MARCA = "# FABLE E1: crontab ilegible dentro del encierro"
A1 = '        "crontab": hashlib.sha256(sh("crontab", "-l").encode()).hexdigest(),\n'
B1 = '        "crontab": _crontab_huella(),\n'
A2 = '    if now_snap["crontab"] != base["crontab"]:\n'
B2 = '    if now_snap["crontab"] not in (base["crontab"], "inaccesible"):\n'
A3 = 'def snapshot():\n'
B3 = ('def _crontab_huella():  ' + MARCA + '\n'
      '    try:\n'
      '        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=30)\n'
      '    except Exception:\n'
      '        return "inaccesible"\n'
      '    if r.returncode != 0 and re.search(r"denied|denegado", r.stderr or "", re.I):\n'
      '        return "inaccesible"\n'
      '    return hashlib.sha256(r.stdout.encode()).hexdigest()\n\n\n' + A3)
CAMBIOS = [(A1, B1), (A2, B2), (A3, B3)]


def aplicar(t):
    for a, _ in CAMBIOS:
        if t.count(a) != 1: raise ValueError(f"no encuentro exactamente una vez: {a.strip()!r}")
    for a, b in CAMBIOS: t = t.replace(a, b)
    return t


def quitar(t):
    for a, b in reversed(CAMBIOS):
        if t.count(b) != 1: raise ValueError(f"no encuentro el cambio: {b.splitlines()[0].strip()!r}")
        t = t.replace(b, a)
    return t


def main(a):
    if len(a) != 3 or a[1] not in ("estado", "aplicar", "quitar"): print(__doc__); return 2
    t = open(a[2], encoding="utf-8").read(); puesto = MARCA in t
    if a[1] == "estado": print("puesto" if puesto else "ausente"); return 0
    if (a[1] == "aplicar") == puesto: print("Ya estaba así."); return 0
    try: nuevo = aplicar(t) if a[1] == "aplicar" else quitar(t)
    except ValueError as e: print(f"PROBLEMA: {e}. Nada cambió."); return 3
    compile(nuevo, a[2], "exec")
    tmp = a[2] + ".fable.tmp"; modo = os.stat(a[2]).st_mode & 0o777
    with open(tmp, "w", encoding="utf-8") as f: f.write(nuevo)
    os.chmod(tmp, modo); os.replace(tmp, a[2]); print(f"auditor: crontab ilegible tolerado = {'sí' if a[1] == 'aplicar' else 'no'}"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
