"""Auditoría B13 · punto 2 (ESTÁTICO, sin ejecutar Hermes): claves de `auxiliary` y rutas con model/provider en los
valores por defecto de Hermes, comparadas con lo que el validador conoce. Solo lee archivos y usa `ast`."""
import ast, sys
from pathlib import Path
SRC = Path.home() / ".hermes/hermes-agent/hermes_cli/config_defaults.py"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "config-validator"))
import validate as v

tree = ast.parse(SRC.read_text(encoding="utf-8"))
dc = None
for n in ast.walk(tree):
    if isinstance(n, (ast.Assign, ast.AnnAssign)):
        t = n.targets[0] if isinstance(n, ast.Assign) else n.target
        if isinstance(t, ast.Name) and t.id == "DEFAULT_CONFIG":
            dc = n.value
assert isinstance(dc, ast.Dict)

def claves(d):
    return [k.value for k in d.keys if isinstance(k, ast.Constant)]

def hijo(d, nombre):
    for k, val in zip(d.keys, d.values):
        if isinstance(k, ast.Constant) and k.value == nombre:
            return val

aux = hijo(dc, "auxiliary")
tareas, ajustes = [], []
for k, val in zip(aux.keys, aux.values):
    if not isinstance(k, ast.Constant):
        continue
    (tareas if isinstance(val, (ast.Call, ast.Dict)) else ajustes).append(k.value)
print("auxiliary · tareas (mapas) en Hermes:", sorted(tareas))
print("auxiliary · ajustes escalares en Hermes:", sorted(ajustes))
print("validador v2.3 · AUX_CONOCIDAS:", sorted(v.AUX_CONOCIDAS))
print("validador v2.3 · AUX_AJUSTES  :", sorted(v.AUX_AJUSTES))
falta_t = sorted(set(tareas) - v.AUX_CONOCIDAS)
falta_a = sorted(set(ajustes) - v.AUX_AJUSTES)
print("\nTAREAS de Hermes que el validador NO conoce (darían FALLO 'DESCONOCIDA' si alguien las configura):", falta_t or "ninguna")
print("AJUSTES de Hermes que el validador NO conoce:", falta_a or "ninguno")
print("TAREAS del validador que Hermes ya no tiene (inofensivo):", sorted(v.AUX_CONOCIDAS - set(tareas)) or "ninguna")

# Rutas con model/provider fuera de las auditadas: nivel superior de DEFAULT_CONFIG
print("\nclaves de primer nivel de DEFAULT_CONFIG con 'model'/'provider' dentro, y si el validador las recorre:")
for k, val in zip(dc.keys, dc.values):
    if not isinstance(k, ast.Constant) or not isinstance(val, ast.Dict):
        continue
    hijos = {c for c in claves(val)}
    if hijos & {"model", "provider", "default_model"} and k.value not in v.RUTAS_CONOCIDAS:
        print("   SIN COBERTURA:", k.value, "->", sorted(hijos & {"model", "provider", "default_model"}))
print("   (fin; si no aparece nada, todas están en RUTAS_CONOCIDAS)")
