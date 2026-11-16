#!/usr/bin/env python3
"""B22: transforma jarvis_voz.py para que, sin internet, responda el modelo local (Ollama) en vez de quedarse esperando a Hermes.
  python3 aplicar_red.py <jarvis_voz.py de entrada> <salida>      (no toca la entrada)
Cambios exactos (falla si el código no es el esperado):
  1. importa jarvis_red;
  2. sin internet: avisa y salta Hermes;
  3. si Hermes queda mudo y ya no hay internet: modelo local en vez del mensaje de corte;
  4. sin internet no intenta la búsqueda web del modelo local.
Códigos: 0 hecho · 2 uso · 3 ya aplicado o código distinto (no escribe)."""
import sys

MARCA = "import jarvis_red  # B22"
CAMBIOS = [
    ("import voz_edge\n", "import voz_edge\n" + MARCA + "\n"),
    ("    if hermes_cliente.configurado():\n        texto = texto + CONTEXTO_PRECISION\n",
     "    sin_red = not jarvis_red.hay_internet()  # B22\n"
     "    if sin_red:\n"
     "        print(\"[Red] sin internet: responde el modelo local\")\n"
     "        decir(\"No hay internet. Le respondo con el modelo local, que es más limitado.\")\n"
     "    if hermes_cliente.configurado() and not sin_red:\n        texto = texto + CONTEXTO_PRECISION\n"),
    ("        except hermes_runs.HermesMudo as e:\n"
     "            # B14: no se reintenta por la vía simple (volvería a esperar) ni se inventa con el modelo local.\n"
     "            print(f\"[Hermes/runs] {e}; run detenido\")\n"
     "            minutos = max(1, round(e.segundos / 60))\n"
     "            return (",
     "        except hermes_runs.HermesMudo as e:\n"
     "            # B14: no se reintenta por la vía simple (volvería a esperar) ni se inventa con el modelo local.\n"
     "            # B22: salvo que se haya caído internet: entonces sí responde el modelo local.\n"
     "            print(f\"[Hermes/runs] {e}; run detenido\")\n"
     "            sin_red = not jarvis_red.hay_internet(forzar=True)\n"
     "            minutos = max(1, round(e.segundos / 60))\n"
     "            if sin_red:\n"
     "                decir(\"Se cayó internet. Le respondo con el modelo local.\")\n"
     "            else:\n"
     "              return ("),
    ("        if any(p in texto.lower() for p in PALABRAS_WEB):\n",
     "        if not sin_red and any(p in texto.lower() for p in PALABRAS_WEB):\n"),
]


def transformar(t: str) -> str:
    if MARCA in t:
        raise ValueError("B22 ya está aplicado")
    for viejo, nuevo in CAMBIOS:
        if t.count(viejo) != 1:
            raise ValueError(f"no encuentro exactamente una vez: {viejo.splitlines()[0].strip()!r}")
        t = t.replace(viejo, nuevo)
    return t


def main(a):
    if len(a) != 3: print(__doc__); return 2
    try: nuevo = transformar(open(a[1], encoding="utf-8").read())
    except ValueError as e: print(f"PROBLEMA: {e}. Nada cambió."); return 3
    with open(a[2], "w", encoding="utf-8") as f: f.write(nuevo)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
