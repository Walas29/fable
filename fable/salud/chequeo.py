#!/usr/bin/env python3
"""Chequeo de salud del ecosistema FABLE (Jarvis + Hermes + Ollama).

SOLO INFORMA (Nivel 0 de la Constitución): no reinicia, no mata, no cambia nada.
Única excepción (16 nov, autorizada): chequear_audio devuelve el sonido a Chrome si quedó silenciado (reversible).
Lee /proc, systemd --user, puertos locales y archivos de configuración; nunca imprime claves.

Uso:
  python3 chequeo.py            -> imprime el informe y lo guarda en fable/salud/informes/
  python3 chequeo.py --solo-pantalla
  python3 chequeo.py --json     -> además, datos crudos en JSON (para el router o un cron)

Salida: markdown con un estado global OK / ATENCIÓN / CRÍTICO y la lista de hallazgos.
"""
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

HOME = Path.home()
HERMES = HOME / ".hermes"
JARVIS = HOME / ".openjarvis"
SUPERHERMES = Path("/mnt/Datos/SuperHermes")
AQUI = Path(__file__).resolve().parent
INFORMES = AQUI / "informes"

UMBRAL_RAM_CRITICA_MB = 1000
UMBRAL_RAM_ATENCION_MB = 2000
UMBRAL_CARGA = 1.0  # carga por hilo lógico


# ------------------------------------------------------------------ utilidades
def sh(cmd: list[str], timeout: float = 5) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"<error: {e.__class__.__name__}>"


def puerto_abierto(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def http_get(url: str, timeout: float = 3.0) -> tuple[int | None, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 (solo localhost)
            return r.status, r.read(4000).decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        return None, e.__class__.__name__


def meminfo() -> dict[str, int]:
    d: dict[str, int] = {}
    for linea in Path("/proc/meminfo").read_text().splitlines():
        k, v = linea.split(":", 1)
        d[k] = int(v.strip().split()[0]) // 1024  # MB
    return d


def procesos() -> list[dict]:
    out = sh(["ps", "-eo", "pid,ppid,rss,etimes,pcpu,args", "--no-headers"], timeout=10)
    lista = []
    for linea in out.splitlines():
        partes = linea.split(None, 5)
        if len(partes) < 6:
            continue
        pid, ppid, rss, et, cpu, args = partes
        lista.append({"pid": int(pid), "ppid": int(ppid), "rss_mb": int(rss) // 1024,
                      "segundos": int(et), "cpu": float(cpu), "cmd": args})
    return lista


def modo(p: Path) -> str | None:
    try:
        return oct(p.stat().st_mode & 0o777)[2:]
    except OSError:
        return None


# ------------------------------------------------------------------ chequeos
class Informe:
    def __init__(self) -> None:
        self.hallazgos: list[tuple[str, str]] = []  # (nivel, texto)
        self.datos: dict = {}
        self.secciones: list[str] = []

    def ok(self, t: str) -> None: self.hallazgos.append(("OK", t))
    def aviso(self, t: str) -> None: self.hallazgos.append(("ATENCIÓN", t))
    def critico(self, t: str) -> None: self.hallazgos.append(("CRÍTICO", t))

    @property
    def estado(self) -> str:
        niveles = {n for n, _ in self.hallazgos}
        if "CRÍTICO" in niveles:
            return "CRÍTICO"
        if "ATENCIÓN" in niveles:
            return "ATENCIÓN"
        return "OK"


def chequear_hardware(inf: Informe) -> None:
    m = meminfo()
    disp = m.get("MemAvailable", 0)
    total = m.get("MemTotal", 0)
    swap_usado = m.get("SwapTotal", 0) - m.get("SwapFree", 0)
    carga1, carga5, carga15 = (float(x) for x in Path("/proc/loadavg").read_text().split()[:3])
    hilos = os.cpu_count() or 1
    inf.datos["hardware"] = {"ram_total_mb": total, "ram_disponible_mb": disp,
                             "swap_usado_mb": swap_usado, "carga": [carga1, carga5, carga15], "hilos": hilos}
    inf.secciones.append(
        f"## Hardware\n- RAM: {disp} MB disponibles de {total} MB · swap usado {swap_usado} MB\n"
        f"- Carga: {carga1} / {carga5} / {carga15} en {hilos} hilos lógicos")
    if disp < UMBRAL_RAM_CRITICA_MB:
        inf.critico(f"RAM disponible {disp} MB (< {UMBRAL_RAM_CRITICA_MB}): riesgo de swap total y caída de agentes")
    elif disp < UMBRAL_RAM_ATENCION_MB:
        inf.aviso(f"RAM disponible {disp} MB (< {UMBRAL_RAM_ATENCION_MB}): margen estrecho")
    else:
        inf.ok(f"RAM disponible {disp} MB")
    if carga5 / hilos > UMBRAL_CARGA:
        inf.aviso(f"Carga 5 min {carga5} supera {hilos} hilos: CPU saturada")


def chequear_discos(inf: Informe) -> None:
    import shutil
    lineas = ["## Discos"]
    for ruta in (Path("/"), Path("/mnt/Datos")):
        if not ruta.exists():
            lineas.append(f"- {ruta}: no existe")
            continue
        u = shutil.disk_usage(ruta)
        libre_gb = u.free / 1e9
        lineas.append(f"- {ruta}: {libre_gb:.0f} GB libres de {u.total/1e9:.0f} GB")
        if libre_gb < 5:
            inf.critico(f"{ruta}: solo {libre_gb:.1f} GB libres")
    montado = os.path.ismount("/mnt/Datos")
    lineas.append(f"- /mnt/Datos montado: {'sí' if montado else 'NO'} · SuperHermes: {'presente' if SUPERHERMES.is_dir() else 'AUSENTE'}")
    if not montado or not SUPERHERMES.is_dir():
        inf.aviso("Disco D / SuperHermes no disponible: la memoria larga de Hermes no se puede leer ni respaldar")
    inf.secciones.append("\n".join(lineas))


def chequear_servicios(inf: Informe) -> None:
    lineas = ["## Servicios systemd (usuario)"]
    for s in ("hermes-gateway", "hermes-presencia"):
        est = sh(["systemctl", "--user", "is-active", s]) or "desconocido"
        lineas.append(f"- {s}: {est}")
        (inf.ok if est == "active" else inf.critico)(f"{s}: {est}")
    inf.datos["servicios"] = lineas[1:]
    inf.secciones.append("\n".join(lineas))


def chequear_procesos(inf: Informe) -> None:
    ps = procesos()
    jarvis = [p for p in ps if "jarvis_voz.py" in p["cmd"] and "python" in p["cmd"]]
    gateway = [p for p in ps if "gateway" in p["cmd"] and "hermes" in p["cmd"] and "run" in p["cmd"]]
    harness = [p for p in ps if "browser_harness.daemon" in p["cmd"]]
    chrome = [p for p in ps if re.search(r"(^|/)(chrome|chromium)(\s|$)", p["cmd"].split()[0] if p["cmd"] else "")]
    ollama = [p for p in ps if p["cmd"].startswith("/usr/local/bin/ollama") or p["cmd"].startswith("ollama")]
    presencia = [p for p in ps if "presencia.py" in p["cmd"]]

    def fmt(ls: list[dict]) -> str:
        return ", ".join(f"PID {p['pid']} ({p['rss_mb']} MB, {p['segundos']//3600} h {p['segundos']%3600//60} min)" for p in ls) or "ninguno"

    lineas = ["## Procesos",
              f"- Jarvis (jarvis_voz.py): {fmt(jarvis)}",
              f"- Hermes gateway: {fmt(gateway)}",
              f"- Hermes presencia: {fmt(presencia)}",
              f"- Ollama: {fmt(ollama)}",
              f"- browser_harness.daemon: {len(harness)} → {fmt(harness)}",
              f"- Chrome/Chromium: {len(chrome)} procesos, {sum(p['rss_mb'] for p in chrome)} MB en total"]
    inf.datos["procesos"] = {"jarvis": [p["pid"] for p in jarvis], "gateway": [p["pid"] for p in gateway],
                             "harness": [p["pid"] for p in harness], "chrome_mb": sum(p["rss_mb"] for p in chrome)}
    if not jarvis:
        inf.critico("Jarvis no está corriendo (no hay proceso jarvis_voz.py)")
    elif len(jarvis) > 1:
        inf.aviso(f"Hay {len(jarvis)} procesos de Jarvis: posible duplicado")
    if not gateway:
        inf.critico("No hay proceso del gateway de Hermes")

    # Huérfanos: harness vivo sin agentes activos según gateway_state.json
    activos = None
    try:
        activos = json.loads((HERMES / "gateway_state.json").read_text()).get("active_agents")
    except Exception:  # noqa: BLE001
        pass
    lineas.append(f"- Agentes activos según gateway_state.json: {activos}")
    if harness and activos == 0:
        viejos = [p for p in harness if p["segundos"] > 1800]
        if viejos:
            inf.aviso(f"{len(viejos)} browser_harness.daemon con más de 30 min y 0 agentes activos: posibles navegadores huérfanos "
                      f"(el limpiador actual no cubre browser_harness.daemon; propuesta B5)")
    inf.secciones.append("\n".join(lineas))


def chequear_puertos(inf: Informe) -> None:
    lineas = ["## Puertos y APIs locales"]
    # Hermes api_server
    if puerto_abierto("127.0.0.1", 8642):
        st, _ = http_get("http://127.0.0.1:8642/health")
        lineas.append(f"- Hermes api_server 127.0.0.1:8642: abierto · /health → {st}")
        (inf.ok if st == 200 else inf.aviso)(f"Hermes /health responde {st}")
    else:
        lineas.append("- Hermes api_server 127.0.0.1:8642: CERRADO")
        inf.critico("api_server de Hermes cerrado: Jarvis no puede delegar")
    # Ollama
    if puerto_abierto("127.0.0.1", 11434):
        st, cuerpo = http_get("http://127.0.0.1:11434/api/tags")
        modelos = []
        try:
            modelos = [m["name"] for m in json.loads(cuerpo).get("models", [])]
        except Exception:  # noqa: BLE001
            pass
        lineas.append(f"- Ollama 127.0.0.1:11434: abierto · modelos: {', '.join(modelos) or '?'}")
        inf.ok("Ollama responde")
        inf.datos["ollama_modelos"] = modelos
    else:
        lineas.append("- Ollama 127.0.0.1:11434: CERRADO")
        inf.aviso("Ollama cerrado: sin respaldo local para Jarvis")
    # Exposición: ¿algo de Hermes/Ollama escucha fuera de localhost?
    ss = sh(["ss", "-ltnH"])
    expuestos = [l for l in ss.splitlines() if re.search(r"\s(0\.0\.0\.0|\*|\[::\]):(8642|11434)\s", l)]
    if expuestos:
        inf.critico("Hermes u Ollama escuchan en todas las interfaces (expuestos a la red)")
    else:
        lineas.append("- Exposición a la red: ninguna (8642 y 11434 solo en localhost)")
    inf.secciones.append("\n".join(lineas))


def chequear_permisos(inf: Informe) -> None:
    lineas = ["## Permisos"]
    sensibles = {HERMES / ".env": "600", HERMES / "auth.json": "600", HERMES / "config.yaml": "600",
                 JARVIS / "hermes.env": "600", JARVIS / "telegram.env": "600", HERMES / "vault": "700"}
    for p, esperado in sensibles.items():
        m = modo(p)
        if m is None:
            continue
        if int(m, 8) & 0o077:
            inf.critico(f"{p} tiene permisos {m}: otros usuarios/procesos pueden leerlo (esperado {esperado})")
        else:
            lineas.append(f"- {p.name}: {m} ✓")
    # Conteo RECURSIVO y sin enlaces simbólicos: en Linux un enlace es siempre 777 y chmod
    # afectaría a su destino (roadmap.md y test-10dias.md apuntan a /mnt/Datos, NTFS sin permisos).
    abiertos: list[str] = []
    for raiz in (HERMES / "skills", HERMES / "memories"):
        if not raiz.is_dir():
            continue
        for p in raiz.rglob("*"):
            if p.is_symlink():
                continue
            m = modo(p)
            if m and int(m, 8) & 0o002:
                abiertos.append(str(p.relative_to(HERMES)))
    m = modo(HERMES / "SOUL.md")
    if m and int(m, 8) & 0o002 and not (HERMES / "SOUL.md").is_symlink():
        abiertos.append("SOUL.md")
    # La cadena de padres decide si esos bits son alcanzables por OTROS usuarios.
    padres = {p: modo(p) for p in (Path.home(), HERMES, HERMES / "skills", HERMES / "memories")}
    alcanzable = all((v is None) or not (int(v, 8) & 0o001 == 0) for v in padres.values())
    lineas.append(f"- Elementos de skills/memorias con escritura para todos (o+w, recursivo, sin enlaces): {len(abiertos)}")
    lineas.append("- Cadena de padres: " + " · ".join(f"{p.name or p}={v}" for p, v in padres.items()))
    inf.datos["permisos_abiertos"] = len(abiertos)
    inf.datos["permisos_padres"] = {str(p): v for p, v in padres.items()}
    if abiertos and alcanzable:
        inf.critico(f"{len(abiertos)} elementos de skills/memorias con escritura para cualquier usuario Y "
                    f"la cadena de directorios padre lo permite: inyección de instrucciones posible (B1)")
    elif abiertos:
        inf.aviso(f"{len(abiertos)} elementos de skills/memorias con o+w, pero los padres ({HERMES.name}=700) "
                  f"bloquean el acceso de otros usuarios: riesgo latente, no explotable hoy "
                  f"(propuesta B1: propuestas/B1/permisos-b1.sh)")
    inf.secciones.append("\n".join(lineas))


def chequear_cron(inf: Informe) -> None:
    lineas = ["## Tareas programadas"]
    try:
        d = json.loads((HERMES / "cron" / "jobs.json").read_text())
        jobs = d.get("jobs", d) if isinstance(d, dict) else d
        jobs = list(jobs.values()) if isinstance(jobs, dict) else jobs
        # jobs.json de Hermes usa 'enabled' (True/False) y 'state' ('scheduled'/'paused'); NO existe 'paused'.
        pausados = [j["name"] for j in jobs if not j.get("enabled", True)]
        activos = [j["name"] for j in jobs if j.get("enabled", True)]
        lineas.append(f"- Cron de Hermes: {len(activos)} activos ({', '.join(activos) or '-'}) · {len(pausados)} pausados ({', '.join(pausados) or '-'})")
        inf.datos["cron_hermes"] = {"activos": activos, "pausados": pausados}
        if "limpiar-navegadores" in pausados:
            inf.aviso("Cron 'limpiar-navegadores' pausado: los Chromium huérfanos no se limpian solos (propuesta B5)")
        # Trabajos activos cuya última ejecución falló (13 nov: el auditor llevaba ~19 h roto sin que nadie lo viera)
        vigilancia = {"auditor", "revision-diaria", "autoevaluacion-semanal"}
        ahora = datetime.now().astimezone()
        futuros = []
        for j in jobs:
            if not j.get("enabled", True):
                continue
            if j.get("last_status") not in (None, "", "ok"):  # error, blocked_config, etc. (13 nov: sesion-reposo bloqueada sin aviso)
                err = j.get("last_error") or ""
                m = re.search(r"No module named '([^']+)'", err)
                causa = f"falta el módulo {m.group(1)}" if m else (err.strip().splitlines() or ["sin detalle"])[0][:80]
                txt = f"Cron '{j['name']}' falló en su última ejecución: {causa}" + (" (propuesta B11)" if m and m.group(1) == "yaml" else "")
                (inf.critico if j["name"] in vigilancia else inf.aviso)(txt)
            try:
                lr = datetime.fromisoformat(str(j.get("last_run_at")))
                if lr.tzinfo and (lr - ahora).total_seconds() > 600:
                    futuros.append(j["name"])
            except ValueError:
                pass
        if futuros:
            inf.aviso(f"Reloj: {len(futuros)} cron registran su última ejecución en el futuro; quedan desfasados hasta esa hora (propuesta B12)")
    except Exception as e:  # noqa: BLE001
        lineas.append(f"- Cron de Hermes: no se pudo leer ({e.__class__.__name__})")
    if sh(["timedatectl", "show", "-p", "LocalRTC", "--value"]) == "yes":
        inf.aviso("Reloj: el sistema lee el reloj de hardware como hora local; si guarda UTC, cada arranque empieza adelantado (propuesta B12)")
    try:
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=5); ct, err, rc = r.stdout, r.stderr, r.returncode
    except Exception as e:  # noqa: BLE001
        ct, err, rc = "", str(e), 1
    if rc != 0 and re.search(r"denied|denegado", err, re.I):   # E1: dentro del encierro el crontab no se puede leer (ni cambiar)
        lineas.append("- puente_cron.py en crontab del usuario: no legible desde el encierro (normal con E1)")
    else:
        lineas.append(f"- puente_cron.py en crontab del usuario: {'sí' if 'puente_cron.py' in ct else 'NO'}")
        if "puente_cron.py" not in ct:
            inf.aviso("puente_cron.py no está en el crontab: las salidas de cron de Hermes no llegan al buzón de Jarvis")
    avisos = JARVIS / "avisos"
    pend = [p for p in avisos.glob("*.txt")] if avisos.is_dir() else []
    lineas.append(f"- Buzón de Jarvis (~/.openjarvis/avisos): {len(pend)} avisos sin entregar")
    inf.secciones.append("\n".join(lineas))


TRABAJO = HOME / "hermes-trabajo"
PY_SISTEMA = "/usr/bin/python3"
REPOSO_GRACIA_H = 3      # una sesión dura menos de 1 h; pasado esto debería haber informe
REPOSO_MAX_DIAS = 3      # días sin ninguna sesión estando activa


def chequear_dependencias(inf: Informe, ahora: datetime | None = None) -> None:
    """Cosas de las que depende la vigilancia y que nadie más mira (13 nov 2026)."""
    import subprocess
    lineas = ["## Dependencias de la vigilancia"]
    # 1) Los cron reparados por B11 caen al PyYAML del sistema vía yaml_compat.py
    if (HERMES / "scripts" / "yaml_compat.py").exists():
        try:
            rc = subprocess.run([PY_SISTEMA, "-I", "-c", "import yaml"], capture_output=True, timeout=10).returncode
        except (OSError, subprocess.SubprocessError):
            rc = -1
        if rc == 0:
            lineas.append(f"- PyYAML en {PY_SISTEMA}: disponible ✓ (lo usan auditor, revision-diaria y el validador)")
        else:
            lineas.append(f"- PyYAML en {PY_SISTEMA}: FALTA")
            inf.critico(f"Falta PyYAML en {PY_SISTEMA}: auditor, revision-diaria y autoevaluacion fallarán "
                        "(reinstalar: sudo apt install python3-yaml)")
    # 2) sesion-reposo activa pero sin producir informes
    reposo = ultima = None
    try:
        d = json.loads((HERMES / "cron" / "jobs.json").read_text())
        jobs = d.get("jobs", d) if isinstance(d, dict) else d
        reposo = next((j for j in jobs if j.get("name") == "sesion-reposo"), None)
        ultima = datetime.fromisoformat(json.loads((HERMES / "cron" / "reposo_state.json").read_text())["ultima"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    if reposo and ultima and reposo.get("enabled", True):
        ahora = ahora or datetime.now()
        d_inf = TRABAJO / "informes"
        marcas = [f.stat().st_mtime for f in d_inf.glob("*.md")] if d_inf.is_dir() else []
        ult_inf = datetime.fromtimestamp(max(marcas)) if marcas else None
        horas = (ahora - ultima).total_seconds() / 3600
        lineas.append(f"- Sesión de reposo: última {ultima:%d/%m %H:%M} · último informe "
                      f"{ult_inf.strftime('%d/%m %H:%M') if ult_inf else 'ninguno'}")
        if horas > REPOSO_MAX_DIAS * 24:
            inf.aviso(f"sesion-reposo está activa pero no hay sesiones desde hace {horas / 24:.0f} días")
        elif horas > REPOSO_GRACIA_H and (ult_inf is None or ult_inf < ultima):
            inf.aviso(f"La sesión de reposo del {ultima:%d/%m %H:%M} no dejó informe en ~/hermes-trabajo/informes")
    inf.secciones.append("\n".join(lineas))


def chequear_modelos(inf: Informe) -> None:
    """Lee solo nombres de modelos/proveedores del config de Hermes (nunca claves)."""
    lineas = ["## Modelos configurados (Hermes)"]
    try:
        txt = (HERMES / "config.yaml").read_text()
        m = re.search(r'^model:\s*\n(?:.*\n)*?\s+default:\s*"?([^"\n]+)"?', txt, re.M)
        prov = re.search(r'^model:\s*\n(?:.*\n)*?\s+provider:\s*"?([^"\n]+)"?', txt, re.M)
        fb = re.findall(r'^\s+-\s+provider:\s*([^\n]+)\n\s+model:\s*([^\n]+)', txt, re.M)
        lineas.append(f"- Principal: {m.group(1) if m else '?'} vía {prov.group(1) if prov else '?'}")
        lineas.append("- Fallbacks: " + (" → ".join(f"{p.strip()}:{mo.strip()}" for p, mo in fb) or "ninguno"))
        inf.datos["modelo_hermes"] = {"principal": m.group(1) if m else None, "fallbacks": fb}
        if m and ":free" not in m.group(1) and prov and prov.group(1) == "openrouter":
            inf.aviso(f"El modelo principal de Hermes ({m.group(1)}) no lleva ':free': puede generar costo")
    except Exception as e:  # noqa: BLE001
        lineas.append(f"- No se pudo leer config.yaml ({e.__class__.__name__})")
    inf.secciones.append("\n".join(lineas))


SALDO_AVISO_USD = 1.0     # por debajo, avisar para que Walter decida recargar o volver a gratis


def chequear_motor(inf: Informe, consultar=None) -> None:
    """B16: si Jarvis está en un motor de pago (DeepSeek), vigilar el SALDO REAL de la cuenta. Sin motor de pago, no hace nada
    (ni red ni claves). `consultar` se inyecta en pruebas."""
    try:
        txt = (HERMES / "config.yaml").read_text()
    except OSError:
        return
    if not re.search(r"^\s+hermes-agent:\s*\n\s+model:\s*deepseek-flash\s*\n\s+provider:\s*deepseek", txt, re.M):
        return
    if consultar is None:
        sys.path.insert(0, str(AQUI.parent.parent / "propuestas" / "B16"))
        try:
            from saldo_deepseek import consultar  # type: ignore
        except ImportError:
            inf.aviso("Motor de pago activo pero falta propuestas/B16/saldo_deepseek.py: no puedo vigilar el saldo")
            return
    r = consultar()
    linea = "## Motor de Jarvis (de pago)\n- deepseek-flash por DeepSeek · "
    if not r.get("ok"):
        inf.aviso(f"No pude leer el saldo de DeepSeek ({r.get('error')}): el gasto no está vigilado en esta pasada")
        linea += "saldo no disponible"
    else:
        usd = r.get("usd")
        linea += f"saldo real {usd} USD · {'disponible' if r.get('disponible') else 'AGOTADO'}"
        inf.datos["saldo_deepseek_usd"] = usd
        if not r.get("disponible"):
            inf.aviso("DeepSeek sin saldo: Jarvis está respondiendo con el respaldo gratuito (recargar, o `bash ~/fable/motor.sh gratis`)")
        elif usd is not None and usd < SALDO_AVISO_USD:
            inf.aviso(f"Saldo de DeepSeek bajo: {usd} USD (umbral {SALDO_AVISO_USD}); al agotarse Jarvis pasa solo al modelo gratuito")
    inf.secciones.append(linea)


def chequear_seguridad(inf: Informe, revisar=None, ahora: float | None = None) -> None:
    """E3: capas de seguridad en su sitio y acciones de riesgo alto de Hermes en la última hora (auditor a posteriori, solo lectura).
    En el aviso van solo los MOTIVOS, nunca las órdenes: el texto llega al buzón y a la voz de Jarvis."""
    import time as _t
    ahora = ahora or _t.time()
    try:
        cfg = (HERMES / "config.yaml").read_text()
    except OSError:
        cfg = ""
    capas = []
    if "# >>> B19 inicio" not in cfg: capas.append("reglas fijas B19")
    if not (Path.home() / ".config/systemd/user/hermes-gateway.service.d/b20-caja.conf").exists(): capas.append("caja B20")
    if capas:
        inf.aviso(f"Falta una capa de seguridad: {', '.join(capas)} (¿una actualización de Hermes la quitó?)")
    if revisar is None:
        sys.path.insert(0, str(AQUI))
        from auditor_posteriori import revisar  # type: ignore
    usos, bloqueos = revisar(ahora - 3700)
    altos = [u for u in usos if u[3] == "ALTO"]
    linea = f"## Seguridad (última hora)\n- {len(usos)} herramientas · {len(altos)} de riesgo alto · {len(bloqueos)} bloqueos"
    if altos:
        motivos = sorted({u[4] for u in altos})
        inf.aviso(f"Hermes hizo {len(altos)} acción(es) de riesgo alto en la última hora ({'; '.join(motivos)}). "
                  "Revisar: python3 ~/fable/fable/salud/auditor_posteriori.py --horas 1")
    inf.secciones.append(linea)


def chequear_audio(inf: Informe, revisar_audio=None) -> None:
    """Incidente 16 nov: Chrome quedó silenciado por el silenciado temporal de Jarvis. Si sigue silenciado tras 40 s,
    se le devuelve el sonido SOLO a Chrome (única acción de este chequeo que cambia algo; reversible) y se avisa."""
    if revisar_audio is None:
        sys.path.insert(0, str(AQUI))
        from audio_navegador import revisar as revisar_audio  # type: ignore
    r = revisar_audio()
    if r["estado"] == "recuperado":
        inf.aviso("Chrome estaba silenciado por el sistema y le devolví el sonido (solo a Chrome). Si vuelve a pasar, avíseme.")
    elif r["estado"] == "silenciado":
        inf.aviso("Chrome sigue silenciado por el sistema y no pude devolverle el sonido: pactl set-sink-input-mute <flujo> 0")
    inf.secciones.append(f"## Audio de Chrome\n- {r['estado']}{(' · ' + r['detalle']) if r['detalle'] else ''}")


def chequear_parches(inf: Informe, revisar_parches=None) -> None:
    """Auditoría 16 nov (R3): avisa si una actualización quitó alguna corrección instalada (E1, E2, E5, E6, B22, B23, B24,
    parche del vigilante). Solo lectura; el aviso dice el comando para reponerla."""
    sys.path.insert(0, str(AQUI))
    import parches  # type: ignore
    falta = (revisar_parches or parches.revisar)()
    for x in falta:
        inf.aviso(f"Falta la corrección «{x}» (¿una actualización la quitó?). Reponer: {parches.REPONER[x]}")
    inf.secciones.append("## Correcciones instaladas\n- " + ("todas puestas" if not falta else f"faltan {len(falta)}"))


def chequear_respaldo(inf: Informe, base: Path | None = None, log: Path | None = None, ahora: float | None = None) -> None:
    """Auditoría 16 nov (paso 3): el respaldo diario al disco D sigue haciéndose. Avisa si el último tiene más de 48 h
    o si la última línea del registro es un PROBLEMA. Solo lectura."""
    import time as _t
    base = base or SUPERHERMES / "respaldos/fable"
    log = log or AQUI.parent.parent / "respaldos/respaldo-diario.log"
    ahora = ahora or _t.time()
    dirs = sorted(p for p in base.glob("20??-??-??_????") if p.is_dir()) if base.is_dir() else []
    if not dirs:
        inf.aviso(f"No encuentro respaldos de FABLE en {base} (¿disco D desmontado?)"); return
    horas = (ahora - dirs[-1].stat().st_mtime) / 3600
    if horas > 48:
        inf.aviso(f"El último respaldo de FABLE en el disco D tiene {horas / 24:.0f} días ({dirs[-1].name}). Revisar: ~/fable/respaldos/respaldo-diario.log")
    try:
        ult = log.read_text(encoding="utf-8").strip().splitlines()[-1]
    except (OSError, IndexError):
        ult = ""
    if "PROBLEMA" in ult:
        inf.aviso(f"El respaldo diario falló: {ult[20:160]}")
    inf.secciones.append(f"## Respaldo\n- último en D: {dirs[-1].name} (hace {horas:.0f} h)")


def chequear_ordenes(inf: Informe, db: Path | None = None, ahora: float | None = None) -> None:
    """Auditoría 16 nov (paso 5): desde B20 Hermes usa terminal sin inicio de sesión (no lee .profile/.bashrc). Si eso deja
    sin alguna herramienta, aparece «command not found» en sus resultados: se avisa con el nombre. Solo lectura."""
    import sqlite3, time as _t
    db = db or HERMES / "state.db"
    ahora = ahora or _t.time()
    try:
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        filas = c.execute("select content from messages where role='tool' and timestamp >= ? and "
                          "(content like '%command not found%' or content like '%orden no encontrada%')", (ahora - 3700,)).fetchall()
    except sqlite3.Error as e:
        inf.secciones.append(f"## Terminal de Hermes\n- no pude leer el registro ({e.__class__.__name__})"); return
    nombres = sorted({m.group(1) for (t,) in filas for m in re.finditer(r"([\w.+-]+): (?:command not found|orden no encontrada)", t or "")})
    if nombres:
        inf.aviso(f"A Hermes le faltaron órdenes en su terminal en la última hora: {', '.join(nombres[:6])}. "
                  "Puede ser el efecto conocido de B20 (terminal sin inicio de sesión): ver trampas-conocidas.")
    inf.secciones.append(f"## Terminal de Hermes\n- órdenes no encontradas (1 h): {len(nombres)}")


# ------------------------------------------------------------------ principal
def chequear() -> Informe:
    """Corre todos los chequeos (solo lectura) y devuelve el informe. Reutilizable (B7)."""
    inf = Informe()
    for f in (chequear_hardware, chequear_discos, chequear_servicios, chequear_procesos,
              chequear_puertos, chequear_permisos, chequear_cron, chequear_dependencias,
              chequear_modelos, chequear_motor, chequear_seguridad, chequear_audio, chequear_parches, chequear_respaldo, chequear_ordenes):
        try:
            f(inf)
        except Exception as e:  # noqa: BLE001
            inf.aviso(f"Chequeo {f.__name__} falló: {e.__class__.__name__}: {e}")
    return inf


def renderizar(inf: Informe, ahora: datetime, segundos: float) -> str:
    cab = [f"# Salud FABLE — {ahora:%Y-%m-%d %H:%M}", "", f"**Estado global: {inf.estado}**", ""]
    for nivel in ("CRÍTICO", "ATENCIÓN"):
        items = [t for n, t in inf.hallazgos if n == nivel]
        if items:
            cab.append(f"### {nivel}")
            cab += [f"- {t}" for t in items]
            cab.append("")
    oks = [t for n, t in inf.hallazgos if n == "OK"]
    if oks:
        cab.append("### OK")
        cab += [f"- {t}" for t in oks]
        cab.append("")
    return "\n".join(cab + inf.secciones) + f"\n\n_Chequeo en {segundos:.1f} s. Solo lectura; nada fue modificado._\n"


def main(argv: list[str]) -> int:
    inicio = time.time()
    inf = chequear()
    ahora = datetime.now()
    md = renderizar(inf, ahora, time.time() - inicio)
    print(md)
    if "--json" in argv:
        print(json.dumps({"estado": inf.estado, "hallazgos": inf.hallazgos, **inf.datos}, ensure_ascii=False, indent=1))
    if "--solo-pantalla" not in argv:
        INFORMES.mkdir(parents=True, exist_ok=True)
        ruta = INFORMES / f"{ahora:%Y-%m-%d_%H%M}.md"
        ruta.write_text(md)
        print(f"Guardado en {ruta}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
