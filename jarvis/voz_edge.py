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
