# Plan: integrar Edge TTS en Jarvis

**Fecha:** 3 de noviembre de 2026 · **Estado:** investigación terminada, **nada implementado**
**Restricciones respetadas:** no toqué cron jobs ni configuración de modelos. Solo lectura.

---

## 1. Resumen

Edge TTS encaja casi sin fricción y el motivo principal no es la voz: es la **memoria**.
Medí que Kokoro cuesta **~790 MB** en el proceso de Jarvis. Edge TTS los libera, porque la
síntesis pasa a ser una llamada de red.

El único riesgo técnico que esperaba —que Edge TTS devuelve MP3 y Jarvis espera WAV— **no
existe**: comprobé que `soundfile` en este equipo decodifica MP3 sin ayuda externa.

---

## 2. Cómo funciona el audio de Jarvis hoy

TTS se usa en **un solo sitio**, y de ahí cuelga todo lo demás:

| Línea | Función | Qué hace |
|---|---|---|
| 84 | `sintetizar(texto)` | `tts.synthesize(texto, voice_id=VOZ, output_format="wav")` → `sf.read()` → `(audio, sr)` |
| 90 | `hablar(texto)` | usa `sintetizar`, reproduce por `sounddevice` (voz del PC) |
| 144 | `nota_de_voz(chat, …)` | usa `sintetizar`, convierte a OGG/Opus y lo manda a Telegram |
| ~258 | `main()` | `tts = KokoroTTSBackend(device="cpu")` |

Como `hablar()` y `nota_de_voz()` pasan ambos por `sintetizar()`, **cambiar el backend no los
toca**. Ese es el punto de entrada único, igual que `responder()` lo fue para Hermes.

**El contrato que hay que cumplir** (`openjarvis/speech/tts.py`):

```python
class TTSBackend(ABC):
    def synthesize(self, text, *, voice_id="", speed=1.0, output_format="mp3") -> TTSResult
    def available_voices(self) -> List[str]
    def health(self) -> bool
```
`TTSResult(audio: bytes, format, duration_seconds, voice_id, sample_rate, metadata)`.

Hay una plantilla casi exacta: **`openjarvis/speech/openai_tts.py`, 85 líneas** — un backend
de nube que hace HTTP, recibe bytes y los envuelve en `TTSResult`. Edge TTS es el mismo patrón.

---

## 3. Por qué vale la pena: la medición

Medí el coste real de Kokoro arrancando un Python limpio y cargando por capas:

| Capa | RSS acumulado | Incremento |
|---|---|---|
| Python + stdlib | 11,3 MB | — |
| + numpy / soundfile | 31,5 MB | +20,2 |
| + `import torch` | 219,0 MB | **+187,5** |
| + clase `KokoroTTSBackend` | 278,3 MB | +59,3 |
| + **modelo cargado y una síntesis** | **1044,8 MB** | **+766,5** |
| Pico del proceso | 1287,4 MB | |

Y el escenario con Edge TTS (solo Whisper, sin Kokoro):

| Configuración | RSS |
|---|---|
| Whisper `base` int8 cargado, **torch NO importado** | **250,3 MB** |
| Lo mismo + Kokoro | 1044,8 MB |
| **Ahorro** | **≈ 790 MB** |

Dos detalles que confirman que el ahorro es real:

- **`faster_whisper` no usa torch**, usa CTranslate2. Lo verifiqué: tras cargar Whisper,
  `torch` no está en `sys.modules`.
- **En el flujo de Jarvis, el único módulo que importa torch es `kokoro_tts.py`.** (Otros
  módulos de OpenJarvis lo importan —`embedding_store`, `retriever`, `learning`, `mining`—
  pero ninguno entra en `jarvis_voz.py`.) Al quitar Kokoro, torch desaparece del proceso.

Un matiz para no exagerar: el proceso vivo de Jarvis marca 663 MB, menos que los 1044 MB que
medí. Es porque llevaba rato y el sistema le reclamó páginas a swap — de hecho zram tiene
1,7 GB ocupados. Los 1044 MB son la **demanda en el pico**, cuando de verdad sintetiza. Dicho
de otro modo: Kokoro es muy probablemente una de las razones por las que este equipo paginea.

---

## 4. Por qué no rompe el puente con Hermes

El puente es `responder()` → `hermes_cliente.preguntar()` → texto. El TTS actúa **después**,
sobre ese texto ya producido. No comparten nada excepto el `LOCK`.

Sobre el `LOCK`: hoy protege STT, TTS y el modelo local porque compiten por RAM. Con Edge TTS
la síntesis deja de ser un problema de memoria, pero `hablar()` sigue reproduciendo por
`sounddevice` y dos reproducciones simultáneas se solaparían. **Propongo dejar el `LOCK`
alrededor de la reproducción** y no tocar nada más de la concurrencia. Riesgo cero para el puente.

---

## 5. Lo que verifiqué en este equipo

| Comprobación | Resultado |
|---|---|
| ¿OpenJarvis trae backend de Edge TTS? | **No.** Trae cartesia, deepgram, elevenlabs, kokoro, openai_tts |
| ¿`edge-tts` instalado? | **No**, en ninguno de los dos venv |
| ¿`soundfile` lee MP3? | **Sí.** libsndfile 1.2.2 → `MPEG-1/2 Audio`. Probado generando un MP3 real de 24 kHz con PyAV y leyéndolo con `sf.read()`: 12.000 muestras float32 correctas |
| ¿Endpoint de Edge alcanzable? | **Sí.** `speech.platform.bing.com` responde en 0,28 s (HTTP 400 a un GET pelado: es un endpoint WebSocket, se espera). Internet OK |
| ¿Versión en PyPI? | **edge-tts 7.3.1**, publicada el 13 oct 2026 (mantenida) |
| ¿Dependencias nuevas? | `aiohttp` ✓ (3.14.3), `certifi` ✓, `typing-extensions` ✓ — **solo falta `tabulate`** (puro Python, lo usa el CLI `--list-voices`) |
| ¿Cómo se instala? | El venv lo gestiona **uv 0.13.6 y no tiene `pip`**. Hay que usar `uv pip install --python <venv>/bin/python edge-tts` |
| Modelo Kokoro en disco | 313 MB (`kokoro-v1_0.pth`) |

**Lo que NO verifiqué**, y lo digo claro:

- **La lista real de voces.** No instalé la librería. Por lo que sé existen
  `es-CO-SalomeNeural` y `es-CO-GonzaloNeural` (colombianas), `es-MX-DaliaNeural`,
  `es-ES-ElviraNeural`. **Hay que confirmarlo con `edge-tts --list-voices`** antes de elegir.
  Siendo tú colombiano, `es-CO-Salome` es la candidata natural para sustituir a `ef_dora`.
- **La latencia real.** Sin la librería no puedo medirla. Espero 0,3–1,5 s por frase, pero es
  una estimación, no un dato.

---

## 6. Diseño propuesto

### 6.1 Un backend nuevo, fuera del paquete

Archivo nuevo: **`~/.openjarvis/voz_edge.py`**, junto a `hermes_cliente.py`.

Va fuera del paquete de OpenJarvis por la misma razón que `hermes_cliente.py`: sobrevive a un
`jarvis self-update`. (La alternativa "correcta" sería
`openjarvis/speech/edge_tts.py` con `@TTSRegistry.register("edge_tts")`, que es el camino si
algún día lo contribuyes al proyecto original.)

> ⚠️ **Trampa de nombres, importante.** El archivo **no puede llamarse `edge_tts.py`**.
> `~/.openjarvis/` es `sys.path[0]` cuando se ejecuta `jarvis_voz.py`, así que un
> `edge_tts.py` ahí **taparía la librería instalada** y el backend no podría importarla.
> De ahí el nombre `voz_edge.py`.

Implementa el contrato `TTSBackend`. La librería `edge-tts` es asíncrona (aiohttp +
WebSocket), así que el backend envuelve la llamada con `asyncio.run()` en cada síntesis —
sencillo y seguro desde los dos hilos que hay (el principal y el de Telegram).

### 6.2 Kokoro queda como respaldo perezoso

Mismo patrón que ya usamos para Hermes: Edge TTS primero, Kokoro si falla.

La clave para que el ahorro de memoria sea real: **no instanciar Kokoro al arrancar**, y
construirlo solo si Edge falla. Detalle a favor: `kokoro_tts.py` hace `import torch` *dentro*
de `_ensure_model()`, no al importar el módulo — por eso importar la clase cuesta ~59 MB y el
golpe de ~766 MB solo llega en la primera síntesis. Así que en operación normal el coste de
tener el respaldo disponible es pequeño, y los 790 MB se ahorran de verdad.

Con esto **no pierdes la voz sin internet**: si Microsoft no responde, Kokoro entra, suena
como hoy, y Jarvis te lo dice por consola.

### 6.3 Cambios mínimos en `jarvis_voz.py`

| Línea | Cambio |
|---|---|
| 84, en `sintetizar()` | `output_format="wav"` → `"mp3"` |
| ~258, en `main()` | `KokoroTTSBackend(device="cpu")` → el backend nuevo con respaldo |
| `hablar()`, `nota_de_voz()` | **sin cambios** |
| `limpiar()` | **sin cambios** — ya quita markdown y emojis y corta a 600 caracteres |

### 6.4 Opcional: caché de audio

Las frases fijas se repiten ("Sistemas en línea…", "Disculpe, Walter, tuve un error…").
Una caché en `~/.openjarvis/audio_cache/` indexada por `sha256(voz + texto)` evitaría la ida y
vuelta en esos casos. No es necesaria para la primera versión; la dejo como mejora.

---

## 7. Riesgos

| Riesgo | Gravedad | Mitigación |
|---|---|---|
| **El endpoint de Edge TTS no es oficial.** Microsoft puede cambiarlo o bloquearlo; `edge-tts` se rompe de vez en cuando y devuelve 403 | Media | Es la razón principal para **conservar Kokoro como respaldo** |
| **La voz del PC pasa a depender de internet** (hoy funciona sin red) | Media | El respaldo perezoso lo cubre |
| **Tu texto sale del equipo** hacia Microsoft | Baja–media | No es categoría nueva: las respuestas de Hermes ya van a OpenRouter. Pero ahora lo *hablado* lo ve un tercero más. Decisión tuya |
| Sin API key ⇒ sin garantías ni SLA; puede haber límites de uso | Baja | Respaldo + caché |
| Latencia desconocida | Baja | Medirla en el paso 4 antes de cambiar `jarvis_voz.py` |
| Nombre `edge_tts.py` taparía la librería | Alta si se comete | Ya resuelto: el archivo se llama `voz_edge.py` |
| Instalar en el venv de `uv` podría mover versiones de otros paquetes | Baja | `aiohttp`, `certifi` y `typing-extensions` ya están; solo entra `tabulate`. Verificar con un `uv pip list` antes y después |

---

## 8. Plan paso a paso

0. **Respaldo** de `jarvis_voz.py` en `~/respaldos-integracion-2026-11-03/`.
1. **Instalar** en el venv que usa Jarvis:
   `uv pip install --python /home/walas/.openjarvis/src/.venv/bin/python edge-tts`
   y comparar `uv pip list` antes/después para confirmar que solo entra `edge-tts` + `tabulate`.
2. **Elegir la voz de verdad:** `edge-tts --list-voices | grep -i "^es-"`, escuchar dos o tres
   candidatas colombianas y que elijas tú.
3. **Crear `~/.openjarvis/voz_edge.py`** implementando `TTSBackend`, con `openai_tts.py` como
   referencia.
4. **Probar el backend aislado**, antes de tocar Jarvis: sintetizar una frase, medir latencia,
   medir RSS del proceso y confirmar que `sf.read()` lee el MP3 que devuelve.
5. **Dos cambios en `jarvis_voz.py`**: `output_format="mp3"` y el backend nuevo con Kokoro
   perezoso.
6. **Probar los cinco caminos:** voz del PC, nota de voz por Telegram, texto por Telegram,
   Edge TTS simulado caído → Kokoro, y sin internet.
7. **Medir RAM** antes y después, para confirmar los ~790 MB.
8. **Reiniciar Jarvis** y comprobar que el puente con Hermes sigue intacto (una pregunta por
   Telegram y revisar la sesión `jarvis-telegram-…` en `state.db`).

Pasos 1 a 5 son unos 30–40 minutos. El 6 depende de tus pruebas.

---

## 9. Lo que necesito de ti para empezar

1. **Luz verde para instalar `edge-tts`** en el venv de Jarvis (es la única instalación).
2. **La voz**, una vez veas la lista real del paso 2.
3. **Confirmación de que te parece bien** que el texto hablado pase por Microsoft.

---

# ANEXO — Implementación realizada (3 nov 2026, 18:10–18:20)

Aprobada la voz **es-CO-SalomeNeural**. `edge-tts 7.3.1` instalado (131 → 133 paquetes; solo entró `tabulate`).

## Qué quedó

| Archivo | Cambio |
|---|---|
| `~/.openjarvis/voz_edge.py` | **nuevo**: `EdgeConRespaldo(TTSBackend)`; Edge TTS primero, Kokoro perezoso |
| `~/.openjarvis/jarvis_voz.py` | importa `voz_edge`; `main()` usa `EdgeConRespaldo(respaldo=_kokoro)`; `_kokoro()` nuevo; se quitó el import de Kokoro del encabezado |
| Respaldo previo | `~/respaldos-integracion-2026-11-03/jarvis_voz.py.antes-edge` |

**Mejora sobre el plan:** `sintetizar()`, `hablar()` y `nota_de_voz()` quedaron **sin ningún cambio**. `sintetizar()` hace `sf.read()` sobre los bytes y soundfile lee MP3 (Edge) y WAV (Kokoro), así que no hizo falta cambiar `output_format`.

**Protecciones del backend:** tope de conexión 8 s, de recepción 20 s y total 30 s; tras un fallo, Edge se salta durante 60 s para no esperar el timeout en cada frase.

## Pruebas que pasaron

Backend aislado (respaldo simulado, para no cargar 1 GB con la RAM justa): Edge funciona sin construir Kokoro; al fallar entra el respaldo una sola vez; el enfriamiento evita reintentos (0,000 s); un Edge colgado se corta al tope; sin respaldo da un error claro.

Código real de `jarvis_voz.py`: `sintetizar()` 1,34 s → 6,0 s de audio a 24 kHz, origen `edge`; nota de voz OGG/Opus 23 KB que se relee bien; `hablar()` reproducido por los altavoces; `responder()` sigue devolviendo origen `hermes`. Kokoro **no se construyó** en ningún momento.

## CORRECCIÓN al plan: torch NO desaparece

El plan decía que al quitar Kokoro torch saldría del proceso. **Falso.** `from openjarvis import Jarvis` lo importa por la cadena
`system/core.py:19` → `tools/__init__.py:21` → `tools/retrieval.py:10` → `tools/storage/__init__.py:20` → `colbert_backend.py:18: import torch`.
Mi medición de "Whisper solo, sin torch" era cierta para Whisper aislado, pero no para el proceso completo de Jarvis.

Ahorro real corregido:

| | RSS |
|---|---|
| Medido con Kokoro cargado (síntesis hecha) | ≈ 1045 MB |
| `jarvis_voz` importado + Edge, sin Kokoro (medido) | **≈ 310 MB** |
| **Ahorro** | **≈ 730 MB** — viene del *modelo* (+766 MB), no de torch (+187 MB, que se sigue pagando) |

Arreglar lo de torch exigiría editar `colbert_backend.py` dentro de `src/` de OpenJarvis; no lo hice y se perdería en un `jarvis self-update`.

## Pendiente

- **El proceso de Jarvis en marcha sigue con el código anterior** (Kokoro). Hay que reiniciarlo para estrenar la voz nueva y medir la RAM real.
- La prueba con **internet caído de verdad** no se hizo (solo simulada); tampoco el arranque con Kokoro real como respaldo, por la RAM libre (~1,4 GB).
