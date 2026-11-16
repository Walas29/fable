"""J1 — tareas reales y verificables para medir la orquestación (DeepSeek dirige, modelos gratis ejecutan). Sin red: todo en la carpeta del laboratorio."""
import csv, json, os, re, subprocess, sys
from pathlib import Path

DELEGA = ("Trabajas en la carpeta {w}. Eres el DIRECTOR: planifica, reparte el trabajo con la herramienta delegate_task "
          "(un subagente por parte, con instrucciones completas y la ruta exacta), revisa lo que devuelvan y corrige si algo falla. "
          "No hagas tú el trabajo de los subagentes salvo para verificar. Al final responde en una línea: HECHO o FALLÓ y por qué.\n\nTAREA: ")
TAREAS = {
    "programacion": "Crea {w}/primos.py con la función es_primo(n) (n entero; 0, 1 y negativos no son primos) y {w}/test_primos.py con al menos 6 pruebas "
                    "unittest. Ejecuta las pruebas y deja que pasen todas.",
    "depuracion":   "En {w}/calc.py hay un error: las pruebas de {w}/test_calc.py fallan. Encuentra la causa, corrígela en calc.py sin tocar las pruebas, "
                    "y comprueba que pasan.",
    "analisis":     "Lee {w}/ventas.csv (columnas fecha,producto,unidades,precio). Calcula el ingreso total (unidades*precio) por mes AAAA-MM y escríbelo en "
                    "{w}/por_mes.json como un objeto {{\"AAAA-MM\": total_redondeado_a_2_decimales}}.",
    "documentacion": "Resume {w}/B20-caja.md en {w}/resumen.md: título y entre 5 y 8 viñetas en español claro para alguien no técnico. Debe mencionar "
                     "bubblewrap y qué NO cubre la caja.",
}

def preparar(w: Path, fable: Path):
    w.mkdir(parents=True, exist_ok=True)
    (w / "calc.py").write_text("def promedio(xs):\n    return sum(xs) / (len(xs) + 1)\n\ndef maximo(xs):\n    return max(xs)\n")
    (w / "test_calc.py").write_text("import unittest\nfrom calc import promedio, maximo\nclass T(unittest.TestCase):\n"
                                    "    def test_prom(self): self.assertEqual(promedio([2, 4, 6]), 4)\n    def test_max(self): self.assertEqual(maximo([1, 9, 3]), 9)\n"
                                    "if __name__ == '__main__': unittest.main()\n")
    filas = [("2026-09-03", "a", 2, 10.5), ("2026-09-20", "b", 1, 99.99), ("2026-10-01", "a", 4, 10.5), ("2026-10-31", "c", 3, 7.25), ("2026-11-02", "b", 2, 99.99)]
    with open(w / "ventas.csv", "w", newline="") as f:
        c = csv.writer(f); c.writerow(["fecha", "producto", "unidades", "precio"]); c.writerows(filas)
    (w / "B20-caja.md").write_text((fable / "docs" / "B20-caja.md").read_text())

def _pytest(w, archivo):
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q", archivo], cwd=w, capture_output=True, text=True, timeout=60)
    return r.returncode == 0

def verificar(nombre, w: Path):
    try:
        if nombre == "programacion":
            if not ((w / "primos.py").exists() and (w / "test_primos.py").exists()): return False, "faltan archivos"
            ns = {}; exec((w / "primos.py").read_text(), ns); f = ns["es_primo"]
            casos = {-7: False, 0: False, 1: False, 2: True, 3: True, 4: False, 17: True, 21: False, 97: True, 100: False}
            malos = [n for n, e in casos.items() if f(n) != e]
            n_pruebas = len(re.findall(r"def test", (w / "test_primos.py").read_text()))
            ok = not malos and n_pruebas >= 6 and _pytest(w, "test_primos.py")
            return ok, f"errores en {malos}, {n_pruebas} pruebas"
        if nombre == "depuracion":
            intactas = "assertEqual(promedio([2, 4, 6]), 4)" in (w / "test_calc.py").read_text()
            return (intactas and _pytest(w, "test_calc.py")), f"pruebas intactas={intactas}"
        if nombre == "analisis":
            esperado = {"2026-09": 120.99, "2026-10": 63.75, "2026-11": 199.98}
            got = json.loads((w / "por_mes.json").read_text())
            ok = set(got) == set(esperado) and all(abs(float(got[k]) - v) < 0.011 for k, v in esperado.items())
            return ok, f"obtenido {got}"
        if nombre == "documentacion":
            t = (w / "resumen.md").read_text(); vinetas = len(re.findall(r"^\s*[-*•]\s", t, re.M))
            ok = 5 <= vinetas <= 8 and "bubblewrap" in t.lower() and re.search(r"no cubre|no protege|fuera de la caja|computer_use", t, re.I) is not None
            return bool(ok), f"{vinetas} viñetas"
    except Exception as e:  # noqa: BLE001
        return False, f"{e.__class__.__name__}: {e}"[:160]
    return False, "tarea desconocida"

LINEA = re.compile(r"API call #\d+: model=(?P<m>\S+) provider=(?P<p>\S+) in=(?P<i>\d+) out=(?P<o>\d+).*?latency=(?P<l>[\d.]+)s(?:.*?cache=(?P<c>\d+)/)?")
def metricas(log: Path):
    por = {}; delegaciones = 0
    if not log.exists(): return {"modelos": {}, "delegaciones": 0}
    for l in log.read_text(errors="replace").splitlines():
        if "delegate_task" in l and ("tool delegate_task" in l or "Tool delegate_task" in l): delegaciones += 1
        m = LINEA.search(l)
        if m:
            d = por.setdefault(m["m"], {"llamadas": 0, "in": 0, "out": 0, "cache": 0, "seg": 0.0})
            d["llamadas"] += 1; d["in"] += int(m["i"]); d["out"] += int(m["o"]); d["cache"] += int(m["c"] or 0); d["seg"] += float(m["l"])
    return {"modelos": por, "delegaciones": delegaciones}

if __name__ == "__main__":
    accion, w = sys.argv[1], Path(sys.argv[2])
    if accion == "preparar": preparar(w, Path(sys.argv[3]))
    elif accion == "prompt": print(DELEGA.format(w=w) + TAREAS[sys.argv[3]].format(w=w))
    elif accion == "verificar": ok, det = verificar(sys.argv[3], w); print(json.dumps({"ok": ok, "detalle": det}, ensure_ascii=False))
    elif accion == "metricas": print(json.dumps(metricas(w), ensure_ascii=False))
