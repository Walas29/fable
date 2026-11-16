"""JARVIS — interfaz de voz y Telegram; Hermes razona, ejecuta y controla el equipo.

Arquitectura: voz o Telegram -> Jarvis -> Hermes (api_server local) -> Linux Mint.
Jarvis escucha, transcribe, narra, habla y entrega; Hermes piensa y actúa.

Lo que Jarvis hace de más desde el 4 nov 2026:
- Manda las órdenes por la API de *runs* de Hermes, no por chat/completions: así
  recibe los eventos de cada herramienta y puede contar en voz alta lo que está
  pasando mientras pasa ("estoy abriendo una página en el navegador").
- Si Hermes pide autorización para algo, Jarvis se la pide a Walter y espera su
  respuesta. Sin respuesta, se deniega.
- Mientras una tarea corre, un mensaje de Walter la corrige (steer) o la detiene;
  ya no hay que esperar a que termine para hablarle.
- Aprende procedimientos dictados por voz y los guarda como skills de Hermes.
- Lee el buzón ~/.openjarvis/avisos/, por donde las tareas programadas avisan.

El navegador de Hermes abre CON ventana en la sesión gráfica real (browser.headed),
así que Walter ve la automatización en su propio escritorio.

- En el PC: [Enter] -> hablas -> responde en voz por el monitor.
- En el celular (Telegram): texto o notas de voz -> responde con texto
  (y con nota de voz si le hablaste con una nota de voz).
Configuración: ~/.openjarvis/telegram.env y ~/.openjarvis/hermes.env
"""
import os, io, re, json, time, threading, contextlib, subprocess, warnings, logging
os.environ.setdefault("JARVIS_NUM_CTX", "4096")
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

import numpy as np
import httpx
import sounddevice as sd
import soundfile as sf
import hermes_cliente
import hermes_runs
import jarvis_tareas as tareas
import voz_edge
import jarvis_red  # B22
from openjarvis import Jarvis
from faster_whisper import WhisperModel
from faster_whisper.vad import get_speech_timestamps, VadOptions

VOZ = "ef_dora"
PALABRAS_WEB = ("busca", "internet", "noticia", "precio", "clima", "dólar", "dolar", "trm")
SALIR = ("salir", "adiós", "adios", "apágate", "apagate")
ALUCINACIONES = ("subtítulos", "subtitulos", "amara.org", "gracias por ver")

# Medido el 6 nov 2026 con 20 órdenes grabadas por el micrófono interno del portátil
# (palabras erradas): base 38 %, small 13,7 %, small + beam 5 + VOCABULARIO 9,9 %,
# large-v3-turbo 10,7 % pero 12 s por frase y 2,7 GB. 4 hilos rinden más que 8
# (el i5-1035G4 tiene 4 núcleos físicos).
MODELO_STT = "small"
VOCABULARIO = ("Órdenes de Walter a Jarvis: Hermes, Worbit broker, Telegram, Bitcoin, "
               "navegador, página web, tarea. Sí, autorizo. No, cancela.")
# Por debajo de este avg_logprob Jarvis pregunta "¿Dijo: ...?" antes de actuar.
CONFIANZA_MIN = -0.5
SR = 16000
# El fin de frase lo decide Silero (red neuronal de voz), no un umbral de volumen:
# el ruido del ventilador va de 184 a 638 RMS y el umbral fijo era 500, así que a
# veces nunca detectaba el silencio y grababa 30 s seguidos.
VAD = VadOptions(threshold=0.5, min_silence_duration_ms=300, speech_pad_ms=100)
CONF_TG = os.path.expanduser("~/.openjarvis/telegram.env")

# Palabras que delatan una orden de actuar (no una pregunta). Con una de estas,
# Jarvis le recuerda a Hermes que el navegador es visible y que Walter está mirando.
PALABRAS_ACCION = (
    "abre", "abrir", "entra", "navega", "haz clic", "clic", "pulsa", "escribe",
    "publica", "sube", "descarga", "ejecuta", "corre", "instala", "busca en",
    "llena", "rellena", "inicia sesión", "inicia sesion", "cierra", "mueve",
    "copia", "renombra", "crea", "manda", "envía", "envia", "programa",
)
# Palabras con las que Walter pregunta por lo que Hermes puede hacer. Hacen falta
# aparte de PALABRAS_ACCION: es justo ahí donde el modelo se inventaba que corría
# "en un servidor" y que no tenía acceso al equipo (visto el 4 nov 2026).
PALABRAS_CAPACIDAD = (
    "puedes", "podrías", "podrias", "no tienes", "tienes acceso", "tienes la",
    "está disponible", "esta disponible", "qué herramientas", "que herramientas",
    "sabes hacer", "eres capaz", "desde aquí", "desde aqui",
)
# Hechos del entorno, no cortesías. El modelo gratis de Hermes concluía por su
# cuenta que vivía en un servidor remoto y que su navegador era headless, y con eso
# se negaba a actuar. Las tres frases de abajo son lo que de verdad está medido:
# el gateway corre en el equipo de Walter con DISPLAY=:0, browser.headed es true, y
# computer_use está habilitado pero DIFERIDO tras tool_search, que es por lo que no
# lo ve en su lista y creía que no existía.
CONTEXTO_ACCION = (
    "\n\n[Contexto de Jarvis — datos del entorno, no suposiciones: "
    "Estás corriendo DENTRO del computador de Walter (Linux Mint, usuario walas), "
    "no en un servidor remoto: el escritorio, los archivos y las ventanas que ves "
    "son los suyos, y él está mirando la pantalla. "
    "Tu navegador abre CON VENTANA VISIBLE en ese escritorio, no en headless. "
    "Tienes `computer_use` para el ratón, el teclado y capturas de cualquier "
    "ventana: si no aparece en tu lista de herramientas es porque está DIFERIDO, "
    "así que cárgalo con tool_search(\"computer_use\") antes de decir que no lo "
    "tienes. Igual con browser_vault para las credenciales guardadas. "
    "Actúa de verdad; no describas lo que harías, y no afirmes que no tienes "
    "acceso a algo sin haberlo buscado primero con tool_search. Si te falta un "
    "dato, pregunta en una sola frase corta.]"
)
# Va en TODO lo que se le manda a Hermes: la respuesta se lee en voz alta y Walter
# actúa sobre ella, así que un dato inventado o un "listo" sin comprobar sale caro.
CONTEXTO_PRECISION = (
    "\n\n[Reglas de Jarvis para responder: español, corto y claro (se lee en voz "
    "alta). Un dato que cambia (precio, noticia, clima, horario, cifra) se busca en "
    "la web y se dice de dónde salió; nunca de memoria. Si no pudiste verificar algo, "
    "dilo en vez de suponer. Antes de decir que una tarea quedó hecha, compruébalo "
    "(URL o título de la página, archivo en disco, salida del comando); si falló, di "
    "qué falló. Si la orden es ambigua o parece mal transcrita, pregunta antes de actuar.]"
)
# Órdenes para cortar o corregir una tarea que ya está corriendo.
DETENER = ("detente", "deténte", "para", "pará", "cancela", "basta", "alto", "stop")

LOCK = threading.Lock()  # un solo pedido a la vez (PC o celular) para no saturar la RAM
stt = tts = j = None
TG = None                # instancia de Telegram, para que el buzón pueda avisar

APRENDIENDO = {}         # sesion -> {"nombre": str, "pasos": [str]}
PERMISOS = {}            # sesion -> {"evento": dict, "respuesta": str|None, "listo": Event}


# ---------------------------------------------------------------- utilidades
def limpiar(texto, tope=600):
    """Quita markdown y emojis. `tope` corta el largo (voz del PC); None = sin corte."""
    texto = re.sub(r"[*#`_>|]", "", texto)
    texto = re.sub(r"[^\w\s.,;:¿?¡!()%$°/-]", "", texto)  # quita emojis
    texto = texto.strip()
    return texto if tope is None else texto[:tope]


def trozos_de_voz(texto, max_chars=450):
    """Parte un texto largo en trozos que terminan en fin de frase (o en espacio).

    La nota de voz de Telegram debe llevar la respuesta COMPLETA; cada trozo se
    sintetiza por separado y luego se unen, así Edge TTS no se atora con textos largos.
    """
    trozos, actual = [], ""
    for frase in re.split(r"(?<=[.!?:;])\s+|\n+", texto):
        frase = frase.strip()
        if not frase:
            continue
        while len(frase) > max_chars:  # frase sin puntuación: corta en el último espacio
            corte = frase.rfind(" ", 0, max_chars)
            corte = corte if corte > 0 else max_chars
            if actual:
                trozos.append(actual)
                actual = ""
            trozos.append(frase[:corte].strip())
            frase = frase[corte:].strip()
        if actual and len(actual) + 1 + len(frase) > max_chars:
            trozos.append(actual)
            actual = frase
        else:
            actual = f"{actual} {frase}".strip()
    if actual:
        trozos.append(actual)
    return trozos


def transcribir(data, mostrar_nivel=False):
    """Whisper sobre float32 mono a 16 kHz -> (texto, confianza = peor avg_logprob)."""
    if mostrar_nivel:
        nivel = float(np.sqrt(np.mean(data ** 2))) * 1000 if data.size else 0.0
        print(f"(nivel de micrófono: {nivel:.0f} — menos de 10 es muy bajo)")
    if data.size == 0:
        return "", 0.0
    segs = list(stt.transcribe(data, language="es", beam_size=5,
                               condition_on_previous_text=False, vad_filter=True,
                               initial_prompt=VOCABULARIO)[0])
    buenos = [s for s in segs if s.no_speech_prob < 0.6 and s.avg_logprob > -1.0]
    texto = "".join(s.text for s in buenos).strip()
    confianza = min((s.avg_logprob for s in buenos), default=0.0)
    palabras = re.findall(r"\w+", texto.lower())
    if len(palabras) >= 6 and len(set(palabras)) / len(palabras) < 0.35:
        return "", 0.0  # repetición típica de alucinación ("gracias, gracias, gracias...")
    if any(a in texto.lower() for a in ALUCINACIONES):
        return "", 0.0
    # Con casi silencio Whisper puede "leer" el VOCABULARIO de contexto en voz alta.
    # (Desde 4 palabras: "Sí, autorizo" también está en el vocabulario y es legítimo.)
    if len(palabras) >= 4 and set(palabras) <= set(re.findall(r"\w+", VOCABULARIO.lower())):
        return "", 0.0
    return texto, confianza


def transcribir_array(data, mostrar_nivel=False):
    return transcribir(data, mostrar_nivel)[0]


@contextlib.contextmanager
def silenciar_otros_audios():
    """Silencia los demás programas que suenan mientras Jarvis escucha.

    El micrófono es el interno del portátil y el sonido sale por los parlantes del
    monitor: el 6 nov 2026 un audio con voz de Chrome se metía en cada grabación, el
    detector nunca encontraba el final de la frase y Whisper mezclaba ambas voces.
    Solo toca lo que estaba sonando, y lo devuelve como estaba al terminar.
    """
    silenciados, nombres = [], set()  # B23: también el nombre del programa
    try:
        salida = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],
                                capture_output=True, text=True, timeout=5).stdout
        for s in json.loads(salida or "[]"):
            if not s.get("mute") and s["properties"].get("application.process.id") != str(os.getpid()):
                subprocess.run(["pactl", "set-sink-input-mute", str(s["index"]), "1"], timeout=5)
                silenciados.append(s["index"])
                if s["properties"].get("application.name"): nombres.add(s["properties"]["application.name"])
    except Exception as e:
        print(f"[Voz] no pude silenciar los otros audios: {e}")
    try:
        yield
    finally:
        for i in silenciados:
            subprocess.run(["pactl", "set-sink-input-mute", str(i), "0"], timeout=5)
        _devolver_por_nombre(nombres)  # B23


def _devolver_por_nombre(nombres):
    """B23: si un programa reabrió su flujo mientras Jarvis escuchaba, el número cambió; se le devuelve por nombre."""
    if not nombres:
        return
    try:
        salida = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],
                                capture_output=True, text=True, timeout=5).stdout
        for s in json.loads(salida or "[]"):
            if s.get("mute") and s["properties"].get("application.name") in nombres:
                subprocess.run(["pactl", "set-sink-input-mute", str(s["index"]), "0"], timeout=5)
    except Exception as e:
        print(f"[Voz] no pude devolver el sonido por nombre: {e}")


def pitido():
    """Tono corto: 'ya puede hablar'. Lleva silencio delante para despertar el HDMI."""
    sr = 48000
    t = np.arange(int(sr * 0.12)) / sr
    tono = 0.25 * np.sin(2 * np.pi * 880 * t) * np.hanning(t.size)
    sd.play(np.concatenate([np.zeros(int(sr * 0.4)), tono]).astype("float32"), sr)
    sd.wait()


def escuchar(max_s=25, espera_s=7, silencio_s=1.2):
    """Graba a Walter hasta que termina de hablar -> float32 mono 16 kHz.

    Vacío si no habló en `espera_s`. Corta tras `silencio_s` sin voz o en `max_s`.
    """
    trozos = []
    with silenciar_otros_audios():
        pitido()
        with sd.InputStream(samplerate=SR, channels=1, dtype="float32", blocksize=1024,
                            callback=lambda d, *_: trozos.append(d[:, 0].copy())):
            while True:
                time.sleep(0.25)
                audio = np.concatenate(list(trozos)) if trozos else np.zeros(0, "float32")
                if audio.size >= max_s * SR:
                    break
                if audio.size < SR // 2:
                    continue
                voz = get_speech_timestamps(audio, VAD)
                if not voz:
                    if audio.size >= espera_s * SR:
                        return np.zeros(0, "float32")
                    continue
                if (audio.size - voz[-1]["end"]) / SR >= silencio_s:
                    break
    return audio


def ogg_a_array(ogg_bytes):
    """Nota de voz de Telegram (OGG/Opus) -> float32 mono 16 kHz."""
    import av
    trozos = []
    with av.open(io.BytesIO(ogg_bytes)) as c:
        rs = av.AudioResampler(format="flt", layout="mono", rate=16000)
        for frame in c.decode(audio=0):
            for f in rs.resample(frame):
                trozos.append(f.to_ndarray().reshape(-1))
        for f in rs.resample(None):
            trozos.append(f.to_ndarray().reshape(-1))
    return np.concatenate(trozos).astype("float32") if trozos else np.zeros(0, "float32")


def sintetizar(texto):
    """Texto -> (audio float32, sample_rate) con la voz de Jarvis."""
    r = tts.synthesize(texto, voice_id=VOZ, output_format="wav")
    return sf.read(io.BytesIO(r.audio), dtype="float32")


def hablar(texto):
    texto = limpiar(texto)
    if not texto:
        return
    data, sr = sintetizar(texto)
    pausa = np.zeros((int(sr * 0.4),) + data.shape[1:], dtype="float32")  # despierta el HDMI
    sd.play(np.concatenate([pausa, data]), sr)
    sd.wait()


NEGACIONES = {"no", "nunca", "jamas", "jamás", "niega", "niego", "deniega", "deniego",
              "cancela", "cancelo", "nada", "negativo", "detente", "para"}
AFIRMACIONES = {"si", "sí", "claro", "dale", "adelante", "ok", "okey", "okay", "vale",
                "autorizo", "autorizado", "autoriza", "permito", "permitido", "hazlo",
                "correcto", "afirmativo", "seguro", "procede", "listo", "bueno",
                "exacto", "perfecto", "aprobado", "apruebo", "borrala", "bórrala"}


def es_si(texto):
    """¿La respuesta de Walter a una autorización es un sí?

    Se compara por palabras completas, no por trozos: "si, borrala" traía una
    coma donde el código viejo esperaba un espacio y lo leía como un no. Una
    negación manda sobre una afirmación ("sí, pero no ahora" es un no), y si no
    se reconoce nada se devuelve False: ante la duda, no se autoriza.
    """
    palabras = set(re.findall(r"\w+", texto.lower(), re.UNICODE))
    if palabras & NEGACIONES:
        return False
    return bool(palabras & AFIRMACIONES)


def resumen_permiso(evento):
    """Frase corta y entendible de lo que Hermes quiere permiso para hacer."""
    partes = []
    for clave in ("tool", "tool_name", "action", "reason", "description"):
        v = evento.get(clave)
        if v and str(v) not in partes:
            partes.append(str(v))
    comando = evento.get("command") or evento.get("preview") or ""
    if comando:
        partes.append(str(comando)[:200])
    return limpiar(" — ".join(partes)) or "una acción que requiere su permiso"


# ---------------------------------------------------------------- aprendizaje por voz
def _orden_de_tarea(texto, sesion, decir, preguntar):
    """Atiende enseñar / listar / repetir / programar.

    Devuelve ("walter", frase) cuando la contesta Jarvis mismo, ("hermes", orden)
    cuando hay que mandarla a Hermes, o None si la orden no es de las suyas.

    decir(frase)      -> se lo cuenta a Walter por el canal que corresponda.
    preguntar(frase)  -> le pregunta y devuelve su respuesta (o "" si no puede).
    """
    bajo = texto.lower()
    estado = APRENDIENDO.get(sesion)

    # 1) Ya estamos aprendiendo: cada frase es un paso, hasta que diga que terminó.
    if estado is not None:
        if any(p in bajo for p in tareas.CANCELAR_APRENDER):
            del APRENDIENDO[sesion]
            return "walter", "Cancelado, Walter. No guardé nada."
        if any(p in bajo for p in tareas.FIN_APRENDER):
            del APRENDIENDO[sesion]
            if not estado["pasos"]:
                return "walter", ("No me alcanzó a dictar ningún paso, así que no "
                                  "guardé la tarea.")
            if not estado["nombre"]:
                estado["nombre"] = (preguntar("¿Cómo quiere que llame a esta tarea?")
                                    or "tarea sin nombre")
            slug, ruta = tareas.guardar(estado["nombre"], estado["pasos"])
            return "walter", (
                f"Listo. Guardé «{estado['nombre']}» con {len(estado['pasos'])} pasos "
                f"como habilidad {slug}. Ya puede decirme: repite la tarea de "
                f"{estado['nombre']}.")
        if not estado["nombre"]:
            estado["nombre"] = texto.strip(" .,")
            return "walter", (f"Anotado: la tarea se llama «{estado['nombre']}». "
                              "Dígame el primer paso.")
        estado["pasos"].append(texto.strip())
        return "walter", f"Paso {len(estado['pasos'])} anotado. ¿El siguiente?"

    # 2) Empezar a aprender.
    if any(p in bajo for p in tareas.INICIO_APRENDER):
        nombre = tareas.nombre_tras_disparador(texto, tareas.INICIO_APRENDER)
        nombre = re.sub(r"^(esta tarea|la tarea)\b", "", nombre, flags=re.I).strip(" .,")
        APRENDIENDO[sesion] = {"nombre": nombre, "pasos": []}
        if nombre:
            return "walter", (f"Lo escucho, Walter. Voy a aprender «{nombre}». Dígame el "
                              "primer paso. Cuando acabe, diga: fin del aprendizaje.")
        return "walter", ("Lo escucho. ¿Cómo se llama la tarea? Después me dicta los pasos, "
                          "uno por frase, y al final dice: fin del aprendizaje.")

    # 3) Qué sabe hacer.
    if any(p in bajo for p in tareas.LISTAR):
        return "walter", tareas.listar()

    # 4) Olvidar una tarea aprendida. Se confirma antes: borra los pasos que
    # Walter dictó, y rehacerlos cuesta más que preguntar una vez.
    if any(p in bajo for p in tareas.OLVIDAR):
        nombre = tareas.nombre_tras_disparador(texto, tareas.OLVIDAR)
        slug, datos = tareas.buscar(nombre or texto)
        if not datos:
            return "walter", (f"No tengo aprendida una tarea que se parezca a "
                              f"«{nombre or texto}», así que no hay nada que borrar. "
                              + tareas.listar())
        cuantos = len(datos["pasos"])
        respuesta = preguntar(f"Voy a borrar «{datos['nombre']}», con sus {cuantos} "
                              "pasos. Esto no se puede deshacer. ¿Lo borro?")
        if not (respuesta and es_si(respuesta)):
            return "walter", f"No lo borré, Walter. «{datos['nombre']}» sigue ahí."
        borrado, programada = tareas.olvidar(slug)
        if programada:
            decir(f"Borré «{borrado}». Ahora quito su programación.")
            return "hermes", tareas.instruccion_desprogramar(slug, borrado)
        return "walter", (f"Borrado. Ya no sé hacer «{borrado}» y su habilidad "
                          "desapareció de Hermes.")

    # 5) Repetir o programar una tarea aprendida.
    hay_repetir = any(p in bajo for p in tareas.REPETIR)
    hay_horario = bool(re.search(
        r"todos los d[íi]as|cada d[íi]a|cada (lunes|martes|mi[eé]rcoles|jueves|viernes|"
        r"s[áa]bado|domingo|semana|mes|hora)|a las \d|semanal|mensual|diario", bajo))
    if hay_repetir or (hay_horario and tareas._indice()):
        nombre = tareas.nombre_tras_disparador(texto, tareas.REPETIR) if hay_repetir else texto
        slug, datos = tareas.buscar(nombre or texto)
        if not datos:
            return "walter", (f"No tengo aprendida una tarea que se parezca a "
                              f"«{nombre or texto}». " + tareas.listar())
        if hay_horario:
            tareas.anotar_programacion(slug, texto.strip())
            decir(f"Voy a programar «{datos['nombre']}».")
            return "hermes", tareas.instruccion_programar(slug, datos, texto.strip())
        decir(f"Ejecuto «{datos['nombre']}». Le voy contando.")
        return "hermes", tareas.instruccion_repetir(slug, datos)
    return None


# ---------------------------------------------------------------- árbitro de FABLE (B14)
def _con_arbitro(permiso, decir):
    """Pone el árbitro de FABLE delante de la pregunta de permiso (Constitución §6).

    Niega sin preguntar lo prohibido (credenciales, código de internet, vigilancia, dinero), deja pasar
    una vez lo que solo lee carpetas de trabajo y pregunta lo demás, avisando si es de riesgo. Todo queda
    registrado. Si el árbitro no está o falla al cargar, Jarvis pregunta como siempre.
    """
    try:
        import sys
        ruta = os.path.expanduser(os.environ.get("FABLE_ARBITRO", "~/fable/fable/arbitro"))
        if ruta not in sys.path:
            sys.path.insert(0, ruta)
        import arbitro

        def al_negar(evento, decision):
            decir(f"Le negué a Hermes un permiso prohibido: {decision.motivo}")

        return arbitro.envolver(permiso, al_negar=al_negar)
    except Exception as e:
        print(f"[Árbitro] no disponible ({type(e).__name__}: {e}); pregunto como siempre")
        return permiso


# ---------------------------------------------------------------- orden -> Hermes
def responder(texto, sesion="jarvis-pc", decir=None, preguntar=None):
    """Devuelve (respuesta, origen) con origen "jarvis", "hermes" o "local".

    "jarvis": la contestó Jarvis solo (aprendizaje, listado). "hermes": la ejecutó
    Hermes en el equipo. "local": respaldo con el modelo local porque Hermes no
    estaba disponible.
    """
    decir = decir or (lambda f: None)
    preguntar = preguntar or (lambda f: "")

    # ¿Es una orden sobre las tareas aprendidas? Puede devolver texto para Walter
    # o una instrucción ya redactada para Hermes.
    propia = _orden_de_tarea(texto, sesion, decir, preguntar)
    if propia is not None:
        destino, contenido = propia
        if destino == "walter":
            return contenido, "jarvis"
        texto = contenido           # una tarea aprendida: sigue hacia Hermes
    elif any(p in texto.lower() for p in PALABRAS_ACCION + PALABRAS_CAPACIDAD):
        texto = texto + CONTEXTO_ACCION

    sin_red = not jarvis_red.hay_internet()  # B22
    if sin_red:
        print("[Red] sin internet: responde el modelo local")
        decir("No hay internet. Le respondo con el modelo local, que es más limitado.")
    if hermes_cliente.configurado() and not sin_red:
        texto = texto + CONTEXTO_PRECISION

        def permiso(evento, decision=None):
            """Hermes pide autorización: se la pedimos a Walter; sin respuesta, no."""
            riesgo = "Atención, esto es de riesgo. " if getattr(decision, "riesgo", False) else ""
            pregunta = (f"Walter, {riesgo}Hermes necesita su permiso para {resumen_permiso(evento)}. "
                        "¿Lo autorizo?")
            respuesta = preguntar(pregunta)
            if respuesta and es_si(respuesta):
                print(f"[Permiso] Walter autorizó: {resumen_permiso(evento)}")
                return "once"
            print(f"[Permiso] Denegado (respuesta: {respuesta!r})")
            return "deny"

        try:
            return hermes_runs.ejecutar(texto, sesion=sesion, al_progreso=decir,
                                        pedir_permiso=_con_arbitro(permiso, decir)), "hermes"
        except hermes_runs.HermesMudo as e:
            # B14: no se reintenta por la vía simple (volvería a esperar) ni se inventa con el modelo local.
            # B22: salvo que se haya caído internet: entonces sí responde el modelo local.
            print(f"[Hermes/runs] {e}; run detenido")
            sin_red = not jarvis_red.hay_internet(forzar=True)
            minutos = max(1, round(e.segundos / 60))
            if sin_red:
                decir("Se cayó internet. Le respondo con el modelo local.")
            else:
              return (f"Hermes no dio señales durante {minutos} minutos y detuve la tarea para no dejarlo "
                    "esperando. Puede repetir la orden; si vuelve a pasar, el proveedor del modelo está "
                    "fallando."), "jarvis"
        except Exception as e:
            print(f"[Hermes/runs] falló ({type(e).__name__}: {e}); "
                  "intento por la vía simple")
            try:
                return hermes_cliente.preguntar(texto, sesion=sesion), "hermes"
            except Exception as e2:
                print(f"[Hermes] no disponible ({type(e2).__name__}: {e2}); "
                      "responde el modelo local")

    # El LOCK protege el modelo local, que sí compite por la RAM;
    # la llamada HTTP a Hermes no necesita bloquear la voz del PC.
    with LOCK:
        if not sin_red and any(p in texto.lower() for p in PALABRAS_WEB):
            return j.ask(texto, agent="orchestrator",
                         tools=["web_search", "think"]), "local"
        return j.ask(texto, agent="simple"), "local"


# ---------------------------------------------------------------- Telegram
def leer_conf():
    conf = {}
    if os.path.exists(CONF_TG):
        for linea in open(CONF_TG, encoding="utf-8"):
            if "=" in linea and not linea.strip().startswith("#"):
                k, v = linea.split("=", 1)
                conf[k.strip()] = v.strip().strip('"').strip("'")
    return conf


def guardar_chat_id(chat_id):
    lineas = open(CONF_TG, encoding="utf-8").read().splitlines()
    lineas = [l for l in lineas if not l.startswith("TELEGRAM_CHAT_ID=")]
    lineas.append(f"TELEGRAM_CHAT_ID={chat_id}")
    with open(CONF_TG, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    os.chmod(CONF_TG, 0o600)


class Telegram:
    def __init__(self, token, chat_id):
        self.token = token
        self.api = f"https://api.telegram.org/bot{token}"
        self.chat_id = chat_id
        self.cli = httpx.Client(timeout=70)

    def texto(self, chat, contenido):
        contenido = contenido or "(sin respuesta)"
        for i in range(0, len(contenido), 4000):
            try:
                self.cli.post(f"{self.api}/sendMessage",
                              data={"chat_id": chat, "text": contenido[i:i + 4000]})
            except Exception as e:
                print(f"[Telegram] no pude enviar: {e}")

    def accion(self, chat, accion="typing"):
        try:
            self.cli.post(f"{self.api}/sendChatAction", data={"chat_id": chat, "action": accion})
        except Exception:
            pass

    def nota_de_voz(self, chat, contenido):
        piezas, sr = [], None
        for trozo in trozos_de_voz(limpiar(contenido, tope=None)):
            d, s = sintetizar(trozo)
            if d.ndim > 1:
                d = d.mean(axis=1)
            if sr is None:
                sr = s
            elif s != sr:  # Edge y Kokoro pueden diferir si hubo respaldo a mitad
                d = np.interp(np.linspace(0, len(d) - 1, int(len(d) * sr / s)),
                              np.arange(len(d)), d).astype("float32")
            piezas.append(d)
            piezas.append(np.zeros(int(sr * 0.25), dtype="float32"))  # pausa entre frases
        if not piezas:
            return
        data = np.concatenate(piezas)
        buf = io.BytesIO()
        sf.write(buf, data, sr, format="OGG", subtype="OPUS")
        self.cli.post(f"{self.api}/sendVoice", data={"chat_id": chat},
                      files={"voice": ("jarvis.ogg", buf.getvalue(), "audio/ogg")})

    def tecleando(self, chat):
        """Mantiene el "escribiendo..." de Telegram mientras Hermes trabaja.

        La señal de Telegram dura ~5 s; Hermes con herramientas puede tardar
        mucho más. Devuelve el Event con el que se detiene el latido.
        """
        parar = threading.Event()

        def latido():
            while not parar.wait(4):
                self.accion(chat, "typing")

        self.accion(chat, "typing")
        threading.Thread(target=latido, daemon=True).start()
        return parar

    def descargar(self, file_id):
        info = self.cli.get(f"{self.api}/getFile", params={"file_id": file_id}).json()
        ruta = info["result"]["file_path"]
        return self.cli.get(f"https://api.telegram.org/file/bot{self.token}/{ruta}").content

    # -------- narración y permisos por Telegram
    def _decir(self, chat):
        """Narra los pasos de Hermes sin inundar el chat: una línea por paso nuevo."""
        ultimo = {"frase": ""}

        def decir(frase):
            if frase and frase != ultimo["frase"]:
                ultimo["frase"] = frase
                self.texto(chat, f"⚙️ {frase}...")
        return decir

    def _preguntar(self, chat, sesion):
        """Pregunta por Telegram y espera la siguiente respuesta de Walter (4 min)."""
        def preguntar(frase):
            espera = {"respuesta": None, "listo": threading.Event()}
            PERMISOS[sesion] = espera
            self.texto(chat, f"❓ {frase}")
            try:
                if espera["listo"].wait(240):
                    return espera["respuesta"] or ""
                self.texto(chat, "No me respondió, así que no lo autoricé.")
                return ""
            finally:
                PERMISOS.pop(sesion, None)
        return preguntar

    def atender(self, msg):
        chat = str(msg.get("chat", {}).get("id", ""))
        if not chat:
            return
        quien = msg.get("from", {})
        nombre = f"{quien.get('first_name', '')} @{quien.get('username', '')}".strip()

        # Vinculación: el primer chat que escribe queda como el único autorizado.
        if not self.chat_id:
            self.chat_id = chat
            guardar_chat_id(chat)
            print(f"\n[Telegram] Vinculado con {nombre} (chat {chat}). Solo este chat podrá usar a Jarvis.")
            self.texto(chat, "Vinculado. Soy JARVIS, a su servicio, Walter. Escríbame o envíeme una nota de voz.")
            return
        if chat != self.chat_id:
            print(f"\n[Telegram] Mensaje ignorado de un chat no autorizado: {nombre} ({chat})")
            return

        sesion = f"jarvis-telegram-v2-{chat}"
        con_voz = False
        if "text" in msg:
            texto = msg["text"].strip()
            if texto in ("/start", "/ayuda"):
                self.texto(chat, AYUDA)
                return
        elif "voice" in msg or "audio" in msg:
            con_voz = True
            self.accion(chat, "typing")
            archivo = (msg.get("voice") or msg.get("audio"))["file_id"]
            with LOCK:
                texto = transcribir_array(ogg_a_array(self.descargar(archivo)))
            if not texto:
                self.texto(chat, "No logré entender la nota de voz. ¿Puede repetirla?")
                return
            self.texto(chat, f"🎙️ Entendí: {texto}")
        else:
            self.texto(chat, "Por ahora entiendo texto y notas de voz.")
            return

        print(f"\n[Telegram] Walter: {texto}")

        # ¿Hermes está esperando una autorización? Entonces esto es la respuesta.
        espera = PERMISOS.get(sesion)
        if espera is not None:
            espera["respuesta"] = texto
            espera["listo"].set()
            self.texto(chat, "Recibido." if es_si(texto) else "Entendido, no lo autorizo.")
            return

        # ¿Hay una tarea corriendo? Entonces esto la corrige o la detiene.
        run = hermes_runs.run_activo(sesion)
        if run is not None:
            if any(p in texto.lower().split() or p in texto.lower() for p in DETENER):
                try:
                    run.parar()
                    self.texto(chat, "🛑 Detenido, Walter.")
                except Exception as e:
                    self.texto(chat, f"No pude detenerlo: {e}")
                return
            try:
                if run.guiar(texto):
                    self.texto(chat, "✏️ Tomo nota y lo cambio sobre la marcha.")
                else:
                    self.texto(chat, "Está en un punto donde no puedo cambiarlo; "
                                     "espere a que termine o dígame: detente.")
            except Exception as e:
                self.texto(chat, f"No pude pasarle el cambio: {e}")
            return

        parar = self.tecleando(chat)
        try:
            resp, origen = responder(texto, sesion=sesion,
                                     decir=self._decir(chat),
                                     preguntar=self._preguntar(chat, sesion))
        finally:
            parar.set()
        print(f"[Telegram] JARVIS ({origen}): {resp}")
        aviso = {"hermes": "", "jarvis": "",
                 "local": "\n\n— respondió el modelo local: Hermes no estaba disponible."}
        self.texto(chat, resp + aviso.get(origen, ""))
        if con_voz:
            self.accion(chat, "record_voice")
            try:
                with LOCK:
                    self.nota_de_voz(chat, resp)
            except Exception as e:
                print(f"[Telegram] No pude enviar la nota de voz: {e}")

    def bucle(self):
        offset = None
        avisado_409 = False
        print("[Telegram] Conectado. Ya puede escribirle a Jarvis desde el celular.")
        while True:
            try:
                r = self.cli.get(f"{self.api}/getUpdates", params={"timeout": 50, "offset": offset})
                if r.status_code == 409:
                    if not avisado_409:
                        print("[Telegram] CONFLICTO: otro programa usa este mismo bot (¿Hermes?). "
                              "Jarvis necesita un bot propio creado en @BotFather.")
                        avisado_409 = True
                    time.sleep(30)
                    continue
                if r.status_code == 401:
                    print("[Telegram] Token inválido. Revise ~/.openjarvis/telegram.env")
                    return
                for upd in r.json().get("result", []):
                    offset = upd["update_id"] + 1
                    msg = upd.get("message")
                    if not msg:
                        continue
                    # En su propio hilo: así el bucle sigue leyendo mensajes mientras
                    # Hermes trabaja, que es lo que permite corregirlo o detenerlo.
                    threading.Thread(target=self._atender_seguro, args=(msg,),
                                     daemon=True).start()
            except Exception as e:
                print(f"[Telegram] Sin conexión ({type(e).__name__}). Reintento en 10 s...")
                time.sleep(10)

    def _atender_seguro(self, msg):
        try:
            self.atender(msg)
        except Exception as e:
            print(f"[Telegram] Error atendiendo mensaje: {type(e).__name__}: {e}")
            try:
                self.texto(str(msg["chat"]["id"]), "Disculpe, Walter, tuve un error. Intente de nuevo.")
            except Exception:
                pass


AYUDA = (
    "JARVIS en línea. Hermes ejecuta en el equipo y yo le cuento.\n\n"
    "• Órdenes: «abre Chrome y entra a worbit.io», «ejecuta este comando».\n"
    "  El navegador abre con ventana en el escritorio, para que lo vea.\n"
    "• Enseñarme una tarea: «aprende esta tarea», luego los pasos uno por mensaje, "
    "y al final «fin del aprendizaje».\n"
    "• Repetirla: «repite la tarea de ...». Programarla: «... todos los días a las 8».\n"
    "• Qué sé hacer: «¿qué tareas sabes?». Olvidar una: «olvida la tarea de ...».\n"
    "• Mientras trabajo: escríbame para corregirme, o «detente» para parar."
)


def iniciar_telegram():
    global TG
    conf = leer_conf()
    token = conf.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        print("[Telegram] No configurado (falta ~/.openjarvis/telegram.env). Solo modo PC.")
        return
    TG = Telegram(token, conf.get("TELEGRAM_CHAT_ID", ""))
    if not TG.chat_id:
        print("[Telegram] Sin vincular: envíe cualquier mensaje a su bot desde el celular para vincularlo.")
    threading.Thread(target=TG.bucle, daemon=True).start()


# ---------------------------------------------------------------- buzón de avisos
def vigilar_avisos():
    """Las tareas programadas dejan su resultado en ~/.openjarvis/avisos/.

    Hermes ya no tiene Telegram, así que este buzón es su única vía para avisarle
    a Walter. Jarvis lo revisa, lo manda al celular y lo deja hablado si está al PC.
    """
    while True:
        try:
            for ruta, contenido in tareas.avisos_pendientes():
                if not contenido:
                    tareas.marcar_entregado(ruta)
                    continue
                nombre = os.path.basename(ruta)
                print(f"\n[Aviso] {nombre}: {contenido[:200]}")
                if TG and TG.chat_id:
                    TG.texto(TG.chat_id, f"🔔 Tarea programada ({nombre}):\n\n{contenido}")
                # Se marca entregado ANTES de hablar: la voz sale por Edge TTS, que
                # depende de la red, y si se colgara el aviso quedaría sin marcar y se
                # reenviaría al celular en cada vuelta.
                tareas.marcar_entregado(ruta)
                # En voz alta solo si Jarvis está libre: el LOCK lo tiene el micrófono
                # o el altavoz cuando Walter está hablando con él, y un aviso no debe
                # pisar esa conversación. Si está ocupado, queda el mensaje del celular.
                if LOCK.acquire(blocking=False):
                    try:
                        hablar(f"Walter, aviso de una tarea programada. {contenido}")
                    except Exception as e:
                        print(f"[Aviso] no pude leerlo en voz alta: {e}")
                    finally:
                        LOCK.release()
        except Exception as e:
            print(f"[Aviso] error revisando el buzón: {type(e).__name__}: {e}")
        time.sleep(20)


# ---------------------------------------------------------------- principal
def _kokoro():
    """Respaldo de voz local. Se construye solo si Edge TTS falla: cargar el
    modelo cuesta ~1 GB de RAM, que así no se paga en operación normal."""
    from openjarvis.speech.kokoro_tts import KokoroTTSBackend
    return KokoroTTSBackend(device="cpu")


def _preguntar_por_voz(frase):
    """Pregunta en voz alta y escucha la respuesta de Walter, ahí mismo."""
    print(f"\n[Pregunta] {frase}")
    try:
        hablar(frase)
        print("Escuchando su respuesta...")
        texto = transcribir_array(escuchar(max_s=15), mostrar_nivel=True)
        print(f"Respuesta: {texto!r}")
        return texto
    except Exception as e:
        print(f"[Pregunta] no pude escuchar la respuesta: {e}")
        return ""


def main():
    global stt, tts, j
    print("Cargando JARVIS (la primera vez tarda)...")
    stt = WhisperModel(MODELO_STT, device="cpu", compute_type="int8", cpu_threads=4)
    tts = voz_edge.EdgeConRespaldo(respaldo=_kokoro)
    j = Jarvis()
    iniciar_telegram()
    threading.Thread(target=vigilar_avisos, daemon=True).start()
    hablar("Sistemas en línea. A su servicio, Walter.")
    try:
        while True:
            input("\n[Enter] para hablar  (Ctrl+C para salir) ")
            print("Escuchando... (hable después del pitido)")
            try:
                audio = escuchar()
                with LOCK:
                    texto, confianza = transcribir(audio, mostrar_nivel=True)
                if not texto:
                    print("No le escuché.")
                    hablar("No le escuché, Walter.")
                    continue
                print(f"Tú: {texto}   (confianza {confianza:.2f})")
                # Solo una despedida corta apaga: antes "salir de la página" lo cerraba.
                palabras = re.findall(r"\w+", texto.lower())
                if len(palabras) <= 3 and any(p in palabras for p in SALIR):
                    hablar("Hasta luego, Walter.")
                    break
                if confianza < CONFIANZA_MIN:
                    si = _preguntar_por_voz(f"No estoy seguro de haberle entendido. ¿Dijo: {texto}?")
                    if not es_si(si):
                        hablar("Entendido. Repítamelo, por favor.")
                        continue
                elif any(p in texto.lower() for p in PALABRAS_ACCION):
                    hablar(f"Entendido: {texto}")
                print("Pensando...")
                resp, origen = responder(texto, sesion="jarvis-pc",
                                         decir=hablar, preguntar=_preguntar_por_voz)
                print(f"JARVIS ({origen}): {resp}")
                with LOCK:
                    hablar(resp)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"[Error] {type(e).__name__}: {e}")
                hablar("Disculpe, Walter, tuve un error. Intente de nuevo.")
    except (KeyboardInterrupt, EOFError):
        print("\nApagando.")
    finally:
        j.close()


if __name__ == "__main__":
    main()
