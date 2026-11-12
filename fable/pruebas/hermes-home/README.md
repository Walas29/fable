# HERMES_HOME de prueba (A6) — habilita el Nivel 1 de la Constitución

> **Estado 12 nov 2026: PARCIAL, en pausa.** Al ejecutar `hermes status` con este home, Hermes
> "prepara dependencias para este data root": crea un runtime Python propio en `installs/…/pm-runtime`
> (instalación de paquetes, minutos) y durante ese arranque escribió en producción
> `~/.hermes/tools/facts.json` (caché de herramientas) y archivos `.pyc` de su Python empaquetado.
> Nada de configuración cambió, pero toca `~/.hermes`: se detuvo la prueba.
> **Solución implementada (12 nov, noche):** `../hermes-sandbox.sh` v2 (bubblewrap + unshare + scope de
> systemd): producción invisible e inmutable, runtime en solo lectura, red aislada con relay opcional a
> Ollama, sin escritorio, límites de recursos. **78/78 pruebas** en `../test_sandbox.sh`
> (`../resultados/`). Ejecutar `hermes` dentro sigue siendo **Nivel 2** (OK de Walter):
> `docs/plan-validacion-A6.md`. Diseño y riesgos: `docs/aislamiento-hermes.md`.
> **`probar.sh` queda obsoleto** (ejecutaba `hermes` fuera del sandbox): se conserva solo como
> registro de lo que falló; no ejecutarlo.

Carpeta aislada para probar cambios de Hermes **sin tocar `~/.hermes`**. Hermes toma todas sus rutas de `HERMES_HOME`; lo único compartido por usuario es el directorio de locks del gateway (`$XDG_STATE_HOME/hermes/gateway-locks`), que se aísla con `HERMES_GATEWAY_LOCK_DIR`.

## Qué contiene
- `config.yaml`: modelo local (Ollama `qwen3.5:4b`), sin Telegram, navegador sin ventana. Versionado.
- `.env`: puerto **8643** (producción usa 8642), clave de prueba, `OPENAI_API_KEY=ollama` para el proveedor `custom`. **Gitignored**; si falta, recrearlo con esas cuatro líneas.
- `locks/`, `logs/`, `state/`, `sessions/`, `cache/`: los crea Hermes al usarlo (gitignored).

## Cómo se usa (siempre con las tres variables)
```bash
export HERMES_HOME=/home/walas/fable/fable/pruebas/hermes-home
export HERMES_GATEWAY_LOCK_DIR=$HERMES_HOME/locks
export HERMES_SKIP_UPDATE_CHECK=1
hermes status                      # lectura: debe mostrar qwen3.5:4b / custom y gateway no corriendo
hermes chat -Q --oneshot --query-file pregunta.txt   # una consulta al modelo local (carga ~3,3 GB de RAM)
```
`bash probar.sh` hace la comprobación de aislamiento: ejecuta `hermes status` con las variables y verifica que **ningún archivo de `~/.hermes` cambió** durante la prueba.

## Límites
- No arrancar aquí el gateway (`hermes gateway run`) mientras la RAM disponible sea < 3 GB: suma ~350 MB y puede lanzar un navegador. Si se arranca, usar `API_SERVER_PORT=8643` y las tres variables; parar con `hermes gateway stop` en el mismo entorno.
- Nunca copiar aquí `~/.hermes/.env`, `auth.json`, `vault/` ni `config.yaml` de producción.
- Lo que se valide aquí se propone después para producción en `propuestas/` (Nivel 3).
