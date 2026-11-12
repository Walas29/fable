#!/usr/bin/env python3
"""TTS Hermes Local - Usa espeak-ng (offline, sin red)"""
import subprocess
import hashlib
from pathlib import Path

OUTPUT_DIR = Path("/home/walas/.hermes/cache/tts")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Voces espeak-ng para español
# espeak-ng --voices=es  -> lista voces
# es-la = latinoamerica, es-mx = mexico, etc.
VOICE = "es-la"  # español latinoamericano (mas neutro)

def tts_local(text: str, filename: str = None) -> str:
    """Genera audio TTS local con espeak-ng"""
    if filename is None:
        h = hashlib.md5(text.encode()).hexdigest()[:8]
        filename = f"tts_{h}.wav"
    
    output_path = OUTPUT_DIR / filename
    
    try:
        # espeak-ng: -v voz, -s velocidad (words/min), -a amplitud, -w archivo salida
        subprocess.run([
            "espeak-ng",
            "-v", VOICE,
            "-s", "160",      # velocidad normal
            "-a", "100",      # volumen max
            "-p", "50",       # tono medio
            "-w", str(output_path),
            text
        ], check=True, capture_output=True)
        return str(output_path)
    except subprocess.CalledProcessError as e:
        print(f"TTS Error: {e.stderr.decode()}", file=sys.stderr)
        return ""

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: python3 tts_hermes_local.py \"texto a convertir\"")
        sys.exit(1)
    
    texto = " ".join(sys.argv[1:])
    ruta = tts_local(texto)
    if ruta:
        print(f"Audio generado: {ruta}")
    else:
        print("Error generando audio")
        sys.exit(1)