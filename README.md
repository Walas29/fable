# FABLE 5.1 — cerebro central del ecosistema Jarvis + Hermes

Carpeta de trabajo autorizada del proyecto (12 nov 2026). Todo lo que hay aquí se puede versionar, probar y revertir con git. **Nada de aquí toca producción** (`~/.openjarvis`, `~/.hermes`) sin aprobación de Walter.

## Qué es FABLE

No es un modelo: es la **identidad + memoria + reglas** que cualquier motor de IA carga al arrancar. Ver `CONSTITUCION.md` (texto rector, intocable) y `ANEXO-aclaraciones.md` (cómo se interpreta frente a la realidad del equipo).

## Cómo carga FABLE cada motor

| Motor | Cuándo | Cómo lee FABLE |
|---|---|---|
| Claude Code (Fable 5.1 / Opus / Sonnet) | Cuando Walter trabaja en esta carpeta | Lee `fable/memoria/identidad.md` y `core.md` al inicio; memoria de Claude en `~/.claude/projects/-home-walas-fable/memory/` |
| Hermes (nemotron `:free`, Gemini, Groq) | Ejecución autónoma con internet | Pendiente de autorización (B2): inyectar `identidad.md` + `core.md` en `~/.hermes/SOUL.md` |
| Ollama local (`qwen3.5:4b`) | Sin internet, modo degradado | Pendiente (fase 2): `fable/router/` le pasa `identidad.md` como system prompt |

## Mapa de la carpeta

```
CONSTITUCION.md          Texto rector íntegro (no se edita; propuestas solo en comentarios marcados)
ANEXO-aclaraciones.md    Contradicciones, límites reales y lectura operativa de cada regla
fable/
  memoria/               Capas de §5: identidad, core, proyectos/, episodica/, semantica/, agentes/, evolucion/
  salud/                 Chequeo de salud del sistema (solo informa)           [fase 1]
  router/                Abstracción de modelos con caída en cascada          [fase 1-2]
  pruebas/               HERMES_HOME alterno para probar sin tocar producción [fase 1]
jarvis/                  COPIA del código propio de Jarvis (el original sigue en ~/.openjarvis)
hermes/                  COPIA de scripts, SOUL.md y skill superhermes (original en ~/.hermes)
sistema/                 COPIA de unidades systemd, autostart y crontab
docs/                    MANDATO.md, informe de auditoría, decisiones, historico/
respaldos/               Script de copia fechada a /mnt/Datos/SuperHermes/respaldos/fable/
scripts/                 Utilidades (p. ej. preparar-permisos.sh: muestra, no ejecuta)
```

## Reglas de esta carpeta

1. Copiar, nunca mover. Los originales en `~/.openjarvis` y `~/.hermes` son la producción.
2. Ningún secreto entra al repo (`.gitignore`). Las claves siguen en sus `.env` de origen.
3. Cada cambio importante: commit con mensaje claro + línea en `fable/memoria/evolucion/CHANGELOG.md`.
4. Antes de proponer algo a producción: respaldo, instrucción exacta de instalación y de rollback.

## Estado

Fase 1 cerrada (12 nov 2026): sandbox de Hermes probado (78/78), proveedores verificados, router objetivo. Índice: `docs/` (informe, propuestas, aislamiento, plan-validacion-A6, auditoria-seguridad, proveedores-modelos, arquitectura-router).
