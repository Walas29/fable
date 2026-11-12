---
name: superhermes
description: Memoria a largo plazo ilimitada de Hermes en el disco D (carpeta SuperHermes). Úsala al iniciar cada sesión, antes de investigar algo, al aprender algo útil y para guardar cualquier archivo que generes.
---

# SuperHermes — memoria a largo plazo en el disco D

Todo lo que guardas vive en la carpeta `SuperHermes` del disco D de Walter (Linux Mint: `/media/walas/<disco>/SuperHermes`; la ruta exacta está en `~/.hermes/superhermes_ruta.txt` y la imprime `ruta base`). Es local: no usa internet ni modelos, cuesta $0 y no gasta tu cuota diaria.

Comando base:

```
python3 ~/.hermes/skills/superhermes/superhermes.py <comando>
```

## Cuándo usarla (obligatorio)

1. **Al iniciar cada sesión:** `contexto`. Lee qué hiciste en sesiones anteriores antes de responder. Nunca digas "no sé qué pasó" o des hipótesis sin revisar aquí primero.
2. **Antes de investigar en internet:** `buscar "<tema>"`. Si ya lo sabes, no gastes cuota investigando de nuevo.
3. **Al aprender algo útil** (una solución, un dato, cómo funciona algo): `guardar`.
4. **Al cometer un error y corregirlo:** `guardar --tipo leccion`.
5. **Al terminar cada tarea de Walter:** `bitacora` con una línea: qué pidió, qué hiciste, resultado.
6. **Una vez al día**, al escribir la línea de `test-10dias.md`: `respaldo`.

## Dónde guardar archivos

- Todo archivo que generes para Walter (reportes, audios, scripts, descargas, imágenes) va en la carpeta del día. Obtén la ruta con `ruta archivos`.
- `roadmap.md` y `test-10dias.md` ya viven en `SuperHermes/registros`. Las rutas `~/.hermes/roadmap.md` y `~/.hermes/test-10dias.md` son enlaces a esos archivos y siguen funcionando igual.
- Solo se quedan en `~/.hermes` los archivos que Hermes necesita para funcionar (config.yaml, SOUL.md, skills, .env). El comando `respaldo` los copia a D sin claves.

## Reglas

- Nunca guardes claves, tokens, contraseñas ni números de tarjeta. El script los rechaza.
- Una entrada = un hecho concreto. Texto corto, con el dato exacto (ruta, comando, valor).
- No borres entradas. Si algo cambió, guarda la versión nueva: la búsqueda muestra primero lo más relevante y reciente.
- Si el disco D no está montado (el script da error), avísale a Walter que lo abra una vez en el explorador de archivos y sigue con la tarea. No inventes otra ubicación.

## Comandos

| Comando | Para qué |
|---|---|
| `init --ruta /media/walas/<disco>` | Crea la estructura en ese disco (solo la primera vez) |
| `contexto [--n 8]` | Últimas sesiones y lecciones |
| `buscar "<tema>" [--n 5] [--tipo leccion]` | Busca en la memoria |
| `ver <id>` | Muestra una entrada completa |
| `guardar --tema T --texto "..." [--tipo nota\|leccion\|procedimiento\|dato] [--tags a,b]` | Guarda un aprendizaje |
| `bitacora --texto "..."` | Registra lo hecho en la sesión |
| `ruta [archivos\|memoria\|registros\|respaldos\|base]` | Ruta de una carpeta (archivos = carpeta del día) |
| `respaldo` | Copia skills, SOUL.md, config.yaml y memorias al disco D (sin claves, guarda los últimos 14) |
| `stats` | Estado de la memoria y espacio libre |

Para textos largos o con comillas usa `--texto -` y pásalo por stdin.

## Ejemplos

```
superhermes.py guardar --tipo leccion --tema config --texto "Si quito :free del modelo para probar el validador, registrarlo en bitácora antes; si no, la siguiente sesión no sabe que fue una prueba."
superhermes.py buscar "faster whisper av"
superhermes.py bitacora --texto "Walter pidió revisar dominios. Listé 12, 2 vencen en noviembre. Reporte en archivos/2026-10-16/dominios.md"
```