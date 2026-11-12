#!/usr/bin/env python3
"""SuperHermes v1.1 — memoria a largo plazo de Hermes en el disco D.

Todo lo que Hermes guarda vive en la carpeta SuperHermes del disco D
(en Linux Mint: /media/<usuario>/<disco>/SuperHermes; la ruta queda en ~/.hermes/superhermes_ruta.txt):
  memoria/     notas por tema (markdown legible)
  bitacora/    qué hizo Hermes en cada sesión
  archivos/    todo archivo que Hermes genere para Walter, por fecha
  registros/   roadmap.md y test-10dias.md
  respaldos/   copia diaria de skills, SOUL.md, config.yaml y memorias (sin claves)
  superhermes.db  índice de búsqueda

Uso: python3 superhermes.py <comando> [opciones]   (python3 superhermes.py -h)
Sin internet, sin modelos: costo $0.
"""
import argparse
import datetime as dt
import os
import re
import shutil
import sqlite3
import sys
from pathlib import Path

VERSION = "1.1"
HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser()
RUTA_GUARDADA = HERMES_HOME / "superhermes_ruta.txt"
TIPOS = ("nota", "leccion", "procedimiento", "dato", "bitacora")
CARPETAS = ("memoria", "bitacora", "archivos", "registros", "respaldos")
RESPALDOS_A_CONSERVAR = 14
# Lo único que se respalda de ~/.hermes (nunca .env, claves, caché ni historial de chat)
RESPALDO_INCLUIR = ["SOUL.md", "config.yaml", "skills", "memories"]
# Archivos que se mudan a D:\SuperHermes\registros y quedan enlazados desde ~/.hermes
REGISTROS = ["roadmap.md", "test-10dias.md"]
EXCLUIR = re.compile(r"(^\.env|\.env$|\.pem$|\.key$|auth|secret|credential|__pycache__|\.pyc$)", re.I)

SECRETOS = [  # (patrón, reemplazo al redactar)
    (re.compile(r"sk-[A-Za-z0-9_\-]{16,}"), "[REDACTADO]"),              # OpenRouter / OpenAI / Anthropic
    (re.compile(r"AIza[0-9A-Za-z_\-]{30,}"), "[REDACTADO]"),             # Google
    (re.compile(r"\b\d{8,10}:[A-Za-z0-9_\-]{30,}\b"), "[REDACTADO]"),    # token de bot de Telegram
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{20,}"), r"\1[REDACTADO]"),
    (re.compile(r"(?i)\b(api[_\- ]?key|password|contrase(?:ñ|n)a|secret|token)(\s*[:=]\s*)"
                r"(?!['\"]?\[REDACTADO\])['\"]?[^\s'\"]{6,}['\"]?"), r"\1\2[REDACTADO]"),
]
TARJETA = re.compile(r"\b(?:\d[ \-]?){15,16}\b")


# ---------------------------------------------------------------- utilidades
def base_dir() -> Path:
    env = os.environ.get("SUPERHERMES_DIR")
    if env:
        return Path(env).expanduser()
    if RUTA_GUARDADA.is_file():
        base = Path(RUTA_GUARDADA.read_text(encoding="utf-8").strip())
        if not base.parent.is_dir():
            sys.exit(f"ERROR: el disco D no está montado ({base.parent} no existe). "
                     "Avísale a Walter: debe abrir el disco una vez en el explorador de archivos.")
        return base
    for cand in (Path("/mnt/d/SuperHermes"), Path("D:/SuperHermes")):
        if cand.parent.exists():
            return cand
    sys.exit("ERROR: no sé dónde está el disco D. Corre primero: "
             "superhermes.py init --ruta /media/<usuario>/<disco>")


def ahora() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def slug(texto: str) -> str:
    s = re.sub(r"[^\w\-]+", "-", texto.strip().lower(), flags=re.UNICODE).strip("-")
    return s[:60] or "general"


def luhn(num: str) -> bool:
    total, par = 0, False
    for d in reversed(num):
        n = int(d)
        if par:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
        par = not par
    return total % 10 == 0


def tiene_secreto(texto: str) -> bool:
    if any(p.search(texto) for p, _ in SECRETOS):
        return True
    for m in TARJETA.finditer(texto):
        num = re.sub(r"\D", "", m.group())
        if num[0] in "3456" and luhn(num):
            return True
    return False


def redactar(texto: str) -> tuple[str, int]:
    n = 0
    for p, repl in SECRETOS:
        texto, k = p.subn(repl, texto)
        n += k
    return texto, n


def asegurar_registros(base: Path, verbose: bool = False):
    """Mantiene roadmap.md y test-10dias.md en D\\SuperHermes\\registros con enlace desde ~/.hermes.
    Si una escritura de Hermes reemplazó el enlace por un archivo normal, lo vuelve a mudar a D
    (gana la versión nueva; la anterior se guarda con fecha si no es un simple agregado)."""
    reg = base / "registros"
    reg.mkdir(parents=True, exist_ok=True)
    for nombre in REGISTROS:
        origen, destino = HERMES_HOME / nombre, reg / nombre
        if origen.is_symlink():
            if verbose:
                print(f"  {nombre}: OK en {destino}")
            continue
        if origen.is_file():
            nuevo = origen.read_bytes()
            if destino.exists():
                viejo = destino.read_bytes()
                if viejo != nuevo and not nuevo.startswith(viejo):
                    sello = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
                    shutil.copy2(destino, destino.with_name(f"{destino.stem}.{sello}{destino.suffix}"))
            destino.write_bytes(nuevo)
            if destino.read_bytes() != nuevo:
                sys.exit(f"ERROR: la copia de {nombre} en D no coincide; no se movió nada.")
            origen.unlink()
            print(f"  {nombre}: guardado en {destino}")
        elif not destino.exists():
            destino.touch()
            print(f"  {nombre}: creado en {destino}")
        HERMES_HOME.mkdir(parents=True, exist_ok=True)
        origen.symlink_to(destino)


def leer_texto(arg: str) -> str:
    texto = sys.stdin.read() if arg == "-" else arg
    texto = texto.strip()
    if not texto:
        sys.exit("ERROR: texto vacío.")
    return texto


def conectar(base: Path) -> sqlite3.Connection:
    db = base / "superhermes.db"
    con = sqlite3.connect(db, timeout=15)
    con.execute("PRAGMA journal_mode=DELETE")  # seguro en discos de Windows montados en WSL
    con.executescript("""
        CREATE TABLE IF NOT EXISTS entradas(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL, tipo TEXT NOT NULL, tema TEXT NOT NULL,
            tags TEXT DEFAULT '', texto TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS meta(clave TEXT PRIMARY KEY, valor TEXT);
    """)
    try:
        con.executescript("""
            CREATE VIRTUAL TABLE IF NOT EXISTS entradas_fts USING fts5(
                tema, tags, texto, content='entradas', content_rowid='id',
                tokenize='unicode61 remove_diacritics 2');
            CREATE TRIGGER IF NOT EXISTS entradas_ai AFTER INSERT ON entradas BEGIN
                INSERT INTO entradas_fts(rowid, tema, tags, texto)
                VALUES (new.id, new.tema, new.tags, new.texto);
            END;
        """)
        con.execute("INSERT OR REPLACE INTO meta VALUES('fts','1')")
    except sqlite3.OperationalError:
        con.execute("INSERT OR REPLACE INTO meta VALUES('fts','0')")
    con.commit()
    return con


def usa_fts(con) -> bool:
    row = con.execute("SELECT valor FROM meta WHERE clave='fts'").fetchone()
    return bool(row and row[0] == "1")


def insertar(base: Path, tipo: str, tema: str, texto: str, tags: str = "") -> int:
    if tiene_secreto(texto) or tiene_secreto(tags):
        sys.exit("RECHAZADO: el texto parece contener una clave, token, contraseña o tarjeta. "
                 "Nunca se guardan secretos en SuperHermes.")
    con = conectar(base)
    fecha = ahora()
    cur = con.execute("INSERT INTO entradas(fecha,tipo,tema,tags,texto) VALUES(?,?,?,?,?)",
                      (fecha, tipo, tema, tags, texto))
    con.commit()
    eid = cur.lastrowid
    con.close()
    # Copia legible en markdown (sobrevive aunque la base de datos se dañe)
    if tipo == "bitacora":
        md = base / "bitacora" / f"{fecha[:7]}.md"
    else:
        md = base / "memoria" / f"{slug(tema)}.md"
    md.parent.mkdir(parents=True, exist_ok=True)
    with md.open("a", encoding="utf-8") as f:
        etiquetas = f"  \n_tags: {tags}_" if tags else ""
        f.write(f"\n## {fecha} · {tipo} · #{eid}\n{texto}{etiquetas}\n")
    return eid


def imprimir(filas, completo=False):
    for eid, fecha, tipo, tema, tags, texto in filas:
        cuerpo = texto if completo else (texto[:240] + ("…" if len(texto) > 240 else ""))
        print(f"#{eid} · {fecha} · {tipo} · {tema}" + (f" · [{tags}]" if tags else ""))
        print("  " + cuerpo.replace("\n", "\n  "))


# ---------------------------------------------------------------- comandos
def cmd_init(a):
    if a.ruta:
        disco = Path(a.ruta).expanduser().resolve()
        if not disco.is_dir():
            sys.exit(f"ERROR: {disco} no existe. ¿El disco está montado? Ábrelo una vez en el explorador.")
        base = disco if disco.name == "SuperHermes" else disco / "SuperHermes"
        if os.stat(disco).st_dev == os.stat(Path.home()).st_dev:
            print(f"AVISO: {disco} está en el mismo disco del sistema, no en un disco aparte.")
        HERMES_HOME.mkdir(parents=True, exist_ok=True)
        RUTA_GUARDADA.write_text(str(base), encoding="utf-8")
    else:
        base = base_dir()
    for c in CARPETAS:
        (base / c).mkdir(parents=True, exist_ok=True)
    prueba = base / ".prueba_escritura"
    try:
        prueba.write_text("ok", encoding="utf-8")
        prueba.unlink()
    except OSError as e:
        sys.exit(f"ERROR: no puedo escribir en {base} ({e}). Si es una partición de Windows, "
                 "puede estar en solo lectura por el inicio rápido de Windows.")
    conectar(base).close()
    leeme = base / "LEEME.md"
    if not leeme.exists():
        leeme.write_text(__doc__, encoding="utf-8")
    print(f"SuperHermes listo en {base}")
    asegurar_registros(base, verbose=True)
    libre = shutil.disk_usage(base).free / 1e9
    print(f"Espacio libre en el disco: {libre:.1f} GB")


def cmd_guardar(a):
    if a.tipo not in TIPOS or a.tipo == "bitacora":
        sys.exit(f"ERROR: tipo debe ser uno de {', '.join(t for t in TIPOS if t != 'bitacora')}")
    eid = insertar(base_dir(), a.tipo, a.tema.strip(), leer_texto(a.texto), a.tags.strip())
    print(f"Guardado #{eid} ({a.tipo} · {a.tema})")


def cmd_bitacora(a):
    eid = insertar(base_dir(), "bitacora", a.tema.strip(), leer_texto(a.texto))
    print(f"Bitácora #{eid} guardada")


def cmd_buscar(a):
    con = conectar(base_dir())
    palabras = re.findall(r"\w+", a.consulta, flags=re.UNICODE)
    if not palabras:
        sys.exit("ERROR: consulta vacía.")
    filtro_tipo = " AND e.tipo = ?" if a.tipo else ""
    extra = [a.tipo] if a.tipo else []
    filas = []
    if usa_fts(con):
        for union in (" ", " OR "):  # primero todas las palabras; si no hay, cualquiera
            q = union.join(f'"{p}"*' for p in palabras)
            filas = con.execute(
                "SELECT e.id,e.fecha,e.tipo,e.tema,e.tags,e.texto FROM entradas_fts f "
                "JOIN entradas e ON e.id=f.rowid WHERE entradas_fts MATCH ?" + filtro_tipo +
                " ORDER BY bm25(entradas_fts), e.id DESC LIMIT ?", [q, *extra, a.n]).fetchall()
            if filas:
                break
    else:
        cond = " OR ".join("(e.texto LIKE ? OR e.tema LIKE ? OR e.tags LIKE ?)" for _ in palabras)
        params = [f"%{p}%" for p in palabras for _ in range(3)]
        filas = con.execute(
            "SELECT e.id,e.fecha,e.tipo,e.tema,e.tags,e.texto FROM entradas e WHERE (" + cond + ")" +
            filtro_tipo + " ORDER BY e.id DESC LIMIT ?", [*params, *extra, a.n]).fetchall()
    con.close()
    if not filas:
        print("Sin resultados en la memoria.")
        return
    imprimir(filas)


def cmd_ver(a):
    con = conectar(base_dir())
    fila = con.execute("SELECT id,fecha,tipo,tema,tags,texto FROM entradas WHERE id=?", (a.id,)).fetchone()
    con.close()
    if not fila:
        sys.exit(f"No existe la entrada #{a.id}")
    imprimir([fila], completo=True)


def cmd_contexto(a):
    base = base_dir()
    asegurar_registros(base)  # repara enlaces si una escritura los rompió
    con = conectar(base)
    sel = "SELECT id,fecha,tipo,tema,tags,texto FROM entradas WHERE tipo=? ORDER BY id DESC LIMIT ?"
    bit = con.execute(sel, ("bitacora", a.n)).fetchall()
    lec = con.execute(sel, ("leccion", 5)).fetchall()
    con.close()
    print("== Últimas sesiones (bitácora) ==")
    imprimir(list(reversed(bit))) if bit else print("  (vacía)")
    print("== Últimas lecciones ==")
    imprimir(list(reversed(lec))) if lec else print("  (ninguna)")


def cmd_ruta(a):
    base = base_dir()
    if a.carpeta == "archivos":
        p = base / "archivos" / dt.date.today().isoformat()
    elif a.carpeta in CARPETAS:
        p = base / a.carpeta
    else:
        p = base
    p.mkdir(parents=True, exist_ok=True)
    print(p)


def cmd_respaldo(a):
    base = base_dir()
    destino = base / "respaldos" / dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    destino.mkdir(parents=True, exist_ok=True)
    copiados = redactados = omitidos = 0

    def copiar(src: Path, dst: Path):
        nonlocal copiados, redactados, omitidos
        if EXCLUIR.search(src.name) or src.is_symlink():
            omitidos += 1
            return
        tam = src.stat().st_size
        if tam > 20_000_000:
            omitidos += 1
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        datos = src.read_bytes()
        try:
            texto = datos.decode("utf-8")
            texto, n = redactar(texto)
            redactados += n
            dst.write_text(texto, encoding="utf-8")
        except UnicodeDecodeError:
            dst.write_bytes(datos)
        copiados += 1

    for nombre in RESPALDO_INCLUIR:
        src = HERMES_HOME / nombre
        if src.is_file():
            copiar(src, destino / nombre)
        elif src.is_dir():
            for f in src.rglob("*"):
                if f.is_file() and not any(EXCLUIR.search(p) for p in f.relative_to(src).parts):
                    copiar(f, destino / nombre / f.relative_to(src))
    # Conservar solo los últimos respaldos
    todos = sorted(p for p in (base / "respaldos").iterdir() if p.is_dir())
    for viejo in todos[:-RESPALDOS_A_CONSERVAR]:
        shutil.rmtree(viejo)
    print(f"Respaldo en {destino}: {copiados} archivos, {redactados} secretos redactados, "
          f"{omitidos} omitidos. Se conservan los últimos {RESPALDOS_A_CONSERVAR}.")


def cmd_stats(a):
    base = base_dir()
    con = conectar(base)
    total = con.execute("SELECT COUNT(*) FROM entradas").fetchone()[0]
    por_tipo = con.execute("SELECT tipo, COUNT(*) FROM entradas GROUP BY tipo ORDER BY 2 DESC").fetchall()
    temas = con.execute("SELECT COUNT(DISTINCT tema) FROM entradas WHERE tipo!='bitacora'").fetchone()[0]
    fts = usa_fts(con)
    con.close()
    resp = sorted(p.name for p in (base / "respaldos").glob("*") if p.is_dir())
    tam = (base / "superhermes.db").stat().st_size / 1e6
    libre = shutil.disk_usage(base).free / 1e9
    print(f"SuperHermes v{VERSION} en {base}")
    print(f"Entradas: {total} · temas: {temas} · " + ", ".join(f"{t}: {n}" for t, n in por_tipo))
    print(f"Base de datos: {tam:.2f} MB · búsqueda: {'FTS5' if fts else 'básica'}")
    print(f"Último respaldo: {resp[-1] if resp else 'ninguno'} · disco libre: {libre:.1f} GB")


def main():
    p = argparse.ArgumentParser(prog="superhermes", description="Memoria a largo plazo de Hermes en el disco D (carpeta SuperHermes)")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init", help="crea la estructura y muda roadmap/test a D")
    i.add_argument("--ruta", default="", help="carpeta del disco D, ej. /media/walas/DATOS")
    i.set_defaults(f=cmd_init)
    g = sub.add_parser("guardar", help="guarda un aprendizaje")
    g.add_argument("--tema", required=True)
    g.add_argument("--texto", required=True, help="texto, o - para leer de stdin")
    g.add_argument("--tipo", default="nota", help="nota | leccion | procedimiento | dato")
    g.add_argument("--tags", default="")
    g.set_defaults(f=cmd_guardar)
    b = sub.add_parser("buscar", help="busca en la memoria")
    b.add_argument("consulta")
    b.add_argument("--n", type=int, default=5)
    b.add_argument("--tipo", default="")
    b.set_defaults(f=cmd_buscar)
    v = sub.add_parser("ver", help="muestra una entrada completa")
    v.add_argument("id", type=int)
    v.set_defaults(f=cmd_ver)
    bi = sub.add_parser("bitacora", help="registra lo hecho en la sesión")
    bi.add_argument("--texto", required=True, help="texto, o - para leer de stdin")
    bi.add_argument("--tema", default="sesion")
    bi.set_defaults(f=cmd_bitacora)
    c = sub.add_parser("contexto", help="resumen de sesiones anteriores y lecciones")
    c.add_argument("--n", type=int, default=8)
    c.set_defaults(f=cmd_contexto)
    r = sub.add_parser("ruta", help="imprime la ruta de una carpeta de SuperHermes")
    r.add_argument("carpeta", nargs="?", default="archivos", help=" | ".join(CARPETAS))
    r.set_defaults(f=cmd_ruta)
    sub.add_parser("respaldo", help="respalda skills, SOUL.md, config y memorias (sin claves)").set_defaults(f=cmd_respaldo)
    sub.add_parser("stats", help="estado de la memoria").set_defaults(f=cmd_stats)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()