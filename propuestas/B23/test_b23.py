"""Prueba B23 con pactl simulado: extrae las funciones de jarvis_voz.py (sin importarlo) y las ejecuta."""
import ast, contextlib, json, os, sys, types
RUTA = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.openjarvis/jarvis_voz.py")
arbol = ast.parse(open(RUTA, encoding="utf-8").read())
fns = [n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in ("silenciar_otros_audios", "_devolver_por_nombre")]
flujos = {}
def run(cmd, **k):
    if cmd[1:3] == ["-f", "json"]:
        return types.SimpleNamespace(stdout=json.dumps([{"index": i, "mute": m, "properties": {"application.name": n, "application.process.id": "1"}} for i, (n, m) in flujos.items()]))
    if cmd[1] == "set-sink-input-mute":
        i = int(cmd[2])
        if i in flujos: flujos[i] = (flujos[i][0], cmd[3] == "1")
    return types.SimpleNamespace(stdout="")
g = {"subprocess": types.SimpleNamespace(run=run), "json": json, "os": os, "contextlib": contextlib, "print": lambda *a, **k: None}
exec(compile(ast.Module(body=fns, type_ignores=[]), RUTA, "exec"), g)
f = 0
def ver(c, m):
    global f; print(("ok    " if c else "FALLA ") + m); f |= not c
# 1) caso normal: se silencia y se devuelve
flujos.clear(); flujos.update({10: ("Google Chrome", False), 5: ("Spotify", True)})
with g["silenciar_otros_audios"](): ver(flujos[10][1], "Chrome silenciado mientras escucha")
ver(not flujos[10][1], "Chrome devuelto (mismo número)"); ver(flujos[5][1], "lo que usted silenció sigue silenciado")
# 2) Chrome reabre su flujo durante la escucha y nace silenciado (el fallo del 16 nov)
flujos.clear(); flujos.update({10: ("Google Chrome", False), 5: ("Spotify", True)})
with g["silenciar_otros_audios"](): del flujos[10]; flujos[11] = ("Google Chrome", True)
ver(not flujos[11][1], "Chrome con número nuevo devuelto por nombre"); ver(flujos[5][1], "Spotify (silenciado por usted) intacto")
# 3) pactl falla: no rompe la escucha
g["subprocess"].run = lambda *a, **k: (_ for _ in ()).throw(OSError("sin pactl"))
try:
    with g["silenciar_otros_audios"](): pass
    ver(True, "sin pactl la escucha sigue")
except Exception as e: ver(False, f"sin pactl rompe: {e}")
print("RESULTADO:", "TODO BIEN" if not f else "HAY FALLAS"); sys.exit(f)
