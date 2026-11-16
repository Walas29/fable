#!/usr/bin/env python3
"""B19 v2 — reglas de negación fijas de Hermes (`approvals.deny`).  (FABLE, 15 nov 2026; corregido tras la auditoría)
QUÉ ES Y QUÉ NO: los globs de `approvals.deny` se evalúan antes de smart/yolo/off y ningún modelo los salta, pero se pueden
ESQUIVAR escribiendo el comando de otra forma (variables, base64, python, scripts). Son un freno para errores torpes y
órdenes inyectadas sencillas, NO una barrera para secretos: eso requiere aislar el terminal (B20). Ver docs/auditoria-B19-2026-11-15.md.
Uso: python3 -I b19_parche.py estado|aplicar|quitar|comprobar <config.yaml>
Salidas: 0 bien · 2 uso · 3 se negó sin tocar nada · 4 error de escritura."""
import json, os, sys

REGLAS = [
    # credenciales: rutas reales de secretos, con comodín ancho para cubrir respaldos (.env.bak-*), «.e*», «.en?», auth.lock…
    "*.hermes/.e*", "*.hermes/au*", "*.hermes/mcp*", "*.hermes/va*", "*.openjarvis/*.env*", "*.openjarvis/*env",
    "*/.env", "*/.env *", "*/.env'*", '*/.env"*', "*.hermes* .e*", "*/.ssh/id_*",
    # copiar o volcar la carpeta entera de Hermes
    "*grep *-*r* *.hermes", "*grep *-*r* *.hermes/", "*grep *-*r* *.hermes *", "*grep *-*r* *.hermes/ *",
    "*tar *.hermes", "*tar *.hermes/", "*tar *.hermes *", "*tar *.hermes/ *", "*find *.hermes*-exec*",
    # ejecutar código bajado de internet, con o sin espacios
    "*curl*|*bash*", "*curl*|*sh", "*curl*|*sh *", "*curl*|*python*", "*wget*|*bash*", "*wget*|*sh", "*wget*|*sh *", "*wget*|*python*",
    "*<(curl*", "*<(wget*",
    # tareas de vigilancia (con o sin opciones intermedias)
    "*hermes*cron*pause*", "*hermes*cron*remove*", "*hermes*cron*delete*", "*hermes*cron* rm *", "*hermes*cron*edit*",
    "*cron/jobs.json*", "*auditor_state.json*",
]
INI = "  # >>> B19 inicio: negaciones fijas (no editar a mano entre estas marcas; quitar con reglas-fijas.sh quitar)"
FIN = "  # <<< B19 fin"
BLOQUE = [INI, "  deny:"] + [f"    - {json.dumps(r)}" for r in REGLAS] + [FIN]


def cargar_estricto(texto):
    """YAML que FALLA ante claves duplicadas (PyYAML por defecto se queda con la última en silencio)."""
    import yaml

    class Estricto(yaml.SafeLoader):
        pass

    def mapa(loader, nodo, deep=False):
        vistos = set()
        for k, _ in nodo.value:
            clave = loader.construct_object(k, deep=deep)
            if clave in vistos:
                raise ValueError(f"clave duplicada «{clave}» (línea {k.start_mark.line + 1})")
            vistos.add(clave)
        return loader.construct_mapping(nodo, deep)

    Estricto.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapa)
    return yaml.load(texto, Loader=Estricto)


def estado(t):
    n_ini, n_fin = t.count(INI), t.count(FIN)
    if n_ini == n_fin == 0:
        return "ausente"
    if n_ini == n_fin == 1 and t.index(INI) < t.index(FIN):
        return "puesto"
    return "dañado"


def _sin_deny(y):
    y = json.loads(json.dumps(y, default=str))
    (y.get("approvals") or {}).pop("deny", None)
    return y


def aplicar(t):
    y = cargar_estricto(t)
    ap = y.get("approvals") if isinstance(y, dict) else None
    if not isinstance(ap, dict):
        raise ValueError("no hay un bloque «approvals:» válido")
    if "deny" in ap:
        raise ValueError("approvals ya tiene una lista «deny» ajena a B19: no la mezclo; revísela a mano")
    lineas = t.split("\n")
    pos = [i for i, l in enumerate(lineas) if l == "approvals:"]
    if len(pos) != 1:
        raise ValueError(f"«approvals:» aparece {len(pos)} veces en la columna 0")
    nuevo = "\n".join(lineas[: pos[0] + 1] + BLOQUE + lineas[pos[0] + 1:])
    z = cargar_estricto(nuevo)
    if z["approvals"].get("deny") != REGLAS or _sin_deny(z) != _sin_deny(y):
        raise ValueError("el resultado no es el esperado (deny distinto o cambió otra cosa)")
    return nuevo


def quitar(t):
    y = cargar_estricto(t)
    lineas = t.split("\n")
    i, f = lineas.index(INI), lineas.index(FIN)
    nuevo = "\n".join(lineas[:i] + lineas[f + 1:])
    z = cargar_estricto(nuevo)
    if "deny" in (z.get("approvals") or {}) or _sin_deny(z) != _sin_deny(y):
        raise ValueError("al quitar el bloque quedaría algo distinto de lo esperado")
    return nuevo


def escribir(ruta, texto):
    """Temporal 0600 en el mismo directorio → fsync → os.replace → fsync del directorio. Conserva el modo del original."""
    modo = os.stat(ruta).st_mode & 0o777
    d = os.path.dirname(os.path.abspath(ruta))
    tmp = os.path.join(d, f".{os.path.basename(ruta)}.b19.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(texto); fh.flush(); os.fsync(fh.fileno())
        os.chmod(tmp, modo)
        os.replace(tmp, ruta)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise
    dfd = os.open(d, os.O_RDONLY)
    try: os.fsync(dfd)
    finally: os.close(dfd)


def main(a):
    if len(a) != 3 or a[1] not in ("estado", "aplicar", "quitar", "comprobar"):
        print(__doc__); return 2
    ruta = a[2]
    if os.path.islink(ruta):
        print("PROBLEMA: el config es un enlace simbólico; no lo toco (lo reemplazaría por un archivo).", file=sys.stderr); return 3
    try:
        with open(ruta, encoding="utf-8") as fh: t = fh.read()
    except OSError as e:
        print(f"PROBLEMA: no puedo leer el config ({e.__class__.__name__}). Nada cambió.", file=sys.stderr); return 3
    e = estado(t)
    if a[1] == "estado": print(e); return 0
    try:
        y = cargar_estricto(t)
        if not isinstance(y, dict): raise ValueError("el config no es un mapa YAML")
    except Exception as ex:  # noqa: BLE001
        print(f"PROBLEMA: config.yaml no es YAML válido ({ex}). Nada cambió.", file=sys.stderr); return 3
    if a[1] == "comprobar":
        ok = e == "ausente" or (e == "puesto" and (y.get("approvals") or {}).get("deny") == REGLAS)
        print("válido" if ok else f"inconsistente (estado {e})"); return 0 if ok else 3
    if e == "dañado":
        print("PROBLEMA: las marcas de B19 están incompletas o repetidas. Nada cambió.", file=sys.stderr); return 3
    if (a[1] == "aplicar" and e == "puesto") or (a[1] == "quitar" and e == "ausente"):
        print("Ya estaba así. Nada cambió."); return 0
    try:
        nuevo = aplicar(t) if a[1] == "aplicar" else quitar(t)
    except Exception as ex:  # noqa: BLE001
        print(f"PROBLEMA: {ex}. Nada cambió.", file=sys.stderr); return 3
    try:
        escribir(ruta, nuevo)
    except OSError as ex:
        print(f"PROBLEMA al escribir ({ex.__class__.__name__}); el original sigue intacto.", file=sys.stderr); return 4
    with open(ruta, encoding="utf-8") as fh: final = fh.read()
    if final != nuevo:
        print("PROBLEMA: lo escrito no coincide con lo previsto.", file=sys.stderr); return 4
    print("Reglas fijas B19:", estado(final)); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
