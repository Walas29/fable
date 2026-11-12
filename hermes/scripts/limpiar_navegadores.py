#!/usr/bin/env python3
"""Mata los Chromium huérfanos que deja el navegador de Hermes.

Cuando una sesión de navegador muere mal (falta de memoria, timeout del daemon),
Hermes borra su perfil de trabajo pero el proceso de Chromium sigue vivo comiéndose
la RAM. En el equipo de Walter, con 7,6 GB, dos huérfanos bastaban para que el
siguiente intento fallara también: menos memoria -> otro fallo -> otro huérfano.
El 4 nov 2026 eso dejó la RAM libre en 1.004 MB y hacía fallar hasta la bóveda;
al matarlos subió a 2.920 MB y todo volvió a funcionar a la primera.

La señal de huérfano es inequívoca: su `--user-data-dir` YA NO EXISTE en disco.
Hermes borra ese directorio al cerrar la sesión, así que un proceso que apunta a
un directorio inexistente no puede estar sirviendo a nadie. Un Chromium cuyo
perfil sigue en disco NO se toca, aunque lleve mucho rato: puede estar en uso.

Solo imprime algo si mató alguno, para no llenar el buzón de avisos cada 10 min.

Uso manual:  python3 limpiar_navegadores.py [--dry-run]
"""
import os
import re
import signal
import subprocess
import sys

# El EJECUTABLE del Chromium empaquetado de Hermes. Se compara contra el primer
# argumento, no contra la linea entera: cualquier comando que solo MENCIONE esta ruta
# (un grep, un editor, este mismo script) coincidiria por texto y acabaria muerto.
BINARIO = "/.hermes/tools/chromium-1208/chrome-linux64/chrome"
PERFIL = re.compile(r"--user-data-dir=(\S+)")


def procesos():
    """[(pid, user_data_dir, rss_kb)] de los Chromium de Hermes de este usuario."""
    salida = subprocess.run(
        ["ps", "-u", str(os.getuid()), "-o", "pid=,rss=,args="],
        capture_output=True, text=True, timeout=30).stdout
    encontrados = []
    for linea in salida.splitlines():
        partes = linea.strip().split(None, 2)
        if len(partes) < 3:
            continue
        pid, rss, args = partes
        if str(os.getpid()) == pid:
            continue
        ejecutable = args.split(None, 1)[0]
        if not ejecutable.endswith(BINARIO.split("/")[-1]) or BINARIO not in ejecutable:
            continue
        m = PERFIL.search(args)
        if m:
            encontrados.append((int(pid), m.group(1), int(rss)))
    return encontrados


def main():
    ensayo = "--dry-run" in sys.argv
    muertos, liberado = [], 0
    for pid, perfil, rss in procesos():
        if os.path.isdir(perfil):
            continue                      # perfil vivo: puede estar en uso, no se toca
        muertos.append((pid, perfil, rss))
        liberado += rss
        if not ensayo:
            try:
                os.killpg(os.getpgid(pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass
    if not muertos:
        return                            # nada que contar
    verbo = "Se matarían" if ensayo else "Maté"
    print(f"🧹 {verbo} {len(muertos)} Chromium huérfano(s) de Hermes, "
          f"~{liberado // 1024} MB recuperados.")
    for pid, perfil, rss in muertos:
        print(f"  • pid {pid} ({rss // 1024} MB) — su perfil {perfil} ya no existía")


if __name__ == "__main__":
    main()
