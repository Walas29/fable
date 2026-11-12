# Proyecto FABLE — independencia Jarvis-Hermes

**Objetivo:** cerebro central persistente (identidad + memoria + reglas en `/home/walas/fable/`) que dirija a Hermes y Jarvis con costo cero, local-first y sin depender de ningún modelo.

**Decide:** Walter (Nivel 3). **Ejecuta:** Claude Code como arquitecto (Nivel 0–1 en esta carpeta).

## Estado 2026-11-12
- Auditoría completa en solo lectura: hecha (`docs/informe-auditoria-fable-2026-11-12.md`, `docs/plan-fase-0.md`).
- Entorno autorizado creado: `/home/walas/fable/`, rama `fase-0-cimiento`.
- Constitución guardada íntegra; hueco de §2 marcado con propuesta.
- Código propio copiado (no movido) a `jarvis/`, `hermes/`, `sistema/`.
- Memoria por capas creada y poblada.

## Estado 2026-11-12 (tarde) — fase 1 hecha
- A4 salud, A5 router (8 pruebas), A7 respaldo a disco D, A9 permisos, A10 proveedores verificados: ✅.
- A6 home de prueba: en pausa (Hermes instala runtime y toca una caché de producción al arrancar) → Nivel 2.
- Propuestas B1–B9 listas en `docs/propuestas-produccion.md`; nada instalado.

## Estado 2026-11-12 (noche)
- Aislamiento de Hermes diseñado con bubblewrap (`fable/pruebas/hermes-sandbox.sh`, `docs/aislamiento-hermes.md`); demo verificada; ejecución real = Nivel 2 pendiente.
- Proveedores cerrados con fuentes oficiales; quedan 3 ajustes de cuenta de Walter.

## Siguiente paso
Walter decide: (a) prueba de Nivel 2 del sandbox (~15 min, 6 hipótesis), (b) B1 permisos, (c) B9 Gemini al final. Una por vez, con respaldo y verificación.

## Pendiente de Walter (decisiones C)
C1 definición de costo cero · C2 ampliar RAM a 16 GB · C3 reactivar autonomía de Hermes · C4 alcance de la fase 2 (orquestador) · C5 lista de jerarquía de §2.

## Pendiente de autorización (B)
B1 cerrar permisos 777 · B2 inyectar FABLE en SOUL de Hermes · B3 STT local en Hermes · B4 clave api_server en una sola fuente · B5 reactivar `limpiar-navegadores` y `auditor` · B6 retirar `~/jarvis_voz.py` y venv duplicado · B7 chequeo de salud como cron · B8 arreglar/apagar MCP canva.
