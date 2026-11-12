# B1 — Permisos de skills y memorias de Hermes

Fecha: 12 nov 2026 · Análisis y preparación: Claude Code (Opus) · Estado: **CORREGIDO, PENDIENTE DE REVISIÓN Y AUTORIZACIÓN**.
Nada se ha aplicado a producción. Script: `propuestas/B1/permisos-b1.sh`.

## 1. Hecho comprobado

| Dato | Valor medido (12 nov 2026) |
|---|---|
| Elementos con escritura para todos (`o+w`) bajo `~/.hermes/skills` | **770** (284 directorios + 486 archivos) |
| Idem en `~/.hermes/memories` | 1 (`USER.md`) |
| De los 487 archivos afectados, cuántos tienen bit de ejecución | **487 (todos)** |
| Enlaces simbólicos dentro de skills/memories | 0 |
| Modo de la cadena de padres | `/home/walas` **750** · `~/.hermes` **700** · `skills` **700** · `memories` **700** |
| Cuentas humanas en el equipo | 1 (`walas`, uid 1000) |
| `umask` de la sesión | 0002 |

Origen del 777: las skills que vinieron en el paquete de Hermes (fechadas 2026-09-14, extraídas el 12 oct) ya traían `drwxrwxrwx`; el respaldo `~/.hermes/skills-bak-20261030-171945.tar.gz` **conserva esos modos**. Las skills creadas en este equipo (`superhermes`, `config-validator`, `entrar-a-worbit-broker`, `web`, `autodiagnostico-ciclico`) son 775/664, resultado del `umask 0002`.

## 2. Severidad real — corrección de un error de mis informes anteriores

En el informe de la mañana y en `auditoria-seguridad.md` clasifiqué esto como **Alto**, con el argumento de que "cualquier proceso del equipo puede inyectar instrucciones". **Era incorrecto.** Con `/home/walas` en 750 y `~/.hermes` en 700, **ningún usuario distinto de `walas` puede atravesar la ruta**, así que los bits `o+w` de dentro no son alcanzables. Y para los procesos que corren *como* `walas`, el bit `o+w` no añade nada: ya son el dueño.

**Severidad corregida: BAJA (latente).** Lo que justifica corregirlo de todos modos:
1. **Regresión fácil:** restaurar `skills-bak-*.tar.gz` o un `chmod` accidental en el padre convierte 770 elementos en escribibles por todos de golpe.
2. **Intención del propio Hermes:** `tools/skills_guard.py` clasifica `chmod 777` como `insecure_perms`, y `tools/skills_sync.py` fija `S_IRWXU` (0700) en los directorios que sincroniza. Corregir alinea con el upstream.
3. **Higiene y defensa en profundidad**, en un agente que tiene `computer_use` y una bóveda con acceso a una cuenta de dinero real.

## 3. Decisión técnica: qué permisos se fijan y por qué

Objetivo: `u=rwX, go=` en todo `~/.hermes/skills` y `~/.hermes/memories`.
- Directorios → **700**
- Archivos sin bit de ejecución → **600**
- Archivos que ya eran ejecutables → **700** (la `X` mayúscula conserva el bit)

Decisiones y su motivo:
- **Se conserva el bit de ejecución** en los 487 archivos que lo tienen, aunque muchos sean `.md` o `.jpg` y no lo necesiten. Quitarlo no aporta seguridad (sin `w`, un `x` sobrante no permite inyectar nada) y sí arriesga romper alguna skill cuyo `SKILL.md` invoque `./script.sh`. Mínimo privilegio real sin riesgo funcional.
- **Se quita también `o+r`** (lectura para otros): coherente con los padres en 700; no afecta a Hermes, que corre como `walas`.
- **Se quita `g+w`**: el grupo `walas` solo contiene a `walas`, así que no cambia nada funcional, pero deja los modos normalizados.
- **Nunca se tocan enlaces simbólicos**: `chmod` sigue el enlace. `~/.hermes/roadmap.md` y `test-10dias.md` apuntan a `/mnt/Datos` (NTFS, sin permisos POSIX); su `lrwxrwxrwx` es normal e inmutable. Mis herramientas anteriores los contaban como hallazgo: **falso positivo corregido**.
- **Se incluyen las skills 775** (las creadas aquí) para dejar el árbol homogéneo. `config-validator/validate.py`, que el hook `on_session_start` invoca **por ruta directa**, queda en 700: sigue siendo ejecutable por su dueño. Verificado en la prueba (PERM05).

## 4. Script y su uso

```bash
bash ~/fable/propuestas/B1/permisos-b1.sh --analizar      # solo lectura, informe del estado actual
FABLE_B1_OK=1 bash ~/fable/propuestas/B1/permisos-b1.sh --aplicar
bash ~/fable/propuestas/B1/permisos-b1.sh --verificar
bash ~/fable/propuestas/B1/permisos-b1.sh --revertir ~/.claude/backups/permisos-hermes-<fecha>.txt
```

- `--aplicar` **se niega sin `FABLE_B1_OK=1`** (código 2): la autorización es de Walter, no técnica.
- Antes de cambiar nada guarda un snapshot `modo ruta` de los 771 elementos en `~/.claude/backups/` **y** copia en `~/fable/respaldos/B1/`. Si el snapshot sale vacío, aborta.
- `--revertir` restaura modo a modo desde el snapshot, omitiendo enlaces y rutas que ya no existen.
- Respeta `HERMES_HOME`, así que se puede probar contra cualquier árbol.

## 5. Prueba ejecutada (12 nov 2026, en `~/fable`, sin tocar producción)

Árbol de prueba que replica el patrón real (bundle 777, locales 775/664, hook ejecutable, un enlace a `/mnt/Datos`):

| Paso | Resultado |
|---|---|
| `--analizar` | detecta 12 elementos o+w y muestra la cadena de padres |
| `--aplicar` **sin** autorización | se niega, código de salida **2** |
| `--aplicar` con `FABLE_B1_OK=1` | snapshot de 19 elementos + copia; aplica; **verificación 7/7 OK** |
| Estado final | directorios 700, `SKILL.md` no ejecutables 600, scripts 700, enlace intacto, **0 elementos o+w** |
| `--revertir <snapshot>` | restaura 19 elementos; estado **idéntico al inicial** (777/775/664 incluidos) |

Comprobaciones de `--verificar`: PERM01 sin `o+w` · PERM02 sin `o+r` · PERM03 el dueño conserva lectura · PERM04 los `.sh` conservan `x` · PERM05 el hook `config-validator` sigue ejecutable · PERM06 una skill se lee bien · PERM07 los enlaces a SuperHermes intactos.

## 6. Riesgos de aplicarlo en producción

| # | Riesgo | Probabilidad | Mitigación |
|---|---|---|---|
| 1 | Una skill invoca un archivo que hoy es ejecutable por `o+x` y pasa a solo `u+x` | Muy baja: Hermes corre como el dueño | PERM04/PERM05; rollback inmediato |
| 2 | Hermes escribe en `skills/` durante el `chmod` (el curator está activo) | Baja | Aplicar con Hermes ocioso; `chmod` no corrompe contenido; el snapshot permite volver atrás |
| 3 | Una actualización de Hermes reinstala el bundle con 777 | Media (a futuro) | `fable/salud/chequeo.py` lo detecta y avisa; se vuelve a aplicar B1 |
| 4 | El snapshot se pierde | Baja | Dos copias (`~/.claude/backups/` y `~/fable/respaldos/B1/`) |
| 5 | Confusión con `SOUL.md`, `.env`, `vault` | Nula | El script solo toca `skills/` y `memories/`; el resto ya está en 600/700 |

Tiempo estimado de aplicación: segundos (771 elementos). Reversible al 100 % con el snapshot.

## 7. Qué falta
1. **Revisión** del script y de este análisis (según la tabla de Walter, ese paso es de FABLE 5.1).
2. **Autorización** de Walter (`FABLE_B1_OK=1`).
3. **Verificación** posterior con `--verificar` y `fable/salud/chequeo.py` (debe pasar de 771 a 0 y dejar de avisar).
