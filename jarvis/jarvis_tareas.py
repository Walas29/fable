"""Memoria de procedimientos de Jarvis: enseñar, repetir y programar tareas.

Walter enseña una tarea hablando paso a paso. Jarvis la escribe como una *skill*
de Hermes en ~/.hermes/skills/<slug>/SKILL.md, que es donde Hermes ya busca sus
procedimientos, y guarda su propio índice en ~/.openjarvis/procedimientos.json
para poder listarlas por voz sin tener que preguntarle a Hermes.

Lo escribe Jarvis directamente, no el modelo: así una tarea enseñada no se pierde
porque el modelo decidiera no llamar a `skill_manage`.

El buzón ~/.openjarvis/avisos/ es la vía por la que las tareas programadas le
hablan a Walter: el trabajo de cron deja un .txt ahí y Jarvis lo lee en voz alta
y lo manda al celular. Resuelve el pendiente de que Hermes ya no tiene Telegram.
"""
import json
import os
import re
import unicodedata
from datetime import datetime

DIR_SKILLS = os.path.expanduser("~/.hermes/skills")
INDICE = os.path.expanduser("~/.openjarvis/procedimientos.json")
AVISOS = os.path.expanduser("~/.openjarvis/avisos")
ENTREGADOS = os.path.join(AVISOS, "entregados")

# Lo que dice Walter para abrir y cerrar el modo aprendizaje.
INICIO_APRENDER = (
    "aprende esta tarea", "aprende la tarea", "aprende a ", "aprende cómo",
    "aprende como", "quiero enseñarte", "te voy a enseñar", "apréndete",
)
FIN_APRENDER = (
    "fin del aprendizaje", "termina el aprendizaje", "termino el aprendizaje",
    "ya está la tarea", "ya esta la tarea", "guarda la tarea", "fin de la tarea",
    "eso es todo", "hasta aquí la tarea", "hasta aqui la tarea",
)
CANCELAR_APRENDER = ("cancela el aprendizaje", "olvida la tarea", "cancela la tarea")
REPETIR = (
    "repite la tarea", "ejecuta la tarea", "haz la tarea", "corre la tarea",
    "repite el procedimiento", "ejecuta el procedimiento",
)
OLVIDAR = (
    "olvida la tarea", "borra la tarea", "elimina la tarea", "quita la tarea",
    "olvida el procedimiento", "borra el procedimiento", "ya no hagas la tarea",
    "olvídate de la tarea", "olvidate de la tarea",
)
LISTAR = (
    "qué tareas sabes", "que tareas sabes", "qué sabes hacer", "que sabes hacer",
    "lista las tareas", "qué procedimientos", "que procedimientos",
    "qué habilidades", "que habilidades",
)


def _slug(texto):
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return (t or "tarea")[:48]


def _indice():
    if os.path.exists(INDICE):
        try:
            return json.load(open(INDICE, encoding="utf-8"))
        except ValueError:
            pass
    return {}


def _guardar_indice(d):
    with open(INDICE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def nombre_tras_disparador(texto, disparadores):
    """"repite la tarea de publicar" -> "publicar". "" si no dijo cuál."""
    bajo = texto.lower()
    for d in disparadores:
        i = bajo.find(d)
        if i >= 0:
            resto = texto[i + len(d):].strip()
            resto = re.sub(r"^(de|del|la|el|mi|a|para)\s+", "", resto, flags=re.I).strip()
            return resto.strip(" .,;:")
    return ""


def _palabras(texto):
    """Palabras significativas de un texto, sin tildes y sin relleno."""
    vacias = {"la", "el", "los", "las", "de", "del", "mi", "mis", "un", "una", "para",
              "con", "que", "en", "al", "a", "y", "o", "tarea", "procedimiento"}
    return {p for p in _slug(texto).split("-") if p and p not in vacias and len(p) > 2}


def buscar(nombre):
    """Encuentra un procedimiento por nombre aproximado. Devuelve (slug, datos) o (None, None).

    Compara contra el slug Y contra el nombre guardado: no siempre coinciden
    (la tarea de entrar a Worbit se llama "entrar a mi panel de worbit" pero su
    slug es "entrar-a-worbit-broker"), y antes se buscaba solo en el slug, así
    que Jarvis decía no conocer una tarea que acababa de listar.
    """
    idx = _indice()
    s = _slug(nombre)
    if s in idx:
        return s, idx[s]
    for slug, datos in idx.items():
        if s and (s in slug or slug in s):
            return slug, datos

    pedidas = _palabras(nombre)
    if not pedidas:
        return None, None
    mejor, mejor_puntos = None, 0
    for slug, datos in idx.items():
        suyas = _palabras(slug) | _palabras(datos.get("nombre", ""))
        puntos = len(pedidas & suyas)
        if puntos > mejor_puntos:
            mejor, mejor_puntos = (slug, datos), puntos
    # Al menos la mitad de lo que dijo Walter tiene que encajar: así "entrar a mi
    # panel de worbit" acierta, pero "cocinar arepas" no se cuela por una palabra.
    if mejor and mejor_puntos * 2 >= len(pedidas):
        return mejor
    return None, None


def guardar(nombre, pasos):
    """Escribe la skill en Hermes y la apunta en el índice de Jarvis.

    Devuelve (slug, ruta_del_SKILL_md).
    """
    slug = _slug(nombre)
    carpeta = os.path.join(DIR_SKILLS, slug)
    os.makedirs(carpeta, exist_ok=True)
    hoy = datetime.now().strftime("%Y-%m-%d")
    numerados = "\n".join(f"{i}. {p}" for i, p in enumerate(pasos, 1))
    descripcion = (f"Procedimiento que Walter le enseño a Jarvis por voz el {hoy}: "
                   f"{nombre}. Invocar cuando Walter pida repetir o ejecutar esta tarea.")
    cuerpo = f"""---
name: {slug}
description: "{descripcion}"
version: 1.0.0
author: Jarvis (dictado por Walter)
platforms: [linux]
---

# {nombre}

Tarea enseñada por Walter de viva voz el {hoy} a través de Jarvis.
Los pasos están tal como él los dictó: respétalos en orden.

## Pasos

{numerados}

## Reglas

- Las acciones de navegador van en el navegador **visible** (`browser.headed: true`),
  para que Walter pueda ver lo que se está haciendo.
- Si un paso quedó ambiguo, pregúntale a Walter antes de inventarlo.
- Nada de borrar archivos, enviar correos, publicar contenido ni mover dinero
  sin que Walter lo autorice en ese momento.
- Si la tarea corre programada y nadie puede responder, detente y deja el motivo
  en el aviso.

## Cómo avisar del resultado

Al terminar, escribe un resumen de dos o tres frases en un archivo nuevo
`~/.openjarvis/avisos/<fecha-hora>-{slug}.txt`. Jarvis lo lee en voz alta y se lo
manda a Walter al celular.
"""
    ruta = os.path.join(carpeta, "SKILL.md")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(cuerpo)
    idx = _indice()
    idx[slug] = {"nombre": nombre, "pasos": pasos, "creada": hoy, "skill": ruta,
                 "programada": idx.get(slug, {}).get("programada", "")}
    _guardar_indice(idx)
    return slug, ruta


def olvidar(slug):
    """Borra una tarea aprendida: su skill y su entrada en el índice.

    Solo borra carpetas que estén en el índice de Jarvis, así una skill que
    Walter o Hermes escribieron a mano nunca se va por error. Devuelve
    (nombre, estaba_programada) para que quien llame pueda avisar y, si hacía
    falta, mandar a Hermes a borrar también el trabajo de cron.
    """
    import shutil

    idx = _indice()
    datos = idx.get(slug)
    if datos is None:
        return None, False
    carpeta = os.path.join(DIR_SKILLS, slug)
    # Doble comprobación antes de borrar: dentro de DIR_SKILLS y no la raíz.
    real = os.path.realpath(carpeta)
    if real.startswith(os.path.realpath(DIR_SKILLS) + os.sep) and os.path.isdir(real):
        shutil.rmtree(real, ignore_errors=True)
    programada = bool(datos.get("programada"))
    del idx[slug]
    _guardar_indice(idx)
    return datos["nombre"], programada


def instruccion_desprogramar(slug, nombre):
    """Lo que Jarvis le manda a Hermes para quitar el trabajo de cron de una tarea."""
    return (
        f"Borra con cronjob_manage el trabajo programado `jarvis-{slug}` (era la tarea "
        f"\"{nombre}\", que Walter acaba de mandar olvidar). Si no existe, dímelo y no "
        "pasa nada. No toques ningún otro trabajo: revision-diaria, "
        "autoevaluacion-semanal, auditor y sesion-reposo se quedan como están. "
        "Confírmame qué quedó borrado."
    )


def anotar_programacion(slug, cuando):
    idx = _indice()
    if slug in idx:
        idx[slug]["programada"] = cuando
        _guardar_indice(idx)


def listar():
    """Frase para decir en voz alta con las tareas que Jarvis sabe."""
    idx = _indice()
    if not idx:
        return ("Todavía no me ha enseñado ninguna tarea, Walter. Dígame "
                "'Jarvis, aprende esta tarea' y la vamos armando paso a paso.")
    partes = []
    for datos in idx.values():
        p = datos["nombre"]
        if datos.get("programada"):
            p += f", programada {datos['programada']}"
        partes.append(p)
    return "Sé hacer " + str(len(partes)) + ": " + "; ".join(partes) + "."


# ------------------------------------------------------- órdenes para Hermes
def instruccion_repetir(slug, datos):
    """Lo que Jarvis le manda a Hermes para repetir una tarea aprendida."""
    pasos = "\n".join(f"{i}. {p}" for i, p in enumerate(datos["pasos"], 1))
    return (
        f"Ejecuta ahora el procedimiento que Walter te enseñó, llamado "
        f"\"{datos['nombre']}\" (skill `{slug}`, en {datos['skill']}).\n\n"
        f"Pasos tal como él los dictó:\n{pasos}\n\n"
        "Hazlo de verdad, no me describas lo que harías. Las acciones de navegador "
        "en el navegador visible, que Walter está mirando la pantalla. Si un paso "
        "está ambiguo o necesita un dato que no tienes, para y pregúntale. "
        "Al final dime en dos frases qué quedó hecho."
    )


def instruccion_programar(slug, datos, cuando):
    """Lo que Jarvis le manda a Hermes para dejar la tarea programada."""
    return (
        f"Programa como trabajo recurrente el procedimiento \"{datos['nombre']}\" "
        f"(skill `{slug}`). Cuándo: {cuando}.\n\n"
        "Usa la herramienta cronjob_manage. Requisitos obligatorios:\n"
        f"- nombre del trabajo: jarvis-{slug}\n"
        "- entrega: `local` (NO telegram: Hermes ya no tiene Telegram conectado).\n"
        f"- el prompt del trabajo debe decir: ejecuta la skill `{slug}` y, al terminar, "
        f"escribe el resultado en un archivo nuevo "
        f"~/.openjarvis/avisos/$(date +%Y%m%d-%H%M)-{slug}.txt usando write_file. "
        "Ese archivo es la única forma de avisarle a Walter, porque Jarvis lee esa "
        "carpeta y se lo manda al celular.\n"
        "- zona horaria: la del equipo (America/Bogota).\n\n"
        "Cuando lo tengas creado, confírmame el nombre del trabajo y la expresión "
        "cron exacta que quedó."
    )


def instruccion_aprender_viendo(nombre):
    """Cuando Walter prefiere que Hermes documente lo que él va haciendo."""
    return (
        f"Walter quiere enseñarte la tarea \"{nombre}\" mostrándotela. Observa el "
        "estado actual del sistema y la pantalla con las herramientas que tengas "
        "(browser_snapshot, computer_use con una captura, terminal), apunta lo que "
        "ya existe y pregúntale a Walter el primer paso. No ejecutes nada todavía."
    )


# ------------------------------------------------------- buzón de avisos
def avisos_pendientes():
    """[(ruta, texto)] de los avisos que las tareas programadas dejaron sin entregar."""
    os.makedirs(ENTREGADOS, exist_ok=True)
    salida = []
    try:
        nombres = sorted(os.listdir(AVISOS))
    except OSError:
        return salida
    for n in nombres:
        ruta = os.path.join(AVISOS, n)
        if not os.path.isfile(ruta) or n.startswith("."):
            continue
        try:
            salida.append((ruta, open(ruta, encoding="utf-8", errors="replace").read().strip()))
        except OSError:
            pass
    return salida


def marcar_entregado(ruta):
    os.makedirs(ENTREGADOS, exist_ok=True)
    destino = os.path.join(ENTREGADOS, os.path.basename(ruta))
    try:
        os.replace(ruta, destino)
    except OSError:
        pass
