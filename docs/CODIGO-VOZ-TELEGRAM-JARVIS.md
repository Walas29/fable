# Código de Jarvis: reconocer tu voz y responder con voz desde Telegram

Extraído **tal cual** de producción el 18 nov 2026 (no es una reescritura). Sin claves: el token y el id de chat se leen de `~/.openjarvis/telegram.env` en tiempo de ejecución.

## Cómo fluye

1. Tú mandas una **nota de voz** a tu bot de Telegram (OGG/Opus).
2. `Telegram.bucle` la recibe con `getUpdates` (long polling) y abre un hilo por mensaje: `_atender_seguro` → `atender`.
3. `atender` descarga el audio (`getFile` → `descargar`), lo convierte a 16 kHz mono (`ogg_a_array`, librería PyAV) y lo transcribe (`transcribir_array`, faster-whisper `small` con VAD Silero y vocabulario propio). Te contesta «🎙️ Entendí: …».
4. `responder()` manda el texto a Hermes (`hermes_runs.ejecutar`) y narra los pasos; si Hermes cae, responde el modelo local.
5. La respuesta vuelve como texto (`sendMessage`) y, como tú hablaste, también como **nota de voz**: `nota_de_voz` parte el texto en trozos (`trozos_de_voz`), sintetiza cada uno (`sintetizar` → Edge TTS `es-CO-SalomeNeural`, y Kokoro `ef_dora` si Edge falla), los une, los codifica a OGG/Opus y los envía con `sendVoice`.

**Ojo:** lo que Jarvis hace es *transcribir lo que dices*, no *identificar quién eres*. No hay reconocimiento de hablante. La seguridad la da que **solo el chat vinculado** (`TELEGRAM_CHAT_ID`) puede usarlo: los demás se ignoran.

Dependencias (venv `~/.openjarvis/src/.venv`): `faster-whisper`, `av` (PyAV), `numpy`, `soundfile`, `httpx`, `edge-tts`, `kokoro` (respaldo), `sounddevice` (solo voz del PC), `openjarvis`.

Configuración (`~/.openjarvis/telegram.env`, permisos 600; solo nombres): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`. Hermes: `~/.openjarvis/hermes.env` (`HERMES_API_URL`, `HERMES_API_KEY`).

---

## 1. `jarvis_voz.py` — cabecera, constantes y utilidades (líneas 1–158)
```python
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


```

## 2. Reconocimiento de voz: transcribir (líneas 159–188)
```python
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
```

## 3. Audio de Telegram y síntesis de voz (líneas 266–302)
```python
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

```

## 4. Sí/No por voz (líneas 296–317)
```python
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


```

## 5. responder(): decide quién contesta (líneas 450–522)
```python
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


```

## 6. Configuración de Telegram (líneas 524–542)
```python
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


```

## 7. Clase Telegram completa: recibir, transcribir, responder en texto y voz (líneas 543–786)
```python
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


```

## 8. Arranque (líneas 824–860)
```python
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
```

## 9. `voz_edge.py` completo (Edge TTS con Kokoro de respaldo)
```python
"""Voz de Jarvis: Edge TTS primero, Kokoro local como respaldo.

Edge TTS sintetiza en la nube (sin modelo en RAM); Kokoro, que ocupa ~1 GB al
cargarse, solo se construye si Edge falla. Implementa el contrato TTSBackend de
OpenJarvis, así que jarvis_voz.py lo usa igual que antes: sintetizar() hace
sf.read() sobre los bytes y soundfile lee MP3 (Edge) y WAV (Kokoro).

El archivo NO se llama edge_tts.py a propósito: ~/.openjarvis es sys.path[0] al
ejecutar jarvis_voz.py y taparía la librería edge-tts.
"""
import asyncio
import time

import edge_tts

from openjarvis.speech.tts import TTSBackend, TTSResult

VOZ_EDGE = "es-CO-SalomeNeural"

# Si Microsoft no responde, no se reintenta Edge en cada frase: cada intento
# fallido costaría hasta CONECTAR_S de espera antes de caer a Kokoro.
ENFRIAR_TRAS_FALLO_S = 60
CONECTAR_S = 8
RECIBIR_S = 20
TOTAL_S = 30


async def _edge(texto, voz):
    com = edge_tts.Communicate(texto, voz, connect_timeout=CONECTAR_S,
                               receive_timeout=RECIBIR_S)
    audio = bytearray()
    async for trozo in com.stream():
        if trozo["type"] == "audio":
            audio += trozo["data"]
    if not audio:
        raise RuntimeError("Edge TTS no devolvió audio")
    return bytes(audio)


class EdgeConRespaldo(TTSBackend):
    """Edge TTS con Kokoro como respaldo perezoso.

    *respaldo* es una función sin argumentos que devuelve el backend de
    respaldo; se llama una sola vez, la primera vez que hace falta.
    """

    backend_id = "edge_con_respaldo"

    def __init__(self, respaldo=None, voz_edge=VOZ_EDGE):
        self._voz_edge = voz_edge
        self._crear_respaldo = respaldo
        self._respaldo = None
        self._edge_apagado_hasta = 0.0
        self.ultimo_origen = ""  # "edge" o "respaldo", para trazas

    def _usar_respaldo(self, texto, voice_id, speed):
        if self._respaldo is None:
            if self._crear_respaldo is None:
                raise RuntimeError("Edge TTS falló y no hay respaldo configurado")
            self._respaldo = self._crear_respaldo()
        self.ultimo_origen = "respaldo"
        # Kokoro entrega WAV; el formato pedido por el llamador no importa
        # porque quien lo consume decodifica con soundfile.
        return self._respaldo.synthesize(texto, voice_id=voice_id, speed=speed,
                                         output_format="wav")

    def synthesize(self, text, *, voice_id="", speed=1.0, output_format="mp3"):
        """*voice_id* es la voz del respaldo (p. ej. "ef_dora"); Edge usa la suya."""
        if time.monotonic() >= self._edge_apagado_hasta:
            try:
                audio = asyncio.run(asyncio.wait_for(_edge(text, self._voz_edge),
                                                     TOTAL_S))
                self.ultimo_origen = "edge"
                return TTSResult(audio=audio, format="mp3", voice_id=self._voz_edge,
                                 metadata={"backend": "edge_tts"})
            except Exception as e:
                self._edge_apagado_hasta = time.monotonic() + ENFRIAR_TRAS_FALLO_S
                print(f"[Voz] Edge TTS no disponible ({type(e).__name__}: {e}); "
                      f"uso Kokoro durante {ENFRIAR_TRAS_FALLO_S} s")
        return self._usar_respaldo(text, voice_id, speed)

    def available_voices(self):
        return [self._voz_edge]

    def health(self):
        return time.monotonic() >= self._edge_apagado_hasta
```

## 10. `hermes_cliente.py` completo
```python
"""Cliente del api_server local de Hermes, para que Jarvis delegue el razonamiento.

Jarvis es la interfaz (Telegram + voz); Hermes razona y ejecuta en Linux Mint.
La conexión es HTTP a 127.0.0.1 contra el gateway de Hermes, que ya está
corriendo como servicio: no se lanza ningún proceso nuevo por mensaje.

Configuración: ~/.openjarvis/hermes.env (HERMES_API_URL, HERMES_API_KEY).
"""
import os

import httpx

CONF = os.path.expanduser("~/.openjarvis/hermes.env")

# Hermes usa herramientas (terminal, archivos, web) y puede tardar.
# connect corto para detectar rápido que el gateway está caído;
# read largo para no cortarle una tarea a medias.
ESPERA = httpx.Timeout(connect=5.0, read=300.0, write=30.0, pool=5.0)

# Encabezado que Hermes expone en /v1/capabilities como session_continuity_header:
# mantiene el hilo de conversación por chat.
CABECERA_SESION = "X-Hermes-Session-Id"


def _conf():
    datos = {}
    if os.path.exists(CONF):
        for linea in open(CONF, encoding="utf-8"):
            if "=" in linea and not linea.strip().startswith("#"):
                k, v = linea.split("=", 1)
                datos[k.strip()] = v.strip().strip('"').strip("'")
    return datos


_C = _conf()
URL = _C.get("HERMES_API_URL", "http://127.0.0.1:8642/v1")
CLAVE = _C.get("HERMES_API_KEY", "")


def configurado():
    """True si hay clave; si no, Jarvis debe responder con su modelo local."""
    return bool(CLAVE)


def disponible(espera=3.0):
    """Comprueba rápido si el gateway de Hermes está escuchando."""
    if not CLAVE:
        return False
    try:
        base = URL.rsplit("/v1", 1)[0]
        return httpx.get(f"{base}/health", timeout=espera).status_code == 200
    except Exception:
        return False


def preguntar(texto, sesion="jarvis-pc"):
    """Manda *texto* a Hermes y devuelve su respuesta.

    *sesion* identifica el hilo: un id estable por chat de Telegram hace que
    Hermes recuerde el contexto entre mensajes. Lanza excepción si falla, para
    que quien llame pueda caer al modelo local.
    """
    if not CLAVE:
        raise RuntimeError(f"falta HERMES_API_KEY en {CONF}")

    r = httpx.post(
        f"{URL}/chat/completions",
        timeout=ESPERA,
        headers={
            "Authorization": f"Bearer {CLAVE}",
            "Content-Type": "application/json",
            CABECERA_SESION: sesion,
        },
        json={
            "model": "hermes-agent",
            "messages": [{"role": "user", "content": texto}],
        },
    )
    r.raise_for_status()
    datos = r.json()
    if "error" in datos:
        raise RuntimeError(str(datos["error"])[:300])
    contenido = datos["choices"][0]["message"].get("content") or ""
    contenido = contenido.strip()
    if not contenido:
        raise RuntimeError("Hermes devolvió una respuesta vacía")
    return contenido
```

## 11. `hermes_runs.py` completo (tareas, progreso y permisos)
```python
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
```
