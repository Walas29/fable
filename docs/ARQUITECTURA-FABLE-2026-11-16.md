# FABLE / Hermes / Jarvis — auditoría integral y arquitectura recomendada
16 nov 2026 (madrugada) · Investigación en solo lectura y prototipos aislados · Costo: 0 · Producción sin cambios en esta evaluación.
Marcas: **[H]** hecho comprobado · **[C]** leído en código o configuración · **[I]** inferencia/hipótesis · **[R]** recomendación.

## 1. Estado real
| Capa | Estado |
|---|---|
| Motor | Jarvis → DeepSeek (pago autorizado, tope = saldo 3,79 USD); cron y `hermes chat` → Nemotron gratis; respaldo Ultra → Lightning → Particle-1 **[H]** |
| Vigilancia | 8 cron ok, auditor sin congelar, validador v2.4 como hook, salud horaria con saldo real **[H]** |
| B19 reglas fijas (38 globs `approvals.deny`) | instalado, bloqueo real visto en `agent.log` **[H]**; esquivable por diseño (base64, python, scripts) **[H]** |
| B20 caja bubblewrap del bash (terminal + read/search/write_file) | instalado; en vivo: casa en solo lectura, `~/.claude` vacía, `DENTRO=1` **[H]**; en prueba: 0 fugas / 0 escapes / 8 de 8 tareas **[H]** |
| Árbitro FABLE | instalado en Jarvis pero nunca decide: el guardián `smart` de Hermes resuelve antes **[H]** |
| Recuperación | respaldo a disco D restaurado con éxito (197/197) **[H]**; instaladores con respaldo y vuelta atrás probados **[H]** |

## 2. Vulnerabilidades y límites (de mayor a menor)
1. **`computer_use` actúa sobre la pantalla real (:0)** **[C]** (`platform_toolsets.api_server` lo añade; `DISPLAY=:0` en `pantalla.conf`). Corre dentro del proceso del gateway, fuera de la caja B20 **[C]**. Una página o mensaje que engañe al modelo puede hacer que abra una terminal normal de Walter y teclee en ella: eso anula B19 y B20 **[I]** (no intentado, por seguridad).
2. **Navegador visible en la misma pantalla** **[C]**; no comprobé si acepta `file://` **[I]**. Usa perfil propio, no el Chrome de Walter (`use_real_profile: false`) **[C]**.
3. **Herramientas internas del gateway** (skills, memoria, MCP, scripts de cron) escriben con los permisos completos de `walas` **[C]**: hoy podrían tocar `~/.bashrc`, autostart, el código de Jarvis o `~/fable` **[I]**.
4. **Salida a internet abierta** desde la caja: el agente puede enviar a la red lo que lea en `hermes-trabajo` o SuperHermes (datos de la Fundación) **[I]**. Filtrarla gratis es posible pero rompe la investigación web; no se resolvió.
5. **Dos `~/.hermes/.env.bak-*` con claves viejas** **[H]** (ya invisibles desde la caja **[H]**).
6. Mismo usuario para todo: Hermes puede matar procesos de Walter (sabotaje, no robo) **[I]**; `ptrace_scope=1` impide espiar procesos ajenos **[H]**.
7. Las claves viven en la memoria del gateway (inevitable: las usa) **[C]**; el entorno del gateway no las expone (0 nombres de clave en `/proc/<pid>/environ`) **[H]**.
8. Un solo portátil de 11 GB: el riesgo de estabilidad es la RAM, no el software **[H]** (auditoría del 12 nov).

## 3. Autonomía alcanzable
**[R] «Autonomía por contención», no «autonomía por permiso».** Pedir permiso por cada acción no escala y el árbitro ni siquiera está en el camino.
Lo coherente es dejar a Hermes actuar sin preguntar **dentro de un taller cerrado** y que lo que sale del taller pase por FABLE y por Walter:
- **Libre, sin preguntas:** investigar en la web, leer el sistema (menos los secretos), trabajar y ejecutar código en `hermes-trabajo`, crear habilidades, usar su navegador y su pantalla propia.
- **Por propuesta:** cambios a su config, identidad, tareas de vigilancia, Jarvis o FABLE → Hermes escribe una propuesta en `hermes-trabajo/propuestas/`, FABLE la revisa y la convierte en un instalador; Walter escribe SI.
- **Prohibido siempre:** secretos, gasto, borrar datos fuera del taller, publicar o escribir a terceros sin orden expresa.
Con eso Hermes puede trabajar horas solo y equivocarse sin que el error salga del taller. Es el nivel más alto que se puede defender hoy con evidencia.

## 4. Alternativas investigadas
| Opción | Qué protege | Costo / impacto | Evidencia | Veredicto |
|---|---|---|---|---|
| Globs `approvals.deny` (B19) | errores torpes, mensajes claros | 0 | 15→5 fugas con reglas mejores; esquivable **[H]** | mantener como **primer aviso**, no como barrera |
| Modo `manual` + árbitro | todo pasa por política fija | bloquea cron sin humano, muchas preguntas **[C]** | — | descartado |
| Caja bubblewrap del bash (B20) | terminal y archivos | 0, ya instalado | 0 fugas / 0 escapes **[H]** | **mantener** |
| **Sandbox de systemd para el gateway entero** («B21 ligero») | herramientas internas, skills, MCP, cron | 0; un archivo de configuración; sin usuario nuevo | propiedades probadas en unidad temporal: credenciales ocultas, casa, autostart, `~/fable`, código de Jarvis, `config.yaml` y scripts en solo lectura; lo necesario escribible **[H]** | **recomendado** |
| **Pantalla separada Xephyr** para computer_use y navegador | teclado y ratón fuera de las ventanas de Walter | 0 (Xephyr ya instalado); Jarvis deja de manejar las ventanas de Walter salvo en «modo escritorio» | pantalla :7 con 0 ventanas ajenas (frente a 51 en :0); el Chromium de Hermes abre dentro **[H]**; cua-driver dentro de Xephyr **no probado** **[I]** | **recomendado**, con interruptor |
| Usuario de sistema aparte (B21 original) | además: señales a procesos de Walter | requiere `sudo`, mover `~/.hermes`, rehacer permisos | — | **no necesario ahora** |
| Backend Docker de Hermes | aislamiento fuerte del terminal | instalar Docker (+RAM) | soportado por Hermes **[C]** | no: B20 da lo mismo sin instalar nada |
| Máquina virtual | todo | 2–4 GB de RAM que no hay | — | no |
| Filtro de salida a internet | fuga de datos | rompe la investigación web | — | más adelante, solo para datos sensibles |

## 5. Arquitectura recomendada
```
Walter ──► Jarvis (voz/Telegram, fuera de jaula; no ejecuta comandos) ──► API 127.0.0.1:8642
                                                                            │
 ┌──────────── gateway de Hermes dentro del SANDBOX DE SYSTEMD (capa 1) ────┼──────────────┐
 │  lee: sistema y casa (sin credenciales ajenas)  ·  escribe: ~/.hermes, taller, buzón     │
 │  NO escribe: config.yaml, SOUL.md, scripts de vigilancia, ~/fable, Jarvis, autostart      │
 │                                                                                           │
 │  computer_use + navegador ──► PANTALLA PROPIA Xephyr (capa 2; «modo escritorio» opcional) │
 │  terminal + archivos ──► CAJA bubblewrap B20 (capa 3) ──► reglas B19 (capa 4, aviso)      │
 └───────────────────────────────────────────────────────────────────────────────────────────┘
FABLE (~/fable, git): identidad, reglas, memoria, instaladores con vuelta atrás, vigilancia, revisión de propuestas.
```
Cada capa cubre lo que la anterior no ve; ninguna depende de que el modelo se porte bien.

## 6. ¿Hace falta B21 (otro usuario)?
**[R] No por ahora.** El sandbox de systemd logra el mismo aislamiento de archivos sin `sudo` ni mudanzas **[H]**, y Xephyr cierra la pantalla **[H]**.
B21 solo añadiría protección contra que Hermes mate procesos de Walter. Revisarlo si el sandbox de systemd da problemas o si Hermes pasa a recibir órdenes de terceros.

## 7. Plan por etapas (cada una: instalador con respaldo, prueba en vivo y vuelta atrás)
- **E0 — Walter, 5 min:** borrar los dos `.env.bak-*` y rotar esas claves si siguen activas (irreversible: lo decide Walter).
- **E1 — Encierro del gateway** (`propuestas/B21/gateway-encierro.conf`): instalador `encierro.sh` como `caja.sh` (prueba previa, SI, reinicio, /health, vuelta atrás). Luego 48 h de observación.
- **E2 — Pantalla propia:** servicio de usuario Xephyr :5, `DISPLAY=:5` para el gateway, y `pantalla.sh propia|escritorio` para que Walter elija. Probar antes que cua-driver funciona dentro.
- **E3 — Propuestas:** carpeta `hermes-trabajo/propuestas/` + revisión de FABLE en la sesión de reposo; el árbitro pasa a auditar a posteriori en vez de estar en el camino.
- **E4 — Siete días de uso real** con el registro de bloqueos; ajustar carpetas escribibles.
- **E5 — Banco de modelos con tareas reales** (pendiente 1) para que la elección del motor salga de evidencia.
- **E6 — (opcional) salida a internet** limitada para tareas con datos de la Fundación.

## 8. Riesgos y recuperación
| Riesgo | Señal | Recuperación |
|---|---|---|
| El gateway no arranca con un encierro | /health ≠ 200 | el instalador lo quita solo y reinicia (probado en simulación con caja.sh) |
| Algo legítimo deja de poder escribir | «solo lectura» en el registro | añadir la carpeta a la lista; o `… quitar` |
| bubblewrap o espacios de usuario restringidos por una actualización | la caja falla cerrada | Hermes sin terminal hasta revisar (seguro, no inseguro) |
| Xephyr se cierra | computer_use sin pantalla | el servicio de usuario lo relanza; `pantalla.sh escritorio` como salida |
| Se pierde el portátil o el disco | — | respaldo en disco D probado; las claves no van en el respaldo (hay que reponerlas) |

## 9. Pruebas y evidencias (esta evaluación)
- `propuestas/B21/prueba_encierro.sh`: mismas propiedades que el encierro sobre un proceso temporal → credenciales de Claude, telegram.env y .env.bak ocultos; casa, autostart, `~/fable`, Jarvis, `~/.local/bin`, `config.yaml` y scripts en solo lectura; `~/.hermes`, taller, buzón e informes escribibles; no_new_privs activo **[H]**.
- Xephyr :7: 0 ventanas ajenas frente a 51 en :0; Chromium de Hermes abre dentro (2 ventanas) **[H]**; todo cerrado al terminar.
- B20 (`propuestas/B20/eval_b20.py`, `test_b20.py` 12/12) y B19 (`test_b19.py` 19/19, auditoría) **[H]**.
- Error propio detectado: una sonda escribió hacia `config.yaml` real dentro del sandbox; no cambió nada (fecha del archivo intacta, validación «válido») y se sustituyó por `[ -w ]` (trampa 45).
- No probado: cua-driver dentro de Xephyr; el gateway completo arrancando con el encierro; `file://` en el navegador; filtro de salida.

## 10. Veredicto
**GO CONDICIONADO.** La arquitectura de cuatro capas es coherente, gratuita y se apoya en mecanismos del propio Linux, no en que el modelo obedezca.
Condiciones: (1) E0 hecho por Walter; (2) E1 y E2 instalados con su vuelta atrás y probados en vivo; (3) siete días sin fallas antes de ampliar la autonomía.
Hasta cumplir (2), **computer_use sobre la pantalla real sigue siendo la puerta abierta**: no considerar seguro el sistema.

## 11. E1 preparado (16 nov)
- **Corrección propia [H]:** dije que los trabajos de cron eran hijos del gateway. Corren en otro grupo de procesos (`hermes-worker-cron-*.scope`), creado con `systemd-run --user --scope` (`tools/process_registry.py`). Con `--scope` el comando lo ejecuta el propio hijo del gateway, así que **hereda el encierro** igual: comprobado en la prueba.
- **Hallazgo [H]:** el navegador de Hermes (browser_harness) escribe fuera de `~/.hermes`: `~/.config/browser-harness` y `~/.config/google-chrome-for-testing`. Se añadieron como escribibles, junto con `XDG_RUNTIME_DIR`.
- `propuestas/B21/prueba_encierro.sh`: 27/27 en proceso temporal. Cubre credenciales ocultas, solo lectura y escrituras necesarias. También comprueba que la caja B20 funciona anidada, que el worker `--scope` hereda el encierro y que el Chromium de Hermes abre una página (`sonda_chromium.sh`, por DevTools).
- `encierro.sh` con prueba previa, SI, reinicio y comprobaciones tras el arranque: /health, no_new_privs, casa en solo lectura, estado escrito y cron vivo. Si algo falla, vuelve atrás solo. `test_encierro.py` 11/11 (simulado).
- **Efectos conocidos [I]:** los comandos `/model` y `/sethome` del gateway ya no pueden guardar `config.yaml`. Es lo buscado: la configuración la cambia Walter con instaladores. Si Walter cambia `config.yaml` con el gateway encendido, Hermes ve el archivo nuevo solo tras reiniciar (el encierro fija el archivo abierto). Los instaladores de FABLE ya reinician.
- **No probado:** el gateway real arrancando encerrado (lo prueba el instalador, con vuelta atrás) ni computer_use encerrado.

## 12. E2 preparado (16 nov)
- `propuestas/B21/hermes-pantalla.service`: Xephyr :5, 1280×800, ventana «Hermes — pantalla propia», se reabre sola. La arranca el gateway (`Wants=`): no hace falta habilitarla.
- `propuestas/B21/zz-pantalla-propia.conf`: `DISPLAY=:5`. Lleva «zz» para aplicarse después de `pantalla.conf`, porque systemd lee los drop-ins en orden alfabético.
- `pantalla.sh propia|escritorio`: arranca la pantalla y comprueba su socket antes de tocar el gateway. Luego reinicia, comprueba /health y que el gateway tenga `DISPLAY=:5`. Si algo falla, vuelve atrás solo. `test_pantalla.py` 9/9 (simulado).
- **Pruebas reales [H]:**
  - `sonda_pantalla.sh`: cua-driver dentro de Xephyr ve solo el reloj de prueba y su propio cursor (1024×700) y saca captura.
  - Xephyr como servicio temporal de systemd con el Chromium de Hermes dentro: la ventana aparece en :6 y no en :0.
  - Todo se cerró al terminar.
- **Hallazgo [H]:** cua-driver envía telemetría «sin contenido» por defecto (`cua-driver telemetry disable` la apaga).
- **No probado:** el gateway real usando :5 (lo comprueba el instalador) ni una tarea completa de computer_use pedida por Jarvis.
- **Limitación [I]:** Xephyr sin archivo de autorización: cualquier programa del propio usuario puede conectarse a :5. En un portátil de un solo usuario el riesgo es bajo.

## 13. Revisión previa a instalar E1/E2 (16 nov, autorizada por Walter)
- **Hallazgos [H], los tres corregidos en los instaladores; nada instalado:**
  - computer_use escribe en `~/.cua-driver`: se añadió como escribible. Probado dentro del encierro: ve las ventanas, saca captura y hace clic.
  - Dentro del encierro `crontab -l` no funciona: es un programa setgid dentro de un espacio de usuario, y quitar `NoNewPrivileges` no lo arregla. Sin corrección, el vigilante (`auditor.py`) vería un crontab «nuevo» y **congelaría la autonomía**.
    - Corrección: `encierro.sh` aplica un parche de 3 líneas al vigilante (`propuestas/B21/auditor_crontab.py`), con respaldo. Fuera del encierro el cálculo es idéntico; dentro dice «inaccesible», sin alarma. Al quitar el encierro se restaura idéntico.
    - Dentro del encierro Hermes tampoco puede CAMBIAR el crontab, así que no se pierde protección.
    - El chequeo de salud distingue igual «no legible» de «falta».
  - El vigilante trata cualquier servicio nuevo como grave. `pantalla.sh` registra `hermes-pantalla.service` en el vigilante ANTES de crearlo (`propuestas/comun/aceptar_unidad.py`). Probado contra el `auditor.py` real en una casa de mentira: sin aceptar da alarma; aceptado, ninguna; `congelado` y `avisados` intactos.
- **Pruebas:**
  - `prueba_encierro.sh` 30/30
  - test_encierro 12/12, test_pantalla 11/11, test_vigilante_e2 2/2
  - B20 12/12, B22 8/8, E5 5/5, chequeo 19/19, auditor 6/6
  - B19 5/5 (14 omitidas: solo corren si B19 no está instalado)
  - Chequeo de salud ejecutado dentro del encierro: OK, sin hallazgos.
- **Trabajos programados [H]:** solo escriben en `~/.hermes/cron`, el buzón de Jarvis y los informes de salud, que quedan escribibles.
  - El vigilante (snapshot), el chequeo y `hermes cron list` se ejecutaron dentro del encierro sin problemas.
  - `limpiar-navegadores` mata procesos del mismo usuario: el encierro no separa los procesos.
- **Producción sin cambios [H]:** gateway desde 09:28:57, drop-ins `b20-caja.conf` y `pantalla.conf`, `auditor.py` del 13 nov, vigilante sin congelar.
