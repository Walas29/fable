"""yaml_compat (FABLE B11, 13 nov 2026) — `safe_load` que funciona con cualquier Python que lance los cron.

Hermes lanza los scripts de cron con su Python base, que no trae PyYAML, ni `hermes_yaml`, ni `ruamel`
(comprobado el 13 nov). Orden: PyYAML -> hermes_yaml -> el Python del sistema (/usr/bin/python3, que
trae PyYAML por el paquete `python3-yaml` de la distribución) convirtiendo a JSON. Solo lectura.
"""
import json
import subprocess

_SISTEMA = "/usr/bin/python3"
_CONVERSOR = "import sys,json,yaml;json.dump(yaml.safe_load(sys.stdin.read()),sys.stdout)"


def safe_load(texto):
    if hasattr(texto, "read"):
        texto = texto.read()
    if isinstance(texto, bytes):
        texto = texto.decode("utf-8")
    try:
        import yaml
        return yaml.safe_load(texto)
    except ModuleNotFoundError:
        pass
    try:
        import hermes_yaml
        return hermes_yaml.safe_load(texto)
    except ModuleNotFoundError:
        pass
    r = subprocess.run([_SISTEMA, "-I", "-c", _CONVERSOR], input=texto, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise RuntimeError("yaml_compat: ningún cargador YAML disponible (PyYAML, hermes_yaml ni " + _SISTEMA + ")")
    return json.loads(r.stdout)
