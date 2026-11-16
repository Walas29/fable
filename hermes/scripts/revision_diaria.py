#!/usr/bin/env python3
"""Revisión diaria de Hermes (sin LLM, 0 tokens).

Revisa:
  1. Que los modelos configurados de OpenRouter sigan costando 0 (API pública).
  2. Modelos gratis nuevos o retirados en OpenRouter (compara con la foto de ayer).
  3. Errores de las últimas 24 h en el log (fallbacks, 429, sobrecarga, Telegram, voz).
  4. RAM, swap, disco y reinicios del gateway.
No toca ninguna configuración. No lee .env ni claves.
"""
import datetime as dt
import json
import os
import re
import subprocess
import urllib.request
from collections import Counter
from pathlib import Path

try:  # B11 (FABLE, 13 nov 2026): el Python de Hermes no trae PyYAML; yaml_compat busca un cargador
    import yaml
except ModuleNotFoundError:
    import yaml_compat as yaml

HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
CONFIG = HOME / "config.yaml"
LOGS = [HOME / "logs" / "agent.log.1", HOME / "logs" / "agent.log"]
SNAPSHOT = HOME / "cron" / "modelos_gratis.json"
HISTORY = HOME / "cron" / "revision_diaria.jsonl"

alertas, info, sugerencias = [], [], []


def openrouter_free_models():
    req = urllib.request.Request("https://openrouter.ai/api/v1/models",
                                 headers={"User-Agent": "hermes-revision-diaria"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)["data"]
    free = {}
    for m in data:
        p = m.get("pricing") or {}
        if p.get("prompt") != "0" or p.get("completion") != "0":
            continue
        # Solo modelos de chat con herramientas (los de audio/imagen no sirven de cerebro)
        if "tools" not in (m.get("supported_parameters") or []):
            continue
        if "text" not in ((m.get("architecture") or {}).get("output_modalities") or ["text"]):
            continue
        free[m["id"]] = {"ctx": m.get("context_length") or 0,
                         "desc": (m.get("description") or "")[:140]}
    return free, {m["id"] for m in data}


def configured_models(cfg):
    out = []  # (rol, provider, modelo)
    model = cfg.get("model") or {}
    out.append(("cerebro", model.get("provider"), model.get("default")))
    for i, fb in enumerate(cfg.get("fallback_providers") or [], 1):
        out.append((f"respaldo {i}", fb.get("provider"), fb.get("model")))
    for task, tc in (cfg.get("auxiliary") or {}).items():
        if isinstance(tc, dict) and tc.get("model"):
            out.append((f"aux {task}", tc.get("provider"), tc.get("model")))
    return out


def check_models(cfg):
    try:
        free, all_ids = openrouter_free_models()
    except Exception as e:  # sin red: se avisa y se sigue con el resto
        alertas.append(f"No pude consultar OpenRouter ({type(e).__name__}).")
        return
    for rol, prov, model in configured_models(cfg):
        if prov != "openrouter" or not model:
            continue
        if model not in free:
            estado = "ya NO es gratis" if model in all_ids else "ya no existe"
            alertas.append(f"{rol}: {model} {estado}. Cámbialo antes de que falle.")
    try:
        old = set(json.loads(SNAPSHOT.read_text()))
    except (FileNotFoundError, ValueError):
        old = None
    SNAPSHOT.write_text(json.dumps(sorted(free), indent=1))
    info.append(f"Modelos gratis con herramientas en OpenRouter: {len(free)}")
    if old is None:
        return
    nuevos = sorted(set(free) - old, key=lambda k: -free[k]["ctx"])
    retirados = sorted(old - set(free))
    for mid in nuevos:
        sugerencias.append(
            f"Modelo gratis NUEVO: {mid} (contexto {free[mid]['ctx']:,}). "
            f"{free[mid]['desc']}… Probar: hermes chat -q \"hola\" --oneshot -Q "
            f"--provider openrouter -m {mid}")
    if retirados:
        info.append("Dejaron de ser gratis: " + ", ".join(retirados))


TS = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")
PATTERNS = {
    "llamadas_cerebro": re.compile(r"API call #\d+: model=(\S+)"),
    "respaldo_activado": re.compile(r"Fallback activated: (\S+) → (\S+)"),
    "limite_429": re.compile(r"HTTP 429|Error code: 429|rate.?limit", re.I),
    "sobrecarga": re.compile(r"temporarily overloaded|idle timeout exceeded|A Timeout Occurred"),
    "contexto_413": re.compile(r"HTTP 413|Error code: 413"),
    "telegram_red": re.compile(r"telegram\.error\.(NetworkError|TimedOut)"),
    "voz_fallo": re.compile(r"TTS generation failed"),
    "audio_transcrito": re.compile(r"Transcribed \S+ via ([^(]+)"),
    "errores": re.compile(r"^\S+ \S+ ERROR "),
}


def scan_logs():
    desde = dt.datetime.now() - dt.timedelta(hours=24)
    c = Counter()
    modelos, respaldos, stt, errores = Counter(), Counter(), Counter(), Counter()
    for f in LOGS:
        if not f.exists():
            continue
        with f.open(errors="replace") as fh:
            for line in fh:
                m = TS.match(line)
                if not m or dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S") < desde:
                    continue
                for k, rx in PATTERNS.items():
                    hit = rx.search(line)
                    if not hit:
                        continue
                    c[k] += 1
                    if k == "llamadas_cerebro":
                        modelos[hit.group(1)] += 1
                    elif k == "respaldo_activado":
                        respaldos[hit.group(2)] += 1
                    elif k == "audio_transcrito":
                        stt[hit.group(1).strip()] += 1
                    elif k == "errores":
                        errores[line.split(" ERROR ", 1)[1].split(":", 1)[0].strip()] += 1
    return c, modelos, respaldos, stt, errores


def sh(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout.strip()
    except Exception:
        return ""


def check_system():
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        k, v = line.split(":", 1)
        mem[k] = int(v.split()[0]) // 1024  # MB
    disp = mem["MemAvailable"]
    swap = mem["SwapTotal"] - mem["SwapFree"]
    st = os.statvfs(str(Path.home()))
    disco = st.f_bavail * st.f_frsize // 2**30
    gw = sh("systemctl", "--user", "is-active", "hermes-gateway")
    reinicios = sh("systemctl", "--user", "show", "hermes-gateway", "-p", "NRestarts", "--value")
    emb = sh("systemctl", "--user", "is-active", "ia-embed")
    info.append(f"RAM disponible {disp} MB · swap usado {swap} MB · disco libre {disco} GB")
    info.append(f"Gateway: {gw} (reinicios automáticos: {reinicios or '?'}) · embeddings: {emb}")
    if disp < 700:
        alertas.append(f"RAM muy baja ({disp} MB). Cierra pestañas de Chrome o apaga embeddings.")
    if gw != "active":
        alertas.append("El gateway NO está activo.")
    if disco < 10:
        alertas.append(f"Poco disco libre: {disco} GB.")
    return {"ram_mb": disp, "swap_mb": swap, "disco_gb": disco}


def main():
    cfg = yaml.safe_load(CONFIG.read_text()) or {}
    check_models(cfg)
    c, modelos, respaldos, stt, errores = scan_logs()
    sistema = check_system()
    # El auditor vigila a Hermes; esta revisión vigila al auditor
    try:
        data = json.loads((HOME / "cron" / "jobs.json").read_text())
        aud = [j for j in (data["jobs"] if isinstance(data, dict) else data) if j.get("name") == "auditor"]
        if not aud or not aud[0].get("enabled", True) or aud[0].get("state") == "paused":
            alertas.append("El AUDITOR no está activo. Nadie está vigilando a Hermes.")
    except (FileNotFoundError, ValueError, KeyError):
        alertas.append("No pude leer las tareas programadas para revisar el auditor.")

    total = c["llamadas_cerebro"]
    info.append(f"Llamadas al modelo (24 h): {total}" +
                (" → " + ", ".join(f"{m.split('/')[-1]} {n}" for m, n in modelos.most_common(4)) if total else ""))
    if respaldos:
        info.append("Respaldo usado: " + ", ".join(f"{m.split('/')[-1]} {n}" for m, n in respaldos.items()))
    if stt:
        info.append("Audios transcritos: " + ", ".join(f"{k} {n}" for k, n in stt.items()))
        if any("local" in k for k in stt):
            alertas.append("Algún audio se transcribió con el STT local (lento) en vez de Groq.")
    if c["sobrecarga"] >= 5:
        sugerencias.append(f"El cerebro estuvo sobrecargado {c['sobrecarga']} veces: "
                           "conviene un respaldo de otro proveedor (ej. Gemini) al inicio de la cadena.")
    if c["limite_429"] >= 5:
        alertas.append(f"{c['limite_429']} avisos de límite (429). Puede estar cerca del tope diario gratis.")
    if c["contexto_413"]:
        info.append(f"Peticiones demasiado grandes (413): {c['contexto_413']}")
    if c["voz_fallo"]:
        alertas.append(f"Fallos de voz (TTS): {c['voz_fallo']}. Gemini TTS gratis da solo 10 al día.")
    if c["telegram_red"] >= 10:
        sugerencias.append(f"Telegram perdió conexión {c['telegram_red']} veces (red/DNS del proveedor de internet).")
    if errores:
        info.append("Errores por módulo: " + ", ".join(f"{k} {n}" for k, n in errores.most_common(3)))

    # Sesiones de reposo (aprendizaje/trabajo) de las últimas 24 h
    limite = dt.datetime.now().timestamp() - 86400
    informes = sorted(p for p in (Path.home() / "hermes-trabajo" / "informes").glob("*.md")
                      if p.stat().st_mtime >= limite)
    if informes:
        info.append(f"Sesiones de reposo (24 h): {len(informes)}. Informes en ~/hermes-trabajo/informes:")
        preguntas = []
        for p in informes:
            lineas = p.read_text(errors="replace").splitlines()
            titulo = next((l.strip("# ").strip() for l in lineas if l.strip()), p.name)
            info.append(f"   {p.name}: {titulo[:100]}")
            # Preguntas que Hermes le deja a Walter en la sección "## Preguntas para Walter"
            dentro = False
            for l in lineas:
                if l.strip().lower().startswith("## preguntas para walter"):
                    dentro = True
                    continue
                if dentro and l.startswith("#"):
                    break
                if dentro and l.strip() and l.strip().lower() not in ("ninguna", "- ninguna"):
                    preguntas.append(l.strip()[:200])
        for q in dict.fromkeys(preguntas):
            sugerencias.append(f"Hermes pregunta: {q}")

    hoy = dt.date.today().isoformat()
    # Una sola entrada por día: si se corre dos veces, la nueva reemplaza a la anterior
    previas = [l for l in (HISTORY.read_text().splitlines() if HISTORY.exists() else [])
               if f'"fecha": "{hoy}"' not in l]
    previas.append(json.dumps({"fecha": hoy, "llamadas": total,
                               "respaldos": sum(respaldos.values()), "sobrecarga": c["sobrecarga"],
                               "limite_429": c["limite_429"], "voz_fallo": c["voz_fallo"],
                               "telegram_red": c["telegram_red"], "errores": sum(errores.values()),
                               **sistema}))
    HISTORY.write_text("\n".join(previas[-90:]) + "\n")

    out = [f"🩺 Revisión diaria de Hermes — {dt.date.today():%d/%m/%Y}"]
    out.append("✅ Todo en orden." if not alertas else "")
    out += [f"⚠️ {a}" for a in alertas]
    out += [f"• {i}" for i in info]
    out += [f"💡 {s}" for s in sugerencias]
    print("\n".join(x for x in out if x))


if __name__ == "__main__":
    main()
