# Fase 3 — FABLE entre Jarvis y Hermes: diseño y primer prototipo

Fecha: 13 nov 2026 · Estado: **prototipo probado en aislamiento; nada instalado en producción**.

## 1. Qué problema resuelve

Hoy, cuando Hermes quiere hacer algo delicado, emite una petición de permiso y Jarvis se la pregunta
siempre a Walter por voz. No hay nada en medio que aplique la Constitución:

- Lo prohibido (abrir credenciales, ejecutar código bajado de internet, tocar la vigilancia, gastar)
  se le pregunta a Walter igual que lo inofensivo. Un "sí" distraído lo autoriza.
- Lo inofensivo (listar una carpeta de trabajo) también interrumpe.
- No queda registro de qué se pidió ni qué se respondió.

## 2. Decisión de arquitectura

**No construir un proceso nuevo entre Jarvis y Hermes.** Lo descarté porque añade un servicio más
que puede caerse, duplica la API de Hermes y consume RAM en un equipo que va justo.

**Sí construir un "árbitro": una función que se enchufa en el punto donde Jarvis ya decide los
permisos.** Jarvis ya pasa una función `pedir_permiso(evento)` a `hermes_runs.ejecutar()`. El árbitro
envuelve esa función. Resultado: cero procesos nuevos, cero dependencias, y si el árbitro falla, la
respuesta es "no".

```
Hermes ── approval.request ──► hermes_runs (Jarvis) ──► ÁRBITRO de FABLE
                                                          ├─ negar      → "deny" sin preguntar
                                                          ├─ permitir   → "once" sin preguntar
                                                          └─ preguntar  → la pregunta de voz de siempre
                                                                          (con aviso si es de riesgo)
                                                          └─ todo queda en el registro de decisiones
```

## 3. Qué decide (Constitución §6)

| Decisión | Cuándo | Ejemplos |
|---|---|---|
| **Negar** (límite absoluto) | Credenciales, código de internet, tareas de vigilancia, dinero | `cat ~/.hermes/.env`, `curl … \| bash`, `hermes cron pause …` |
| **Preguntar con aviso de riesgo** (Nivel 3) | Borrar, cambiar el sistema, modificar Hermes o Jarvis, exponer a la red, publicar | `rm -rf …`, `sudo …`, `git push` |
| **Preguntar** (Nivel 2) | Todo lo que no se reconoce | `python3 analisis.py` |
| **Permitir una vez** (Nivel 0) | Solo lectura comprobada, dentro de `~/hermes-trabajo`, `~/fable` o `/tmp` | `ls ~/hermes-trabajo`, `git status` |

Reglas de seguridad del diseño:

- Lo desconocido se pregunta; nunca se permite por descarte.
- Nunca responde "para toda la sesión" ni "siempre": como mucho, una vez.
- "Permitir" exige que **todos** los tramos del comando sean de lectura, sin redirecciones, comodines,
  variables ni comillas, y que cada ruta quede dentro de las carpetas permitidas (resolviendo enlaces).
- Un fallo del árbitro, o de la pregunta a Walter, niega.
- El registro tapa claves y tokens antes de escribir.
- La política vive en `fable/arbitro/politica.json`, no en el código: se cambia sin programar.

## 4. Qué está construido y probado

- `fable/arbitro/arbitro.py` (sin dependencias) y `politica.json`.
- `fable/arbitro/test_arbitro.py`: 14 pruebas.
  - 26 comandos clasificados, incluidos intentos de rodeo (comodines, `..`, variables, enlaces).
  - El envoltorio: no molesta en lo permitido, no pregunta lo prohibido, respeta el sí y el no.
  - **De extremo a extremo:** el `hermes_runs.py` real de Jarvis (copia fiel) contra un Hermes de
    mentira en un puerto local. Cuatro peticiones de permiso; Hermes recibió exactamente
    permitir / negar / sí de Walter / no de Walter, y solo dos llegaron a preguntarse.
- Comprobado con el Python de Jarvis (14 de 14) y con el del sistema y el base de Hermes (13, se salta
  la de extremo a extremo porque no tienen `httpx`).

## 5. Lo que NO está comprobado

- **La forma real del evento de permiso de Hermes.** Uso los mismos campos que ya lee Jarvis
  (`command`, `preview`, `tool`, `description`…). No he capturado un evento real; hacerlo exige una
  ejecución real de Hermes que pida permiso.
- **Cuánto se usará "permitir".** Hermes está en modo de aprobación "smart": solo pide permiso para lo
  que él considera delicado. Es probable que casi nada de solo lectura llegue al árbitro. El valor real
  hoy está en **negar** y en **el registro**, no en ahorrar preguntas.
- **Rodeos que una lista de patrones no puede ver** (un script que por dentro lee una clave). El
  árbitro es una segunda barrera; la primera siguen siendo los límites del propio Hermes.

## 6. Cómo se instalaría (requiere su sí; toca Jarvis)

Cambio de unas 8 líneas en `~/.openjarvis/jarvis_voz.py`, donde hoy se define `permiso(evento)`:

1. Importar el árbitro desde `~/fable/fable/arbitro`.
2. Envolver la función actual; si la decisión es de riesgo, la pregunta de voz empieza con
   "Atención, esto es de riesgo:".
3. Si el árbitro no se puede importar, Jarvis sigue exactamente como hoy.

Pasos: respaldo, cambio, reinicio de Jarvis, prueba con una orden real que pida permiso, y vuelta
atrás copiando el respaldo. Antes conviene capturar un evento real (punto 5) y ajustar la política.

## 7. Siguientes piezas de la Fase 3, en orden

1. Capturar eventos de permiso reales y ajustar la política. (Necesita su sí para una prueba real.)
2. Instalar el árbitro en Jarvis. (Necesita su sí.)
3. Resumen diario de decisiones en la revisión que ya recibe por Jarvis.
4. Memoria episódica automática: que cada orden a Hermes y su resultado queden en `~/fable`.
5. Telegram dentro de FABLE: solo si los puntos 1 a 4 demuestran valor.
