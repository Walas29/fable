#!/usr/bin/env python3
"""TTS Hermes - Genera audio es-CO-SalomeNeural con edge-tts"""
import sys
import subprocess
import asyncio
import edge_tts
from pathlib import Path

VOICE = "es-CO-SalomeNeural"
OUTPUT_DIR = Path("/home/walas/.hermes/cache/tts")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

async def generate_tts(text: str, output_file: str):
    """Genera audio TTS con voz colombiana SalomeNeural"""
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(output_file)

def tts(text: str, filename: str = None) -> str:
    """Función principal: genera y retorna ruta del audio"""
    if filename is None:
        import hashlib
        h = hashlib.md5(text.encode()).hexdigest()[:8]
        filename = f"tts_{h}.mp3"
    
    output_path = OUTPUT_DIR / filename
    
    try:
        asyncio.run(generate_tts(text, str(output_path)))
        return str(output_path)
    except Exception as e:
        print(f"TTS Error: {e}", file=sys.stderr)
        return ""

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python3 tts_hermes.py \"texto a convertir\"")
        sys.exit(1)
    
    texto = " ".join(sys.argv[1:])
    ruta = tts(texto)
    if ruta:
        print(f"Audio generado: {ruta}")
    else:
        print("Error generando audio")
        sys.exit(1)