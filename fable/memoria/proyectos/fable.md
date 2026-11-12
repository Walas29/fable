# Proyecto FABLE — independencia Jarvis-Hermes

**Objetivo:** cerebro central persistente (identidad + memoria + reglas en `/home/walas/fable/`) que dirija a Hermes y Jarvis con costo cero, local-first y sin depender de ningún modelo.

**Decide:** Walter (Nivel 3). **Ejecuta:** Claude Code como arquitecto (Nivel 0–1 en esta carpeta).

## Estado 2026-11-12
- Auditoría completa en solo lectura: hecha (`docs/informe-auditoria-fable-2026-11-12.md`, `docs/plan-fase-0.md`).
- Entorno autorizado creado: `/home/walas/fable/`, rama `fase-0-cimiento`.
- Constitución guardada íntegra; hueco de §2 marcado con propuesta.
- Código propio copiado (no movido) a `jarvis/`, `hermes/`, `sistema/`.
- Memoria por capas creada y poblada.

## Siguiente paso
Fase 1 (Nivel 0–1, sin consulta): `fable/salud/chequeo.py`, `fable/router/` prototipo, `fable/pruebas/hermes-home/`, `respaldos/a-disco-d.sh`, `scripts/preparar-permisos.sh`, investigación de alternativas con fuentes oficiales, y preparar B1–B8 con respaldo e instrucciones exactas.

## Pendiente de Walter (decisiones C)
C1 definición de costo cero · C2 ampliar RAM a 16 GB · C3 reactivar autonomía de Hermes · C4 alcance de la fase 2 (orquestador) · C5 lista de jerarquía de §2.

## Pendiente de autorización (B)
B1 cerrar permisos 777 · B2 inyectar FABLE en SOUL de Hermes · B3 STT local en Hermes · B4 clave api_server en una sola fuente · B5 reactivar `limpiar-navegadores` y `auditor` · B6 retirar `~/jarvis_voz.py` y venv duplicado · B7 chequeo de salud como cron · B8 arreglar/apagar MCP canva.
