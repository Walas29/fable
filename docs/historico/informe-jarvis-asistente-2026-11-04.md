# Jarvis como asistente de voz que controla el computador

**Fecha:** 4 de noviembre de 2026 · **Equipo:** Lenovo IdeaPad S145, Linux Mint 22.3
**Estado:** implementado y probado en el equipo real

---

## 1. Qué ya existía (no se volvió a hacer)

El puente **Jarvis → Hermes** ya estaba montado del 3 de noviembre: el api_server
de Hermes en `127.0.0.1:8642`, `~/.openjarvis/hermes_cliente.py`, las credenciales
en `~/.openjarvis/hermes.env` y `responder()` delegando en Hermes con el modelo
local como respaldo. Un solo bot de Telegram (el de Jarvis, 9045535428).

Eso se conservó entero. Lo de hoy se construyó encima.

## 2. Qué faltaba y qué se hizo

| Lo que pediste | Estado antes | Qué se implementó hoy |
|---|---|---|
| Automatización en navegador **visible** | Chrome arrancaba con `--headless=new`: invisible | `browser.headed: true` + acceso del gateway a tu sesión X |
| Control del computador (ratón, teclado, apps) | Toolset `computer_use` existía pero **apagado** para el api_server | Habilitado: `platform_toolsets.api_server: [hermes-api-server, computer_use]` |
| Que Jarvis te cuente lo que hace | No: esperaba callado la respuesta final | Puente por la **API de runs**: narra cada herramienta en voz alta |
| Poder corregir o detener a mitad de tarea | No existía | `steer` y `stop`: le escribes y cambia el paso, o dices "detente" |
| Autorizaciones | Las denegaba el timeout en silencio | Hermes pide permiso → Jarvis te lo pregunta → sin respuesta, **no** |
| Enseñar tareas por voz | No existía | Modo aprendizaje; se guarda como skill de Hermes |
| Memoria de procedimientos | No existía | `~/.openjarvis/procedimientos.json` + skills en `~/.hermes/skills/` |
| Programar tareas | `cronjob_manage` existía; las notificaciones estaban rotas | Programación + **buzón de avisos** que las devuelve a tu celular |

## 3. Arquitectura que quedó

```
Tu voz (PC)  ─┐
              ├─► JARVIS ──► POST /v1/runs ──► Hermes (gateway, DISPLAY=:0)
Telegram  ────┘    │                              │
                   │  ◄── SSE de eventos ─────────┤  browser_* (Chrome VISIBLE)
                   │      tool.started            │  computer_use (ratón/teclado)
                   │      approval.request        │  terminal, file, skills, cron
                   │                              │
                   ├─► te narra en voz alta       └─► tu escritorio de Linux Mint
                   ├─► te pide permiso
                   └─► tú lo corriges o lo paras
```

**Por qué la API de runs y no `chat/completions`:** es la única vía del api_server
que emite los eventos de cada herramienta y que acepta `steer`, `stop` y respuestas
de aprobación. `chat/completions` sin streaming no expone las aprobaciones, así que
toda acción que Hermes quisiera confirmar moría por timeout, en silencio.

## 4. Lo que se tocó, archivo por archivo

**Respaldos:** `~/respaldos-jarvis-hermes-2026-11-04/` (permisos 600)
— `hermes-config.yaml.orig`, `hermes.env.orig`, `jarvis_voz.py.orig`,
`hermes_cliente.py.orig`, `hermes-gateway.service.orig`, `cron-jobs.json.orig`.

### Nuevos

| Archivo | Qué hace |
|---|---|
| `~/.openjarvis/hermes_runs.py` | Cliente de la API de runs: narración, permisos, `steer`, `stop` |
| `~/.openjarvis/jarvis_tareas.py` | Aprender, listar, repetir y programar tareas; buzón de avisos |
| `~/.openjarvis/avisos/` | Buzón: las tareas programadas dejan aquí su resultado |
| `~/.config/systemd/user/hermes-gateway.service.d/pantalla.conf` | `DISPLAY=:0` y `XAUTHORITY` para el gateway |
| `~/.hermes/scripts/buzon_jarvis.py` | Envuelve un script de cron y manda su salida al buzón |
| `~/.hermes/scripts/revision_diaria_jarvis.py` | Envoltorio de `revision_diaria.py` (tu script, intacto) |
| `~/.hermes/scripts/auditor_jarvis.py` | Envoltorio de `auditor.py` (tu script, intacto) |
| `~/.hermes/scripts/limpiar_navegadores.py` | Mata los Chromium huérfanos (11 procesos y ~1 GB cada uno) |
| `~/.hermes/scripts/limpiar_navegadores_jarvis.py` | Su envoltorio para avisar por el buzón |
| `~/.hermes/skills/entrar-a-worbit-broker/SKILL.md` | Entrar al panel y moverse por el traderoom |

### Modificados

| Archivo | Cambio |
|---|---|
| `~/.openjarvis/jarvis_voz.py` | Órdenes por la API de runs; narración; permisos; corrección en marcha; aprendizaje; vigilante del buzón; Telegram atiende en hilos |
| `~/.hermes/config.yaml` | `browser.headed: true`; `browser.use_real_profile: false`; `platform_toolsets.api_server`; `model.default` |
| `~/.hermes/cron/jobs.json` | Tus 3 trabajos: `deliver: local` y entrega por el buzón (vía `hermes cron edit`) |

**Nada de Hermes se reinstaló, ningún archivo tuyo se borró y el gateway sigue
siendo el mismo servicio de systemd, ya con reinicio automático.**

## 5. Pruebas que se corrieron de verdad

| Prueba | Resultado |
|---|---|
| Hermes abre worbit.io en navegador visible | ✅ Ventana `🐴 Worbit — Dentro de tu universo` apareció en tu escritorio a los 42 s; leyó el título correcto |
| `computer_use` sobre la pantalla real | ✅ Captura de 3286x1080 y listó tus ventanas reales (Claude, Chrome con Bitcoin, Zoom, AnyDesk, Terminal, Sonido) |
| Narración en vivo | ✅ "Estoy ejecutando un comando" antes de la respuesta |
| Comando real en la terminal | ✅ `date +%H:%M` → `14:13`, en 10,9 s |
| Aprender una tarea dictada | ✅ 3 pasos → `~/.hermes/skills/<slug>/SKILL.md` + índice |
| Repetir y listar por voz | ✅ Encuentra la tarea por nombre aproximado |
| Programar con `cronjob_manage` | ✅ Trabajo creado, corrió a las 14:18 |
| Buzón de avisos | ✅ El trabajo escribió el aviso; Jarvis lo detecta y lo entrega |
| Limpieza | ✅ Trabajo de prueba borrado; tus 4 trabajos intactos |
| `revision_diaria_jarvis.py` con el Python de Hermes | ✅ Reimprimió el informe igual que antes y dejó el aviso en el buzón |
| `auditor_jarvis.py` | ✅ Calló (no había nada nuevo) y no escribió aviso: no hay spam cada 10 min |
| Entrega real del aviso a tu celular | ✅ Jarvis recogió la revisión diaria del buzón y la mandó por Telegram |
| Prompt del semanal | ✅ Tu texto original quedó byte por byte idéntico; la instrucción va añadida al final |
| Aviso leído en voz alta + al celular | ✅ Depositado 14:41:50, entregado 14:42 (voz y Telegram) |
| Auditor programado por el envoltorio nuevo | ✅ Corrió solo a las 14:50:05, estado `ok`, sin error de entrega |
| Bóveda: login real en broker.worbit.io | ✅ 15:30, navegador visible: `browser_vault fill` inyectó la clave, entró a `/traderoom` |
| Narración agrupada | ✅ 18 eventos del login → 5 frases, conservando el paso de la credencial |

## 6. Cómo se usa

**Órdenes directas**
> "Jarvis, abre Chrome y entra a mi página web."

Jarvis te va narrando ("estoy abriendo una página en el navegador") y ves la
ventana de Chrome trabajando en tu escritorio.

**Corregir a mitad de camino** — mientras la tarea corre, escríbele por Telegram:
> "No, mejor entra por el panel de administración." → la cambia sobre la marcha.
> "Detente." → la corta.

**Enseñar una tarea**
> — "Jarvis, aprende esta tarea"
> — "publicar una actualización en mi página web"  ← el nombre
> — "entra a worbit.io y abre el panel"            ← paso 1
> — "ve a la sección de novedades"                 ← paso 2
> — "fin del aprendizaje"

Queda como skill de Hermes en `~/.hermes/skills/<nombre>/SKILL.md`, que sobrevive
reinicios y actualizaciones de Jarvis.

**Repetirla**
> "Jarvis, repite la tarea de publicar una actualización."

**Programarla**
> "Jarvis, ejecuta la tarea de publicar una actualización todos los días a las 8."

El resultado llega a tu celular por el buzón.

**Preguntarle qué sabe**
> "Jarvis, ¿qué tareas sabes?"

## 12. La bóveda de credenciales, cargada y probada

Es el reemplazo de la copia del perfil de Chrome que no se pudo usar (§7).

| Campo | Valor |
|---|---|
| Handle | `vault_07fffb62a281` |
| Origen | `https://broker.worbit.io` |
| Identificador | `info.iaprosystem@gmail.com` (metadato visible, no secreto) |
| Almacén | Bóveda local de Hermes, cifrada con Fernet |
| Archivos | `~/.hermes/vault/vault.json.enc` y `vault.key`, ambos 0600 |

La contraseña la escribió Walter en un campo enmascarado de su terminal
(`hermes vault add`). No pasó por el chat, no la vio Claude y no la ve el modelo:
el agente solo puede pedir *"rellena el handle X"*, y Hermes inyecta la clave por
el socket del navegador tras comprobar que el origen de la página coincide
**exactamente**. De vuelta solo recibe `{filled_fields, kind, origin, success}`.

**Prueba real (15:30).** Hermes navegó a `broker.worbit.io` en el navegador
visible, localizó los campos (`#email`, `#password`), tecleó él mismo el correo,
pidió a la bóveda la contraseña (1 campo rellenado), envió el formulario y entró:
título **"Worbit broker"**, URL **`/traderoom`**, pantalla de bienvenida paso 1 de 4.
No se tocó nada más dentro del panel.

La prueba corrió con **aprobación selectiva**: solo se autorizaron herramientas de
navegador y de bóveda, y cualquier otra se habría denegado. No hizo falta denegar
nada: Hermes no pidió salirse de ahí.

Para quitarla: `hermes vault rm vault_07fffb62a281`.

## 13. El login que fallaba: React, no WordPress

Walter vio *"¡Escribe tu correo electrónico!"* con el campo lleno en pantalla y la
contraseña ya puesta. No era WordPress ni la bóveda: el panel es una aplicación
**React + Ant Design** (`ant-input`, `ant-btn`, `#tenantId` oculto).

Medido en el formulario real:

| Técnica | Lo que se ve en pantalla | Lo que el formulario tiene guardado |
|---|---|---|
| `el.value = "..."` | el correo | **vacío** ← el fallo |
| setter nativo + evento `input` | el correo | **el correo** ✅ |

Ant Design guarda el valor en su propio estado (`rc-field-form`), no en el campo del
DOM. Escribir `.value` no dispara el `onChange` de React, así que el formulario se
envía vacío aunque se vea lleno.

**Por qué funcionó una vez y luego no.** En la prueba de las 15:30 Hermes dio con la
técnica correcta por casualidad. Después intentó guardarse una skill
`browser-automation` para recordarlo y **la creación falló** (`Refusing background
curator patch… the current SKILL.md content has not been loaded`). Comprobado en
disco: esa skill no existe. No aprendió nada, y al intento siguiente volvió al
método que no sirve.

**La solución:** `~/.hermes/skills/entrar-a-worbit-broker/SKILL.md`, escrita a mano
con los selectores exactos, el JavaScript que funciona, un paso que **verifica** que
React tomó el correo antes de seguir, y la orden de no teclear nunca la contraseña.
Registrada en el índice de Jarvis, así que desde Telegram basta con
*"Jarvis, entra a mi panel de worbit"*.

**Probada (16:3x):** entró a `/traderoom`, título "Worbit broker", sin permisos
denegados. Narración: 5 frases, incluida "Estoy entrando con la credencial que
guardamos".

**Bug corregido de camino:** `buscar()` comparaba lo dicho solo contra el
identificador interno de la tarea, nunca contra su nombre. Jarvis llegó a responder
*"No tengo aprendida una tarea que se parezca a «entrar a mi panel de worbit». Sé
hacer 1: entrar a mi panel de worbit."* Ahora compara contra ambos y puntúa el
solape: acierta con "worbit", "mi panel de worbit" o "entrar a worbit", y rechaza
"cocinar arepas".

## 14. El traderoom: tres muros, y uno era una protección funcionando

La orden *"entra al activo Bitcoin en temporalidad de un minuto y carga el bot"* se
quedaba dando vueltas. Resultó ser tres cosas distintas:

**1. El tour de bienvenida tapaba todo.** Medido: con el tour abierto, los únicos
elementos pulsables de la página entera son dos botones ("Cerrar" y "Siguiente").
Sin selector de activo, sin campos, sin cabecera. Hermes no fallaba al cambiar de
activo — no tenía dónde hacer clic. Y sale en cada ejecución, porque cada una estrena
perfil. Se cierra con `.ant-modal-close-x` (el `aria-label="Cerrar"` NO es la X).

**2. Chromium huérfanos.** Cuando una sesión muere mal, Hermes borra su perfil pero
el proceso sigue vivo: **11 procesos y casi 1 GB** por instancia. Se realimenta —
falla, deja basura, baja la RAM, el siguiente falla peor. Al matarlos, la RAM subió
de 1.004 a 2.920 MB y todo volvió a funcionar.
Solución: `~/.hermes/scripts/limpiar_navegadores.py`, que mata un Chromium **solo si
su `--user-data-dir` ya no existe en disco**. Probado en ambos sentidos.
**Activado por Walter** el 4 nov 2026 a las 17:36 (mi entorno bloqueó crear la tarea
recurrente — "persistencia no autorizada" — así que la creó él):
`limpiar-navegadores`, id `75db022fc889`, cada 10 minutos, `deliver: local`, modo
no-agent. Solo deja aviso en el buzón cuando de verdad mata algún huérfano, y que lo
haga significa que una tarea de navegador falló antes.

**3. La bóveda "rota" que no lo estaba.** `browser_vault fill` devolvía éxito y el
modelo, al leer `#password.value`, lo veía vacío y concluía que había fallado. Pero
`register_vault_redaction_value` registra los bytes del secreto **antes** de
inyectarlos, y `_redact_browser_output` los borra de cualquier resultado del
navegador, incluidos los `eval`. **Leer la contraseña es imposible por diseño.**
La contraseña estaba bien escrita las diez veces que reintentó. El modelo peleaba
contra una protección que funcionaba.

**Una hipótesis mía que resultó falsa:** creí que la sesión del navegador caducaba a
los 120 s. Subí `browser.inactivity_timeout` a 600, volvió a fallar igual, y lo
revertí a 120. Queda anotado para no repetir el intento.

### Resultado

Con la skill v2 (`entrar-a-worbit-broker`), una sola orden hace: entrar → cerrar el
tour → cambiar a **Bitcoin (OTC)** → dejar el plazo en **01:00**. Verificado por el
título de la pestaña (`Bitcoin (OTC) ▼117801.6`). Sin pulsar ARRIBA/ABAJO, sin tocar
el importe, sin abrir operación.

**Dato útil:** los plazos de ese instrumento son solo `01:00`, `02:00` y `05:00` —
formato mm:ss, o sea 1, 2 y 5 minutos. `01:00` **ya es un minuto** y es el mínimo.
(Yo había escrito "00:01" en la skill por error; corregido.)

### El "bot"

**En la web no existe.** No hay interfaz de bot ni de trading automático. La sección
"Descubrir → Script" es *"Personaliza tus análisis con scripts"*: análisis, no bots.
Si es un programa aparte de Walter, hay que saber cuál y dónde está.

Y el límite que no se cruza, escrito en la skill: es cuenta de **dinero real**.
Entrar, mirar y navegar, sí. Pulsar ARRIBA/ABAJO, cambiar el importe, depositar o
dejar un bot operando, **no** — eso lo ejecuta Walter con su propia mano.

## 7. Decisiones que cambié respecto a lo que autorizaste

**La copia de tu perfil de Chrome quedó DESACTIVADA**, aunque la autorizaste.
Motivo técnico, no de criterio: Hermes necesita respaldar `Login Data`,
`Login Data For Account` y `Web Data` por SQLite, y tu Chrome las mantiene con
bloqueo de escritura mientras está abierto. Con la opción encendida **todas** las
acciones de navegador fallaban con *"SQLite backup made no progress within five
seconds"*. No hay forma de tolerar ese bloqueo: Hermes falla cerrado a propósito.

Las dos salidas reales son: cerrar tu Chrome cada vez (perdiendo tus pestañas), o
**`browser_vault`**, que es lo que recomiendo: guarda la credencial de un sitio
cifrada, la escribe en la página sin que el modelo la vea nunca y la ata al origen
exacto. Respeta tu regla de no guardar contraseñas en texto plano. Queda pendiente
de que decidas qué sitios cargar.

## 8. Otro problema encontrado: tu modelo dejó de ser gratis

`thinkingmachines/inkling:free` ya no existe como gratuito. OpenRouter responde
*404: "This model is unavailable for free. The paid version is available now"*.
Cada orden gastaba **~15 segundos en tres reintentos fallidos** antes de caer al
primer respaldo, que era el que de hecho contestaba.

Promoví ese respaldo a modelo por defecto:
`nvidia/nemotron-3-ultra-550b-a55b:free`. Sigue siendo `:free` — cero gasto — y
las órdenes bajaron de ~25 s a ~11 s. Los otros tres respaldos (Gemini,
nemotron-lightning, groq) siguen en su sitio.

## 9. Pendientes y limitaciones conocidas

1. ~~Tus 3 trabajos de cron con `deliver: telegram`~~ → **RESUELTO** (ver §11).
2. **`GET /v1/skills` del api_server está roto** por un error interno de Hermes
   0.21.7 (`_find_all_skills() got an unexpected keyword argument
   'include_editorial'`). No afecta nada: las skills se usan por las herramientas
   del agente, que sí funcionan. Es un fallo de Hermes, no de la integración; no
   lo parcheé para no modificar su código.
3. **Jarvis sigue arrancando por sesión gráfica** (`~/.config/autostart/jarvis.desktop`,
   ventana de terminal). Si no inicias sesión, no hay bot de Telegram. Separarlo
   en un servicio de systemd con `linger` sigue pendiente.
4. **El navegador de Hermes es su Chromium propio** (`Google Chrome for Testing`),
   no tu Chrome. Es visible igual, pero es una ventana aparte, sin tus extensiones.
5. **RAM justa.** 7,6 GB totales, ~1,9 GB disponibles con tu Chrome abierto. Una
   tarea con navegador visible añade ~180 MB. Si va apretado, cerrar pestañas.
6. **Dos copias viejas sin usar:** `~/jarvis_voz.py` y `~/jarvis.sh` son versiones
   antiguas (sin Telegram, sin Hermes). Las que corren son las de `~/.openjarvis/`.
   No las borré por si las quieres; son una trampa para editar la equivocada.
7. **Una tarea a la vez por canal.** Si Hermes está trabajando y le hablas, el
   mensaje se usa para corregir o detener, no para abrir otra tarea.

## 11. Tus 3 trabajos de cron: arreglados

Volvían a fallar desde que Hermes dejó Telegram. Resultó que son de **dos tipos
distintos**, así que el arreglo es distinto en cada caso:

| Trabajo | Tipo | Qué se hizo |
|---|---|---|
| `revision-diaria` (08:00) | script, `no_agent` | Apunta a `revision_diaria_jarvis.py`, que envuelve tu script y manda su salida al buzón. `deliver: local` |
| `auditor` (cada 10 min) | script, `no_agent` | Apunta a `auditor_jarvis.py`, igual. Solo escribe aviso si el auditor tiene algo que decir |
| `autoevaluacion-semanal` (dom 09:00) | agente, con prompt | `deliver: local` + una instrucción añadida al final del prompt para que escriba el informe en el buzón con `write_file` |

**Tus scripts no se modificaron.** `revision_diaria.py` y `auditor.py` están byte
por byte como estaban; los envoltorios los ejecutan con `runpy` y reimprimen su
salida igual que antes, así que Hermes sigue registrando lo mismo. El prompt del
semanal conserva tu texto intacto: la instrucción va **añadida** al final.

`sesion-reposo` no se tocó: sigue pausada y con `deliver: telegram`, como estaba.

Tres detalles que conviene que sepas:

- **El auditor te vigila por nombre, no por contenido.** Comprueba que los cuatro
  trabajos existan y no estén pausados; no compara `deliver` ni `script`. Por eso
  el cambio no congeló la autonomía. Lo verifiqué corriéndolo a mano después.
- **`congelado: True` ya venía de antes** en `~/.hermes/cron/auditor_state.json`
  (el auditor pausó `sesion-reposo` en su momento). No lo toqué. Si quieres
  reanudar la autonomía, el propio auditor dice cómo: `hermes-reanudar`.
- **El `last_delivery_error` que verás en `hermes cron list` es viejo.** Es el
  registro del último intento fallido por Telegram, de antes del cambio; se limpia
  en la próxima ejecución correcta de cada trabajo. El primero en pasar por el
  envoltorio nuevo es el auditor, que corre cada 10 minutos.
- **Ya no podrás aprobar respondiendo al mensaje.** El prompt del semanal decía
  "Walter aprueba respondiendo a este mensaje con 'sí 1'". Ahora el informe llega
  como aviso de Jarvis, no como mensaje de Hermes, así que la aprobación se la das
  hablándole a Jarvis. Lo dejé dicho en la instrucción añadida.

**Revertir solo esto:**

```bash
H=~/.hermes/hermes-agent/.hermes/bin/hermes
$H cron edit 7d8a730e2d92 --script revision_diaria.py --deliver telegram
$H cron edit d35fc1f2ca80 --script auditor.py --deliver telegram
$H cron edit abe32463111b --deliver telegram \
  --prompt "$(cat ~/respaldos-jarvis-hermes-2026-11-04/prompt-semanal-original.txt)"
```

## 10. Cómo revertir todo

```bash
D=~/respaldos-jarvis-hermes-2026-11-04
cp $D/hermes-config.yaml.orig ~/.hermes/config.yaml
cp $D/jarvis_voz.py.orig ~/.openjarvis/jarvis_voz.py
rm ~/.config/systemd/user/hermes-gateway.service.d/pantalla.conf
systemctl --user daemon-reload && systemctl --user restart hermes-gateway
```

`hermes_runs.py` y `jarvis_tareas.py` son archivos nuevos: si no se importan desde
`jarvis_voz.py`, no hacen nada.

---

*Ninguna credencial, token ni clave se reproduce en este informe.*
