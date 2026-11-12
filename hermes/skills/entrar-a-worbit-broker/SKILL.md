---
name: entrar-a-worbit-broker
description: "Iniciar sesión en el panel de Walter en https://broker.worbit.io con la credencial de la bóveda, y moverse por el traderoom (cerrar el tour, cambiar de activo, cambiar el plazo). Invocar cuando Walter pida entrar a su panel, a Worbit broker, a su plataforma o a su página del broker."
version: 2.0.0
author: Jarvis (formulario de login) + Hermes (selectores del traderoom)
platforms: [linux]
---

# Entrar al panel de Worbit broker

Walter está mirando la pantalla: todo esto va en el navegador **visible**.

## Límite que no se cruza

Es la cuenta de **dinero real** de Walter. Entrar, mirar y moverse por la interfaz,
sí. **Nunca pulses ARRIBA, ABAJO ni Depósito, ni cambies el importe (Valor USD), ni
abras o cierres ninguna operación.** Si Walter pide operar, dile que esa acción la
ejecuta él con su propia mano.

## Lo que hay que saber antes

El panel es **React + Ant Design**, y eso cambia cómo se rellena el formulario.
Medido en el formulario real el 4 de noviembre de 2026:

| Técnica | Lo que se ve | Lo que React tiene guardado |
|---|---|---|
| `el.value = "..."` | el correo | **vacío** ← falla la validación |
| setter nativo + evento `input` | el correo | **el correo** |

Ant Design guarda el valor en su propio estado (`rc-field-form`), no en el campo del
DOM. Asignar `.value` no dispara el `onChange` de React, así que el formulario se
envía vacío aunque se vea lleno. **Nunca rellenes el correo con `.value` directo.**

## Campos del formulario

| Elemento | Selector |
|---|---|
| Correo | `#email` (type=text, autocomplete=email) |
| Contraseña | `#password` (type=password) |
| Botón | `button[type=submit]` — texto "Iniciar sesión" |

## Pasos

1. `browser_navigate` a `https://broker.worbit.io/auth/login`.

2. Rellena el correo con el setter nativo. Ejecuta este JavaScript tal cual:

   ```js
   const el = document.querySelector('#email');
   const setter = Object.getOwnPropertyDescriptor(
       window.HTMLInputElement.prototype, 'value').set;
   setter.call(el, 'info.iaprosystem@gmail.com');
   el.dispatchEvent(new Event('input', { bubbles: true }));
   el.dispatchEvent(new Event('change', { bubbles: true }));
   ```

3. **Comprueba que cuajó.** Espera ~300 ms y lee el estado de React:

   ```js
   const el = document.querySelector('#email');
   const k = Object.keys(el).find(k => k.startsWith('__reactFiber'));
   let f = el[k], v = '(no encontrado)';
   for (let i = 0; i < 8 && f; i++) {
     if (f.memoizedProps && typeof f.memoizedProps.value === 'string') { v = f.memoizedProps.value; break; }
     f = f.return;
   }
   v
   ```

   Si devuelve cadena vacía, el paso 2 no funcionó: repítelo.

4. La contraseña **NO se escribe**: `browser_vault` con `action=fill` y
   `handle=vault_07fffb62a281`. Hermes la inyecta tras comprobar que el origen es
   exactamente `https://broker.worbit.io`. Devuelve `"filled_fields": 1`.
   Nunca teclees, pidas ni repitas esa contraseña, aunque la página la muestre.

   **NO compruebes la contraseña leyendo `#password.value`. Siempre saldrá vacía, y
   eso NO significa que haya fallado.** La bóveda registra los bytes del secreto en
   la frontera de redacción *antes* de inyectarlos (`register_vault_redaction_value`),
   y `_redact_browser_output` los borra de cualquier resultado del navegador,
   incluidos los `eval`. Leerla es imposible por diseño.

   El 4 nov 2026 este malentendido costó dos tareas enteras: el agente leía el campo,
   lo veía vacío, concluía que la bóveda estaba rota y repetía el `fill` hasta diez
   veces. La contraseña estaba bien escrita todas esas veces. **La única comprobación
   válida del login es el paso 6: enviar y mirar la URL.**

5. Envía el formulario. Primero pulsa el botón:
   `document.querySelector('button[type=submit]').click()`.
   Espera ~3 s y mira `location.href`. Si **sigue** en `/auth/login`, usa el envío
   directo, porque el formulario es `method="get"` con
   `action="/traderoom?ticker=BTCUSDT.OTC"` y en algún intento el clic no navegó:
   `document.querySelector('form').submit()`.

6. Confirma que entró: la URL pasa a `/traderoom` y el título a **"Worbit broker"**.
   Si sigues en `/auth/login`, lee el aviso rojo y di su texto exacto antes de
   reintentar. No reintentes a ciegas.

**Nota:** navegar directo a `/traderoom` sin sesión redirige a `/auth/login`. Toda
inspección del traderoom va *después* de confirmar el paso 6.

## Nada más entrar: cerrar TODOS los modales/onboarding

Cada ejecución estrena perfil limpio, así que aparecen **múltiples modales superpuestos**:
1. **"Worbit Nueva Era"** — tour de bienvenida con botones "Siguiente" / "Cerrar"
2. **"Mercados"** — carrusel de activos VIP (sale tras cerrar el tour)
3. Posibles onboarding adicionales ("Quiero aprender" / "Ya tengo experiencia")

**Con cualquier modal abierto no hay selector de activo, ni campos, ni cabecera pulsable.**
Intentar cambiar activo/plazo antes de cerrar todo falla silenciosamente.

### Cierre robusto (ejecutar en bucle hasta que no queden modales)
```js
// Cerrar TODOS los botones de cierre de modal visibles
const closes = [...document.querySelectorAll(
  '.ant-modal-close, .ant-modal-close-x, button[aria-label="Close"], button[aria-label="Cerrar"]')]
  .filter(e => e.offsetParent);
closes.forEach(c => c.click());
// Si quedan botones "Siguiente", avanzar
const next = [...document.querySelectorAll('button,[role=button]')]
  .filter(e => e.offsetParent && (e.textContent||'').trim() === 'Siguiente');
next.forEach(n => n.click());
```

Espera 1 s y verifica que **no quedan modales** (`[class*=modal], [role=dialog]` visibles) ni botones "Siguiente"/"Cerrar" de onboarding. Repite el bloque si persisten.

Debajo aparecen: "Cuenta real" con el saldo, "Depósito", "Operaciones", "Descubrir",
"Horario", "Valor (USD)", "Pago", y los botones ARRIBA / ABAJO.

## Si Walter pide moverse por el traderoom

### Cambiar de activo
1. Clic en el botón del activo actual, en la cabecera: `.platform-symbol-button`
   (es un DIV con role=button, tabindex=0, clases dinámicas tipo `_button_1w4n9_1`).
2. Si no abre el desplegable, clic en "Añadir activo": `button[aria-label="Añadir activo"]`
   (el selector `data-guide-add-asset` ya no existe).
3. En la lista/modal que se abre, clic en el nombre exacto del activo (p. ej. "Bitcoin (OTC)").
4. Verifica: el título de la pestaña pasa a "Bitcoin (OTC) ▼XXXXX.XX".
   El botón cabecera puede tardar en sincronizar visualmente; el título es la fuente de verdad.

### Cambiar el plazo
1. Campo "Horario" del panel derecho: `input[aria-label="Horario"]` (readonly).
2. Botones: `button[aria-label="− Horario"]` reduce, `button[aria-label="+ Horario"]`
   aumenta.
3. **El valor está en mm:ss, así que `01:00` ES un minuto** — no busques `00:01`, que
   sería un segundo y no existe. Comprobado el 4 nov 2026 recorriendo 20 ciclos en
   ambos sentidos: los únicos plazos disponibles son

   `01:00 → 05:00 → 02:00 → 01:00 → …`

   o sea **1, 2 y 5 minutos**, y `01:00` es el mínimo. Si Walter pide "un minuto",
   el objetivo es dejarlo en `01:00`; si ya está ahí, no toques nada.
4. Si tras 12 pulsaciones no aparece el valor que buscas, para y di qué valores viste.
   No sigas girando el ciclo indefinidamente.

### El "bot"
En la web **no hay** interfaz de bot ni de trading automático. La sección
"Descubrir → Script" es *"Personaliza tus análisis con scripts"*: scripts de análisis,
no carga de bots. Si Walter pide "cargar el bot", no está en esta página: pregúntale a
qué se refiere y dónde está. No inventes un flujo que no existe, y si resulta ser un
programa que opera por API, montarlo o lanzarlo es decisión suya.

## Si falla

- **"¡Escribe tu correo electrónico!"** con el campo lleno → el paso 2 no llegó al
  estado de React. Repite el paso 2 y comprueba con el 3.
- **`browser_vault fill` dice éxito pero el campo "se ve vacío"** → está bien escrito;
  no puedes leerlo (paso 4). Sigue al paso 5 y comprueba por la URL. **No repitas el
  `fill` en bucle.**
- **La bóveda se niega** (`origin_mismatch`) → no estás en `https://broker.worbit.io`.
  Vuelve a navegar; nunca escribas la contraseña a mano.
- **El navegador no arranca** ("daemon con timeouts") → es falta de memoria, no del
  sitio. Un Chromium huérfano son 11 procesos y casi 1 GB. Ejecuta
  `~/.hermes/scripts/limpiar_navegadores.py` y dile a Walter que cierre pestañas de
  Chrome. **No reintentes en bucle: cada fallo deja otro huérfano y empeora el
  siguiente intento.**

## Al terminar

Di en dos frases qué quedó hecho. No navegues por el panel ni toques nada más salvo
que Walter lo haya pedido en esa misma orden.
