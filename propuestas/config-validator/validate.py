#!/usr/bin/env python3
"""config-validator v2 (FABLE) — valida las rutas de inferencia de Hermes contra costo cero y privacidad.

Sustituye al validate.py del 30 oct 2026. Cambios de fondo:
  * Ningún proveedor se acepta "por ser custom": cada ruta (proveedor + modelo) debe estar en
    lista-blanca.json con evidencia fechada; lo demás es NO VERIFICADO y falla.
  * Costo y privacidad se evalúan por separado: COSTO decide FALLO; PRIVACIDAD decide FALLO solo
    cuando una ruta que recibe datos sensibles usa un proveedor que entrena con ellos, y AVISO cuando
    la política es desconocida y Walter no la ha confirmado en su cuenta.
  * Se recorren TODAS las rutas: model.*, fallback_providers, auxiliary.*, delegation.*, cron.*,
    stt, tts, memory, moa, providers.*; y un rastreo genérico señala cualquier model/provider en un
    sitio no previsto (falla de forma segura).
  * YAML inválido, archivo ausente o dependencia faltante -> código 2 y mensaje sin contenido del archivo.
  * Nunca imprime claves: solo nombres de modelo, proveedor y host; toda salida pasa por un redactor.
  * Entrega real: Hermes parsea el stdout del hook como JSON; se devuelve {"context": ...} para que
    el modelo lo vea, se deja un aviso en el buzón de Jarvis (voz + Telegram) y se escribe el log.

Códigos de salida: 0 todo bien (puede haber AVISOS) · 1 FALLOS de política · 2 error de entorno.
Variables (para pruebas, no hace falta tocarlas en producción):
  HERMES_CONFIG, CV_LISTA_BLANCA, CV_LOG, CV_BUZON (dir; vacío = sin buzón), CV_JOBS (jobs.json), CV_HOY (AAAA-MM-DD),
  CV_ESTADO (json de antirrepetición del buzón; vacío = avisar siempre)
Antirrepetición (v2.1, 13 nov): el hook corre en CADA sesión de Hermes (cada orden de voz abre una).
El {"context"} se entrega siempre; el buzón de Jarvis solo si el texto cambió o pasaron 24 h.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

AQUI = Path(__file__).resolve().parent
HERMES = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
CONFIG = Path(os.environ.get("HERMES_CONFIG", HERMES / "config.yaml"))
LISTA = Path(os.environ.get("CV_LISTA_BLANCA", AQUI / "lista-blanca.json"))
LOG = Path(os.environ.get("CV_LOG", HERMES / "logs" / "config-validator.log"))
BUZON = os.environ.get("CV_BUZON", str(Path.home() / ".openjarvis" / "avisos"))
JOBS = Path(os.environ.get("CV_JOBS", HERMES / "cron" / "jobs.json"))
ESTADO = os.environ.get("CV_ESTADO", str(HERMES / "logs" / "config-validator.estado.json"))
REAVISO_SEG = 24 * 3600

AUX_CONOCIDAS = {"vision", "web_extract", "tts_audio_tags", "title_generation", "session_search",
                 "compression", "background_review", "approval", "mcp", "review",
                 # v2.3 (auditoría B13, 13 nov 2026): tareas que Hermes (v0.21.7+241) trae por defecto y que v2.2 no conocía.
                 # Si alguien las configura con un modelo, hay que evaluarlas como cualquier ruta, no darlas por "desconocidas".
                 "curator", "goal_judge", "kanban_decomposer", "memory_query_rewrite", "moa_aggregator", "moa_reference",
                 "monitor", "profile_describer", "skills_hub", "triage_specifier", "voice_chat"}
AUX_AJUSTES = {"transient_retries", "free_only", "openrouter_model", "stream_only_base_urls"}  # v2.3: no son tareas
# Claves que se recorren explícitamente; cualquier otro model/provider en el YAML es "ruta desconocida".
RUTAS_CONOCIDAS = ("model", "fallback_providers", "auxiliary", "delegation", "cron", "stt", "tts",
                   "memory", "moa", "providers", "x_search", "wake_word")

RUTAS_API_SERVER = "platforms.api_server.extra.model_routes"   # v2.4: alias de modelo por cliente (p. ej. Jarvis)

# ------------------------------------------------------------------ redacción
_PAT_SECRETO = re.compile(r"(sk-or-[A-Za-z0-9_-]{8,}|sk-ant-[A-Za-z0-9_-]{8,}|gsk_[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_-]{20,}"
                          r"|\b\d{8,10}:AA[A-Za-z0-9_-]{20,}|\b[A-Za-z0-9_-]{32,}\b)")


def redactar(texto: str) -> str:
    return _PAT_SECRETO.sub("[REDACTADO]", str(texto))


# ------------------------------------------------------------------ carga
class ErrorEntorno(Exception):
    pass


class _YamlInvalido(Exception):
    problem_mark = None


PY_SISTEMA = os.environ.get("CV_PY_SISTEMA", "/usr/bin/python3")
_CONVERSOR = ("import sys,json\ntry:\n import yaml\nexcept ImportError:\n sys.exit(4)\n"
              "try:\n d=yaml.safe_load(sys.stdin.read())\nexcept yaml.YAMLError as e:\n"
              " m=getattr(e,'problem_mark',None); sys.stderr.write(str(m.line+1) if m else ''); sys.exit(3)\n"
              "json.dump(d,sys.stdout,default=str)")


def _cargador_sistema():
    import subprocess

    def cargar(f):
        try:
            r = subprocess.run([PY_SISTEMA, "-I", "-c", _CONVERSOR], input=f.read(), capture_output=True,
                               text=True, timeout=20)
        except (OSError, subprocess.SubprocessError) as e:
            raise ErrorEntorno(f"dependencia faltante: ni PyYAML, ni hermes_yaml, ni {PY_SISTEMA} ({e.__class__.__name__})") from e
        if r.returncode == 3:
            e = _YamlInvalido()
            if r.stderr.strip().isdigit():
                e.problem_mark = type("M", (), {"line": int(r.stderr.strip()) - 1})()
            raise e
        if r.returncode != 0:
            raise ErrorEntorno(f"dependencia faltante: ni PyYAML, ni hermes_yaml, ni PyYAML en {PY_SISTEMA}")
        return json.loads(r.stdout)
    return cargar


def cargar_yaml(ruta: Path) -> dict:
    """PyYAML si está; si no, el cargador propio de Hermes (ruamel); si no, error de entorno."""
    if not ruta.exists():
        raise ErrorEntorno(f"no existe el archivo de configuración: {ruta}")
    try:
        import yaml  # type: ignore
        loader = yaml.safe_load
        errores_parse: tuple = (yaml.YAMLError,)
    except ImportError:
        try:
            sys.path.insert(0, str(HERMES / "hermes-agent"))
            import hermes_yaml  # type: ignore
            loader = hermes_yaml.safe_load
            errores_parse = (Exception,)
        except Exception:  # noqa: BLE001
            # v2.2 (13 nov): el Python BASE de Hermes no trae PyYAML, hermes_yaml ni ruamel (lección de B11).
            # Último recurso: /usr/bin/python3 (python3-yaml de la distribución), resultado por JSON.
            loader, errores_parse = _cargador_sistema(), (_YamlInvalido,)
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = loader(f)
    except errores_parse as e:
        # Solo posición, nunca el contenido de la línea (puede contener claves)
        marca = getattr(e, "problem_mark", None)
        pos = f" (línea {marca.line + 1})" if marca is not None else ""
        raise ErrorEntorno(f"YAML inválido{pos}: {e.__class__.__name__}") from e
    except OSError as e:
        raise ErrorEntorno(f"no se pudo leer la configuración: {e.__class__.__name__}") from e
    if not isinstance(datos, dict):
        raise ErrorEntorno("la configuración no es un mapa YAML (¿archivo vacío?)")
    return datos


def cargar_lista(ruta: Path) -> dict:
    if not ruta.exists():
        raise ErrorEntorno(f"falta la lista blanca: {ruta}")
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ErrorEntorno(f"lista blanca ilegible: {e.__class__.__name__}") from e
    if "proveedores" not in d:
        raise ErrorEntorno("lista blanca sin 'proveedores'")
    return d


# ------------------------------------------------------------------ resolución de proveedor
def host_de(url: str) -> str:
    try:
        h = urlparse(url).hostname or ""
    except ValueError:
        return ""
    return h.lower()


def resolver_proveedor(provider: str, base_url: str, cfg: dict, lista: dict) -> tuple[str, str]:
    """Devuelve (id canónico o 'desconocido:<x>', motivo)."""
    p = (provider or "").strip().lower()
    alias = lista.get("alias", {})
    hosts = lista.get("hosts", {})
    if p in alias:
        p = alias[p]
    if p.startswith("custom:"):
        nombre = p.split(":", 1)[1]
        prov_cfg = (cfg.get("providers") or {}).get(nombre) or {}
        url = prov_cfg.get("api") or prov_cfg.get("base_url") or base_url or ""
        h = host_de(url)
        if h in hosts:
            return hosts[h], f"custom:{nombre} → {h}"
        return f"desconocido:custom:{nombre}", f"host '{h or '(sin api)'}' no está en la lista de hosts"
    if p in ("custom", "") and base_url:
        h = host_de(base_url)
        if h in hosts:
            return hosts[h], f"base_url → {h}"
        return f"desconocido:{h or 'sin-host'}", f"host '{h}' no está en la lista de hosts"
    if p in lista["proveedores"]:
        return p, "proveedor conocido"
    if p in ("auto", "", "inherit"):
        return "hereda", "hereda del modelo principal"
    return f"desconocido:{p}", "proveedor no está en la lista blanca"


# ------------------------------------------------------------------ evaluación
class Resultado:
    def __init__(self) -> None:
        self.fallos: list[str] = []
        self.avisos: list[str] = []
        self.rutas: list[str] = []

    def fallo(self, m: str) -> None: self.fallos.append(redactar(m))
    def aviso(self, m: str) -> None: self.avisos.append(redactar(m))


def dias_desde(fecha: str, hoy: date) -> int | None:
    try:
        return (hoy - date.fromisoformat(fecha)).days
    except (TypeError, ValueError):
        return None


def evaluar_ruta(res: Resultado, lista: dict, hoy: date, ruta: str, provider: str, modelo: str,
                 base_url: str, cfg: dict, sensible: bool, principal: tuple | None) -> None:
    pid, motivo = resolver_proveedor(provider, base_url, cfg, lista)
    if pid == "hereda":
        if principal is None:
            res.fallo(f"{ruta}: hereda del modelo principal, pero model.default/provider no son válidos")
            return
        res.rutas.append(f"{ruta}: hereda de model.* ({principal[0]} / {principal[1]})")
        return
    modelo = (modelo or "").strip()
    res.rutas.append(f"{ruta}: {pid} / {modelo or '(sin modelo)'}")
    if pid.startswith("desconocido:"):
        res.fallo(f"{ruta}: proveedor NO AUTORIZADO '{provider}' ({motivo}); modelo '{modelo}'")
        return
    prov = lista["proveedores"][pid]
    max_dias = int(lista.get("max_dias_evidencia", 60))
    # ---- COSTO
    costo = prov.get("costo")
    if costo == "pago":
        res.fallo(f"{ruta}: proveedor '{pid}' es DE PAGO (modelo '{modelo}') — viola costo cero")
    elif costo == "pago-autorizado":
        # v2.4 (B16, 14 nov 2026): proveedor DE PAGO que Walter autorizó de forma expresa, con tope de gasto.
        # No es costo cero: por eso SIEMPRE deja un AVISO y exige autorización escrita, modelo listado y evidencia vigente.
        au = prov.get("autorizacion") or {}
        m = prov.get("modelos", {}).get(modelo)
        if not (isinstance(au, dict) and au.get("por") and au.get("fecha") and au.get("tope")):
            res.fallo(f"{ruta}: proveedor de pago '{pid}' sin autorización escrita de Walter (por, fecha, tope)")
        elif not m or m.get("costo") != "pago-autorizado":
            res.fallo(f"{ruta}: modelo '{modelo}' de '{pid}' NO está autorizado (solo los listados)")
        else:
            d = dias_desde(m.get("verificado", ""), hoy)
            if d is None or d > max_dias:
                res.fallo(f"{ruta}: evidencia de precio de '{modelo}' vencida o sin fecha: revalidar")
            res.aviso(f"{ruta}: RUTA DE PAGO autorizada por {au['por']} el {au['fecha']} ('{pid}' / '{modelo}'); tope: {au['tope']}")
    elif costo == "no-verificado":
        res.fallo(f"{ruta}: proveedor '{pid}' NO VERIFICADO como gratuito (modelo '{modelo}'); "
                  f"{prov.get('pendiente', 'sin evidencia oficial de plan gratis')}")
    elif costo in ("gratis-verificado", "local"):
        if not modelo and not prov.get("cualquier_modelo"):
            res.fallo(f"{ruta}: modelo vacío para '{pid}'")
        elif prov.get("cualquier_modelo"):
            pass
        else:
            m = prov.get("modelos", {}).get(modelo)
            if not m:
                res.fallo(f"{ruta}: modelo '{modelo}' de '{pid}' NO está en la lista blanca (NO VERIFICADO)")
            elif m.get("costo") != "gratis-verificado":
                res.fallo(f"{ruta}: modelo '{modelo}' de '{pid}' está marcado '{m.get('costo')}'")
            else:
                d = dias_desde(m.get("verificado", ""), hoy)
                if d is None or d > max_dias:
                    res.fallo(f"{ruta}: evidencia de '{modelo}' vencida o sin fecha (verificado={m.get('verificado')}, "
                              f"máximo {max_dias} días): revalidar")
        d = dias_desde(prov.get("verificado", ""), hoy)
        if d is None or d > max_dias:
            res.fallo(f"{ruta}: evidencia del proveedor '{pid}' vencida o sin fecha: revalidar")
        if prov.get("requiere_cuenta") and not prov.get("cuenta_confirmada"):
            res.aviso(f"{ruta}: '{pid}' es gratis solo en su plan {prov.get('plan', 'Free')}; falta confirmar que la cuenta "
                      f"está en ese plan y sin método de pago ({prov.get('cuenta_nota', '')[:80]})")
    else:
        res.fallo(f"{ruta}: proveedor '{pid}' con costo '{costo}' no reconocido")
    # ---- PRIVACIDAD (independiente del costo)
    priv = prov.get("privacidad", "desconocida")
    if sensible:
        if priv == "entrena":
            res.fallo(f"{ruta}: PRIVACIDAD — '{pid}' entrena con los datos y esta ruta recibe datos sensibles "
                      f"({prov.get('privacidad_nota', '')[:90]})")
        elif priv == "desconocida" and not prov.get("confirmado_por_walter"):
            res.aviso(f"{ruta}: privacidad de '{pid}' desconocida y sin confirmar en la cuenta "
                      f"({prov.get('privacidad_nota', '')[:90]})")


def rastrear_desconocidas(res: Resultado, nodo, camino: str = "") -> None:
    """Señala model/provider fuera de las rutas conocidas (fallo seguro ante config nueva)."""
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            c = f"{camino}.{k}" if camino else str(k)
            raiz = c.split(".")[0].split("[")[0]
            if c.startswith(RUTAS_API_SERVER + "."):
                pass   # v2.4: se evalúan una a una en validar()
            elif k in ("model", "provider", "default_model", "fallback_providers") and raiz not in RUTAS_CONOCIDAS:
                res.fallo(f"{c}: ruta de inferencia DESCONOCIDA (clave '{k}' fuera de las rutas auditadas); "
                          f"añadir al validador antes de usarla")
            rastrear_desconocidas(res, v, c)
    elif isinstance(nodo, list):
        for i, v in enumerate(nodo):
            rastrear_desconocidas(res, v, f"{camino}[{i}]")


def validar(cfg: dict, lista: dict, hoy: date, jobs: list | None = None) -> Resultado:
    res = Resultado()
    g = lambda *ks: _get(cfg, *ks)  # noqa: E731
    # 1. principal (conjunto model.default + model.provider + model.base_url)
    m_def, m_prov, m_url = g("model", "default"), g("model", "provider"), g("model", "base_url")
    principal = None
    if not isinstance(m_def, str) or not m_def.strip():
        res.fallo("model.default: vacío o ausente (configuración incompleta)")
    if not isinstance(m_prov, str) or not m_prov.strip():
        res.fallo("model.provider: vacío o ausente (configuración incompleta)")
    if isinstance(m_def, str) and m_def.strip() and isinstance(m_prov, str) and m_prov.strip():
        antes = len(res.fallos)
        evaluar_ruta(res, lista, hoy, "model.default", m_prov, m_def, m_url or "", cfg, True, None)
        if len(res.fallos) == antes:
            principal = (m_prov, m_def)
    # 2. fallbacks
    fbs = cfg.get("fallback_providers") or []
    if not isinstance(fbs, list):
        res.fallo("fallback_providers: debe ser una lista")
        fbs = []
    for i, fb in enumerate(fbs):
        if not isinstance(fb, dict):
            res.fallo(f"fallback_providers[{i}]: entrada inválida"); continue
        evaluar_ruta(res, lista, hoy, f"fallback_providers[{i}]", fb.get("provider", ""), fb.get("model", ""),
                     fb.get("base_url", ""), cfg, True, principal)
    # 3. auxiliares
    aux = cfg.get("auxiliary") or {}
    if not isinstance(aux, dict):
        res.fallo("auxiliary: debe ser un mapa"); aux = {}
    # v2.3 (B13, 13 nov 2026): `auxiliary` mezcla tareas (mapas) con ajustes generales de Hermes. Los ajustes no son
    # tareas; `openrouter_model` SÍ es una ruta de inferencia (el reemplazo cuando un auxiliar falla) y se evalúa.
    ajustes_ok = True
    for k, tipo in (("free_only", bool), ("transient_retries", int), ("stream_only_base_urls", list), ("openrouter_model", str)):
        if k in aux and not isinstance(aux[k], tipo):
            res.fallo(f"auxiliary.{k}: tipo inválido (se esperaba {tipo.__name__})"); ajustes_ok = False
    if ajustes_ok:
        orm = (aux.get("openrouter_model") or "").strip()
        if orm:
            evaluar_ruta(res, lista, hoy, "auxiliary.openrouter_model", "openrouter", orm, "", cfg, True, principal)
        if aux.get("free_only") is not True:
            res.aviso("auxiliary.free_only no está activo: si una tarea auxiliar falla, Hermes puede desviarla a un modelo "
                      "de PAGO de OpenRouter (ocurrió el 15 oct 2026). Propuesta B13: free_only: true + openrouter_model :free")
    for tarea, tcfg in aux.items():
        if tarea in AUX_AJUSTES:
            continue
        if tarea not in AUX_CONOCIDAS:
            res.fallo(f"auxiliary.{tarea}: tarea auxiliar DESCONOCIDA; añadir al validador antes de usarla")
            continue
        if not isinstance(tcfg, dict):
            res.fallo(f"auxiliary.{tarea}: debe ser un mapa"); continue
        if tcfg.get("model") or (tcfg.get("provider") not in (None, "", "auto")):
            evaluar_ruta(res, lista, hoy, f"auxiliary.{tarea}", tcfg.get("provider", "auto"), tcfg.get("model", ""),
                         tcfg.get("base_url", ""), cfg, True, principal)
    # 3b. rutas de modelo por cliente del api_server (v2.4): cada alias es una ruta de inferencia real
    rutas = _get(cfg, "platforms", "api_server", "extra", "model_routes")
    if rutas is not None and not isinstance(rutas, dict):
        res.fallo(f"{RUTAS_API_SERVER}: debe ser un mapa")
    for alias, r in (rutas or {}).items() if isinstance(rutas, dict) else ():
        ruta = f"{RUTAS_API_SERVER}.{alias}"
        if not isinstance(r, dict) or not str(r.get("model") or "").strip():
            res.fallo(f"{ruta}: entrada inválida o sin modelo"); continue
        if r.get("api_key"):
            res.fallo(f"{ruta}: clave escrita en el config (las claves van en .env)")
        if r.get("base_url"):
            res.fallo(f"{ruta}: base_url propio no permitido (usar un proveedor de la lista blanca)")
        evaluar_ruta(res, lista, hoy, ruta, r.get("provider") or "auto", r.get("model", ""), "", cfg, True, principal)
    # 4. subagentes (delegation)
    dl = cfg.get("delegation") or {}
    if isinstance(dl, dict):
        if dl.get("model") or dl.get("provider") or dl.get("base_url"):
            evaluar_ruta(res, lista, hoy, "delegation", dl.get("provider", "auto"), dl.get("model", ""),
                         dl.get("base_url", ""), cfg, True, principal)
        else:
            res.rutas.append("delegation: hereda de model.* (sin modelo propio)")
        for i, fb in enumerate(dl.get("fallback_providers") or []):
            if isinstance(fb, dict):
                evaluar_ruta(res, lista, hoy, f"delegation.fallback_providers[{i}]", fb.get("provider", ""),
                             fb.get("model", ""), fb.get("base_url", ""), cfg, True, principal)
    # 5. cron (config + jobs.json)
    cr = cfg.get("cron") or {}
    if isinstance(cr, dict) and (cr.get("model") or cr.get("provider")):
        evaluar_ruta(res, lista, hoy, "cron", cr.get("provider", "auto"), cr.get("model", ""), cr.get("base_url", ""), cfg, True, principal)
    for j in jobs or []:
        if isinstance(j, dict) and (j.get("model") or j.get("provider")):
            evaluar_ruta(res, lista, hoy, f"cron.jobs[{j.get('name', '?')}]", j.get("provider", "auto"),
                         j.get("model", ""), j.get("base_url", ""), cfg, True, principal)
    # 6. voz: stt y tts (el audio y el texto de Walter son datos sensibles)
    for bloque in ("stt", "tts"):
        b = cfg.get(bloque) or {}
        if isinstance(b, dict) and b.get("enabled", True) and b.get("provider"):
            prov = str(b["provider"])
            sub = b.get(prov) if isinstance(b.get(prov), dict) else {}
            evaluar_ruta(res, lista, hoy, f"{bloque}.provider", prov, (sub or {}).get("model", ""), "", cfg, True, principal)
    # 7. memoria (embeddings), moa, x_search, wake_word
    mem = cfg.get("memory") or {}
    if isinstance(mem, dict) and mem.get("provider"):
        evaluar_ruta(res, lista, hoy, "memory.provider", mem["provider"], mem.get("model", mem.get("embedding_model", "")), "", cfg, True, principal)
    moa = cfg.get("moa") or {}
    if isinstance(moa, dict) and moa:
        for i, e in enumerate(moa.get("default") or []):
            if isinstance(e, dict):
                evaluar_ruta(res, lista, hoy, f"moa.default[{i}]", e.get("provider", ""), e.get("model", ""), "", cfg, True, principal)
        ag = moa.get("aggregator")
        if isinstance(ag, dict):
            evaluar_ruta(res, lista, hoy, "moa.aggregator", ag.get("provider", ""), ag.get("model", ""), "", cfg, True, principal)
    xs = cfg.get("x_search") or {}
    if isinstance(xs, dict) and xs.get("model"):
        evaluar_ruta(res, lista, hoy, "x_search", "xai", xs.get("model", ""), "", cfg, False, principal)
    ww = cfg.get("wake_word") or {}
    if isinstance(ww, dict) and ww.get("provider") not in (None, "", "auto"):
        evaluar_ruta(res, lista, hoy, "wake_word.provider", ww["provider"], "", "", cfg, False, principal)
    # 8. proveedores definidos por el usuario: su host debe ser conocido y su default_model listado
    for nombre, pc in (cfg.get("providers") or {}).items():
        if not isinstance(pc, dict):
            res.fallo(f"providers.{nombre}: debe ser un mapa"); continue
        if pc.get("default_model"):
            evaluar_ruta(res, lista, hoy, f"providers.{nombre}.default_model", f"custom:{nombre}", pc["default_model"], "", cfg, True, principal)
    # 9. rutas no previstas
    rastrear_desconocidas(res, cfg)
    # 10. políticas de seguridad que ya vigilaba la v1
    ap = cfg.get("approvals") or {}
    if ap.get("mode") != "smart":
        res.fallo(f"approvals.mode: '{ap.get('mode')}' ≠ 'smart'")
    if ap.get("timeout") != 1800:
        res.fallo(f"approvals.timeout: {ap.get('timeout')} ≠ 1800")
    if not (cfg.get("skills") or {}).get("guard_agent_created", False):
        res.fallo("skills.guard_agent_created: false (debe ser true)")
    if cfg.get("hooks_auto_accept") is True:
        res.fallo("hooks_auto_accept: true (los hooks deben aprobarse a mano)")
    return res


def _get(d: dict, *ks):
    for k in ks:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


# ------------------------------------------------------------------ entrega
def _huella(texto: str) -> str:
    import hashlib
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _toca_avisar(texto: str) -> bool:
    """True si el buzón debe recibir este texto: distinto del último aviso o último aviso hace >24 h.
    Ante cualquier duda (sin estado, estado ilegible) avisa: fallo seguro hacia avisar."""
    if not ESTADO:
        return True
    try:
        d = json.loads(Path(ESTADO).read_text(encoding="utf-8"))
        if d.get("huella") != _huella(texto):
            return True
        return (datetime.now().timestamp() - float(d.get("ts", 0))) >= REAVISO_SEG
    except (OSError, ValueError, TypeError):
        return True


def _marcar_avisado(texto: str) -> None:
    if not ESTADO:
        return
    try:
        p = Path(ESTADO)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({"huella": _huella(texto), "ts": datetime.now().timestamp()}), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        print("config-validator: no se pudo guardar el estado de antirrepetición", file=sys.stderr)


def entregar(res: Resultado | None, error: str | None, hoy: date, *, con_buzon: bool = True, con_log: bool = True) -> int:
    ahora = datetime.now().isoformat(timespec="seconds")
    if error:
        titulo, lineas, codigo = "CONFIG-VALIDATOR: ERROR DE ENTORNO (no se pudo validar)", [redactar(error)], 2
    elif res.fallos:
        titulo, codigo = f"CONFIG-VALIDATOR: {len(res.fallos)} FALLO(S) de costo cero / privacidad", 1
        lineas = [f"FALLO {f}" for f in res.fallos] + [f"AVISO {a}" for a in res.avisos]
    else:
        titulo, codigo = "config-validator: OK", 0
        lineas = [f"AVISO {a}" for a in res.avisos]
    texto = "\n".join([titulo] + [f"  - {l}" for l in lineas])
    if con_log:
        try:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(f"\n{'=' * 60}\n{ahora} | código {codigo}\n{texto}\n")
                if res:
                    f.write("rutas auditadas:\n" + "\n".join(f"  {r}" for r in res.rutas) + "\n")
        except OSError:
            print(f"config-validator: no se pudo escribir el log en {LOG}", file=sys.stderr)
    if codigo != 0:
        # 1) Hermes solo entiende JSON: {"context": ...} llega al modelo de la sesión.
        print(json.dumps({"context": "[config-validator] " + texto.replace("\n", " | ")}, ensure_ascii=False))
        # 2) Buzón de Jarvis: lo lee en voz alta y lo manda a Telegram (Hermes no tiene Telegram).
        if con_buzon and BUZON and Path(BUZON).is_dir() and _toca_avisar(texto):
            try:
                (Path(BUZON) / f"{datetime.now():%Y%m%d-%H%M%S}-config-validator.txt").write_text(texto, encoding="utf-8")
                _marcar_avisado(texto)
            except OSError:
                print("config-validator: no se pudo escribir en el buzón", file=sys.stderr)
    # 3) stderr: legible en el log del gateway
    print(texto, file=sys.stderr)
    return codigo


def main(argv: list[str]) -> int:
    hoy = date.fromisoformat(os.environ["CV_HOY"]) if os.environ.get("CV_HOY") else date.today()
    con_buzon = "--sin-buzon" not in argv
    con_log = "--sin-log" not in argv
    try:
        cfg = cargar_yaml(CONFIG)
        lista = cargar_lista(LISTA)
        jobs = None
        if JOBS.exists():
            try:
                d = json.loads(JOBS.read_text(encoding="utf-8"))
                jobs = d.get("jobs", d) if isinstance(d, dict) else d
            except (OSError, ValueError):
                jobs = None
        res = validar(cfg, lista, hoy, jobs)
    except ErrorEntorno as e:
        return entregar(None, str(e), hoy, con_buzon=con_buzon, con_log=con_log)
    except Exception as e:  # noqa: BLE001  — fallo seguro: nunca una traza con contenido
        return entregar(None, f"error inesperado: {e.__class__.__name__}", hoy, con_buzon=con_buzon, con_log=con_log)
    if "--rutas" in argv:
        print("\n".join(res.rutas), file=sys.stderr)
    return entregar(res, None, hoy, con_buzon=con_buzon, con_log=con_log)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
