"""Puente de Jarvis con la API de *runs* de Hermes: narración en vivo, interrupción y permisos.

`hermes_cliente.preguntar()` manda la pregunta y espera callado hasta la respuesta
final. Esto no sirve para una tarea de escritorio: Walter quiere oír lo que está
pasando mientras pasa, poder cambiar un paso a mitad de camino y autorizar lo que
Hermes pide autorizar.

La API de runs del api_server local da las tres cosas:
  POST /v1/runs                      -> arranca y devuelve run_id
  GET  /v1/runs/{id}/events (SSE)    -> tool.started, tool.completed, approval.request, run.*
  POST /v1/runs/{id}/approval        -> {"choice": "once"|"session"|"always"|"deny"}
  POST /v1/runs/{id}/steer           -> {"input": "mejor hazlo así"}
  POST /v1/runs/{id}/stop            -> cancelar

Las credenciales salen de ~/.openjarvis/hermes.env, igual que hermes_cliente.
"""
import json
import threading
import time

import httpx

import hermes_cliente as _hc

# El SSE manda eventos cada pocos segundos mientras Hermes trabaja, así que el
# read timeout vigila silencios, no la duración total de la tarea.
ESPERA = httpx.Timeout(connect=5.0, read=180.0, write=30.0, pool=5.0)

# B14 (FABLE, 14 nov 2026). El read timeout de arriba NO detecta a un Hermes mudo: su servidor manda
# un latido ": keepalive" cada 10 s aunque el modelo no conteste, así que Jarvis podía esperar 30 min
# (pasó el 13 nov con el proveedor colgado). Se mide el tiempo sin EVENTOS DE TRABAJO (texto,
# herramientas, permisos): a los AVISO segundos Jarvis dice que sigue esperando; a los MAXIMO detiene
# el run y lo cuenta. Ajustables en ~/.openjarvis/hermes.env (HERMES_SILENCIO_AVISO / _MAXIMO, en s).


def _segundos(clave, defecto):
    try:
        v = float(_hc._C.get(clave, defecto))
        return v if v > 0 else defecto
    except (TypeError, ValueError):
        return defecto


SILENCIO_AVISO = _segundos("HERMES_SILENCIO_AVISO", 60.0)
SILENCIO_MAXIMO = _segundos("HERMES_SILENCIO_MAXIMO", 300.0)


class HermesMudo(RuntimeError):
    """Hermes no dio señales de trabajo en SILENCIO_MAXIMO segundos; el run ya se mandó detener."""

    def __init__(self, segundos):
        self.segundos = int(segundos)
        super().__init__(f"Hermes lleva {self.segundos} s sin dar señales")

# Nombres técnicos de herramienta -> cómo se lo cuenta Jarvis a Walter en voz alta.
NARRACION = {
    # browser_exec es el nombre que Hermes emite de verdad: es la herramienta
    # paraguas del navegador, y las browser_* de abajo son sus acciones.
    "browser_exec": "Estoy trabajando en el navegador",
    "browser_navigate": "Estoy abriendo una página en el navegador",
    "browser_click": "Estoy haciendo clic",
    "browser_type": "Estoy escribiendo en la página",
    "browser_snapshot": "Estoy leyendo lo que hay en la pantalla",
    "browser_vision": "Estoy mirando la pantalla",
    "browser_scroll": "Estoy bajando en la página",
    "browser_press": "Estoy pulsando una tecla",
    "browser_back": "Estoy volviendo a la página anterior",
    "browser_console": "Estoy revisando los errores de la página",
    "browser_get_images": "Estoy mirando las imágenes de la página",
    "browser_dialog": "Estoy respondiendo un aviso del navegador",
    "browser_vault": "Estoy entrando con la credencial que guardamos",
    "browser_cdp": "Estoy inspeccionando el navegador por dentro",
    "computer_use": "Estoy usando el ratón y el teclado",
    "terminal": "Estoy ejecutando un comando",
    "process_manage": "Estoy revisando los programas abiertos",
    "read_file": "Estoy leyendo un archivo",
    "write_file": "Estoy escribiendo un archivo",
    "patch": "Estoy modificando un archivo",
    "search_files": "Estoy buscando entre tus archivos",
    "web_search": "Estoy buscando en internet",
    "web_extract": "Estoy leyendo una página web",
    "execute_code": "Estoy ejecutando un programa",
    "skill_manage": "Estoy guardando el procedimiento como habilidad",
    "skill_view": "Estoy repasando el procedimiento aprendido",
    "skills_list": "Estoy revisando las habilidades que me enseñaste",
    "cronjob_manage": "Estoy programando la tarea",
    "memory": "Lo estoy apuntando en mi memoria",
    "delegate_task": "Estoy repartiendo el trabajo",
    "vision_analyze": "Estoy analizando una imagen",
    "todo_list": "Estoy organizando los pasos",
}


# Herramientas internas de Hermes (busca y describe sus propias herramientas):
# narrarlas solo seria ruido para Walter, que quiere oir lo que PASA en su equipo.
CALLADAS = ("tool_search", "tool_describe", "todo_list", "clarify")


def _base():
    return _hc.URL.rsplit("/v1", 1)[0]


def _cab(sesion):
    return {
        "Authorization": f"Bearer {_hc.CLAVE}",
        "Content-Type": "application/json",
        _hc.CABECERA_SESION: sesion,
    }


def narrar(evento):
    """Frase en español para un evento del run, o None si no vale contarlo."""
    nombre = evento.get("event")
    if nombre == "tool.started":
        herramienta = evento.get("tool", "")
        if herramienta in CALLADAS:
            return None
        return NARRACION.get(herramienta, f"Estoy usando {herramienta}")
    if nombre == "tool.completed" and evento.get("error"):
        return f"La herramienta {evento.get('tool', '')} falló; voy a intentar otra forma"
    return None


class Run:
    """Un run en curso. `texto()` espera el resultado; mientras, se puede guiar o parar."""

    def __init__(self, cli, run_id, sesion):
        self.cli = cli
        self.run_id = run_id
        self.sesion = sesion
        self.final = ""
        self.error = ""

    def _post(self, ruta, cuerpo):
        r = self.cli.post(f"{_base()}/v1/runs/{self.run_id}/{ruta}",
                          headers=_cab(self.sesion), json=cuerpo, timeout=30)
        r.raise_for_status()
        return r.json()

    def guiar(self, texto):
        """Cambia el rumbo sin cortar la tarea ("no, mejor entra por el panel")."""
        return self._post("steer", {"input": texto}).get("accepted", False)

    def parar(self):
        return self._post("stop", {})

    def responder_permiso(self, eleccion, request_id=None):
        """eleccion: once (solo esta vez) | session | always | deny."""
        cuerpo = {"choice": eleccion}
        if request_id:
            cuerpo["request_id"] = request_id
        return self._post("approval", cuerpo)

    def escuchar(self, al_progreso=None, pedir_permiso=None):
        """Consume el SSE hasta el final del run. Devuelve el texto de la respuesta.

        al_progreso(frase)        -> Jarvis cuenta en voz alta lo que Hermes hace.
        pedir_permiso(evento)     -> devuelve "once"/"session"/"always"/"deny".
                                     Si es None, se deniega: nada se ejecuta sin
                                     que Walter lo autorice.
        """
        url = f"{_base()}/v1/runs/{self.run_id}/events"
        # Una tarea de navegador dispara browser_exec una y otra vez (18 eventos en la
        # prueba del 4 nov), y narrar la misma frase 17 veces seguidas por el altavoz
        # haria inservible la voz. Se cuentan las repeticiones y se avisa cada 5, para
        # que Walter sepa que sigue trabajando sin oir lo mismo sin parar.
        ultima = ""
        repetidas = 0
        ultimo_evento = time.monotonic()   # B14: último evento de trabajo (los latidos no cuentan)
        avisado = False
        with self.cli.stream("GET", url, headers=_cab(self.sesion), timeout=ESPERA) as r:
            r.raise_for_status()
            for linea in r.iter_lines():
                if not linea or not linea.startswith("data:"):
                    # Latido o línea en blanco: buen momento para mirar el reloj.
                    mudo = time.monotonic() - ultimo_evento
                    if mudo >= SILENCIO_MAXIMO:
                        try:
                            self.parar()
                        except Exception:
                            pass
                        raise HermesMudo(mudo)
                    if mudo >= SILENCIO_AVISO and not avisado and al_progreso:
                        avisado = True
                        try:
                            al_progreso("Hermes sigue pensando, espero un poco más")
                        except Exception:
                            pass
                    continue
                crudo = linea[5:].strip()
                if not crudo or crudo == "[DONE]":
                    continue
                try:
                    ev = json.loads(crudo)
                except ValueError:
                    continue
                nombre = ev.get("event", "")
                ultimo_evento, avisado = time.monotonic(), False

                if nombre == "approval.request":
                    eleccion = "deny"
                    if pedir_permiso:
                        try:
                            eleccion = pedir_permiso(ev) or "deny"
                        except Exception:
                            eleccion = "deny"
                    permitidas = ev.get("choices") or ["once", "session", "always", "deny"]
                    if eleccion not in permitidas:
                        eleccion = "deny"
                    try:
                        self.responder_permiso(eleccion, ev.get("request_id"))
                    except Exception as e:
                        self.error = f"no pude enviar el permiso: {e}"
                    ultimo_evento = time.monotonic()   # la espera a Walter no cuenta como silencio
                    continue

                if al_progreso:
                    frase = narrar(ev)
                    if frase:
                        if frase == ultima:
                            repetidas += 1
                            frase = (f"Sigo en lo mismo, van {repetidas + 1} pasos"
                                     if repetidas % 5 == 0 else "")
                        else:
                            ultima, repetidas = frase, 0
                        if frase:
                            try:
                                al_progreso(frase)
                            except Exception:
                                pass

                if nombre == "run.completed":
                    self.final = (ev.get("output") or "").strip()
                    break
                if nombre in ("run.failed", "run.interrupted", "run.cancelled", "run.stopped"):
                    self.error = ev.get("error") or nombre
                    self.final = (ev.get("output") or "").strip()
                    break
        if not self.final and self.error:
            raise RuntimeError(self.error)
        if not self.final:
            # El stream terminó sin evento final: el estado pollable sí lo tiene.
            r = self.cli.get(f"{_base()}/v1/runs/{self.run_id}",
                             headers=_cab(self.sesion), timeout=30)
            if r.status_code == 200:
                self.final = (r.json().get("output") or "").strip()
        if not self.final:
            raise RuntimeError("Hermes terminó sin respuesta")
        return self.final


_en_curso = {}            # sesion -> Run vivo, para poder guiarlo o pararlo
_candado = threading.Lock()


def run_activo(sesion):
    with _candado:
        return _en_curso.get(sesion)


def ejecutar(texto, sesion="jarvis-pc", al_progreso=None, pedir_permiso=None):
    """Manda la orden a Hermes por la API de runs y devuelve su respuesta final."""
    if not _hc.CLAVE:
        raise RuntimeError(f"falta HERMES_API_KEY en {_hc.CONF}")
    cli = httpx.Client(timeout=ESPERA)
    try:
        r = cli.post(f"{_base()}/v1/runs", headers=_cab(sesion),
                     json={"model": "hermes-agent", "input": texto, "session_id": sesion},
                     timeout=60)
        r.raise_for_status()
        run_id = r.json()["run_id"]
        run = Run(cli, run_id, sesion)
        with _candado:
            _en_curso[sesion] = run
        try:
            return run.escuchar(al_progreso=al_progreso, pedir_permiso=pedir_permiso)
        finally:
            with _candado:
                if _en_curso.get(sesion) is run:
                    del _en_curso[sesion]
    finally:
        cli.close()
