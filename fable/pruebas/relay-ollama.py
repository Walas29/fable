#!/usr/bin/env python3
"""Relay Ollama ↔ sandbox por socket unix (solo biblioteca estándar).

El sandbox de Hermes corre con su propio namespace de red (solo loopback): no puede llegar
al host, ni al gateway de producción (127.0.0.1:8642) ni a internet. Para usar Ollama
(127.0.0.1:11434 del host) sin abrir la red, se tiende un túnel por un socket unix, que
sí cruza namespaces porque vive en el sistema de archivos:

  host:     relay-ollama.py host    --sock RUTA.sock   (escucha unix → conecta 127.0.0.1:11434)
  sandbox:  relay-ollama.py sandbox --sock RUTA.sock   (escucha 127.0.0.1:11434 en SU loopback → unix)

Solo se reenvía al destino fijo de Ollama: no es un proxy genérico. Sin autenticación: el
socket vive en el HERMES_HOME de prueba (permisos del usuario).
"""
from __future__ import annotations

import argparse
import os
import signal
import socket
import sys
import threading

OLLAMA = ("127.0.0.1", 11434)


def bombear(a: socket.socket, b: socket.socket) -> None:
    try:
        while True:
            datos = a.recv(65536)
            if not datos:
                break
            b.sendall(datos)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()


def atender(cliente: socket.socket, abrir_destino) -> None:
    try:
        destino = abrir_destino()
    except OSError as e:
        print(f"relay: destino no disponible ({e})", file=sys.stderr)
        cliente.close()
        return
    threading.Thread(target=bombear, args=(cliente, destino), daemon=True).start()
    threading.Thread(target=bombear, args=(destino, cliente), daemon=True).start()


def servir(escucha: socket.socket, abrir_destino) -> None:
    escucha.listen(16)
    while True:
        try:
            c, _ = escucha.accept()
        except OSError:
            return
        atender(c, abrir_destino)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modo", choices=["host", "sandbox"])
    ap.add_argument("--sock", required=True)
    ap.add_argument("--listen", default=f"{OLLAMA[0]}:{OLLAMA[1]}", help="solo en modo sandbox")
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    if a.modo == "host":
        try:
            os.unlink(a.sock)
        except FileNotFoundError:
            pass
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.bind(a.sock)
        os.chmod(a.sock, 0o600)

        def destino():
            d = socket.create_connection(OLLAMA, timeout=5)
            d.settimeout(None)
            return d
        print(f"relay host: {a.sock} → {OLLAMA[0]}:{OLLAMA[1]}", file=sys.stderr, flush=True)
        servir(s, destino)
    else:
        host, puerto = a.listen.rsplit(":", 1)
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, int(puerto)))

        def destino():
            d = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            d.connect(a.sock)
            return d
        print(f"relay sandbox: {a.listen} → {a.sock}", file=sys.stderr, flush=True)
        servir(s, destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
