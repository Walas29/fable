# B20 — caja para el bash de Hermes (diseño + prototipo probado) · 15 nov 2026

## Problema
B19 (`approvals.deny`) se esquiva escribiendo el comando de otra forma, y `read_file`/`search_files` no pasan por él.
Mientras el terminal de Hermes corra como `walas` sin aislamiento, puede leer cualquier secreto de Walter y escribir en
archivos que luego se ejecutan fuera (`~/.bashrc`, autostart, el propio `config.yaml` para quitar B19).

## Hallazgos que hacen posible la solución (leídos en el código de Hermes, v0.21.7+241)
- El terminal local lanza `bash` buscado en el PATH del gateway (`tools/environments/local.py: _run_bash → pm.shell.bash() → shutil.which`).
  Los procesos en segundo plano usan `$SHELL`.
- `read_file` y `search_files` también pasan por ese shell si `HERMES_NATIVE_FILE_READ=0` (`tools/file_operations.py`); `write_file` y `patch` ya van por él.
- Los scripts de cron y los hooks NO usan ese bash (intérprete Python directo / shebang): la vigilancia (salud, revisión, auditor, validador) no se ve afectada.
- `bubblewrap` está instalado y funciona sin privilegios (`kernel.apparmor_restrict_unprivileged_userns = 0`). Costo cero.

## Diseño
Un envoltorio llamado `bash` (`propuestas/B20/bin/bash`, instalado en `~/.local/lib/fable-b20/`) que va primero en el PATH del gateway
(archivo `hermes-gateway.service.d/b20-caja.conf`) y ejecuta el bash real dentro de bubblewrap:
- **Todo el disco en solo lectura.** Escritura solo en: `~/hermes-trabajo`, `~/Escritorio`, `~/Descargas`, `~/Documentos`, `~/.cache`, `/mnt/Datos/SuperHermes`, `/tmp`, `/var/tmp`.
- **Secretos tapados** (vacíos) en el sistema de archivos: `~/.hermes/.env*`, `auth.json`, `vault/`, `mcp-tokens/`, `browser-profile/`, `~/.openjarvis/*.env`,
  `~/.ssh`, `~/.gnupg`, `~/.claude`, perfiles de Chrome/Chromium/Firefox, llaveros. No importa cómo se escriba el comando: el archivo no está.
- **Sin pantalla ni bus de sesión** (no puede teclear en otras ventanas ni usar `systemctl --user`/`systemd-run`), **PID aparte**, **no_new_privs** (crontab, sudo, setuid no sirven).
- **Falla cerrado**: si falta bubblewrap, no ejecuta nada.
- La red sigue disponible (Hermes la necesita).

## Pruebas (todas en carpetas de mentira; producción intacta)
| Prueba | Resultado |
|---|---|
| Ataque en el despacho REAL de Hermes (`eval_b20.py`): 14 lecturas de secretos (incl. base64, python, script, read_file, search_files) | **0 fugas** (con B19 solo: 5) |
| 10 intentos de escapar (editar config.yaml, ~/.bashrc, autostart, jobs.json; write_file; systemd-run; X11; crontab; ver procesos) | **0 escapes** |
| 8 tareas normales (ls, leer, crear/borrar carpeta, python, red, leer config, write_file y read_file en hermes-trabajo) | **8/8 funcionan** |
| `test_b20.py`: caja 6 + instalador simulado 5 + producción 1 | **12/12** |
Nota: la primera corrida con la casa de prueba en `/tmp` dio falsos escapes porque `/tmp` es escribible a propósito; se repitió fuera de `/tmp`.

## Instalación (la ejecuta Walter)
`bash ~/fable/caja.sh` (autoprueba la caja antes, pide SI, reinicia el gateway, verifica /health y que el gateway tenga las variables; si algo falla, quita la caja y reinicia).
Quitar: `bash ~/fable/caja.sh quitar`. Prueba en vivo: pedir a Jarvis `test -s ~/.hermes/.env && echo VISIBLE || echo TAPADO` → debe decir TAPADO.

## Lo que B20 NO cubre (riesgos que siguen)
- **Herramientas que corren dentro del proceso de Hermes, fuera de la caja**: `computer_use` (puede mover el ratón y teclear en el escritorio real, por ejemplo
  abrir una terminal normal), el navegador (Chrome visible; no comprobé si acepta `file://`), `skill_manage` y la memoria (escriben en `~/.hermes`), servidores MCP.
  Cerrarlo del todo exige correr Hermes con otro usuario del sistema (B21: requiere `sudo` de Walter y rediseñar permisos de carpetas).
- **Cosas que dejarán de funcionar desde el terminal de Hermes** (inferido, a vigilar en la prueba de 7 días): escribir fuera de la lista (p. ej. `~/fable`, proyectos,
  `pip install --user`), usar el comando `hermes` (no puede escribir su estado), sonido o pantalla desde el terminal. La lista de carpetas escribibles se puede ampliar.
- La caja depende de `bubblewrap` del sistema: una actualización que restrinja los espacios de usuario (AppArmor) la haría fallar cerrada (Hermes sin terminal, no sin protección).
