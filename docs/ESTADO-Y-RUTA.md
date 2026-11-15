# FABLE — Estado real y ruta (14 nov 2026)

Documento de entrada: qué hay construido, qué falta, y una valoración sin adornos de si vamos bien.

## 1. ¿Vamos por buen camino? Respuesta honesta

**Sí en el método; no en la expectativa de que un modelo gratuito "se parezca" a Fable 5.2.**

- **Lo que sí se puede copiar de Fable 5.2 es el criterio**: comprobar antes de afirmar, separar comprobado/inferido/pendiente, corregir los
  propios errores, cambios reversibles, no dar la razón por complacer. Eso vive en archivos (identidad, SOUL, árbitro, validador, vigilancia)
  y lo carga cualquier motor. Esa parte está construida y probada.
- **Lo que no se puede copiar gratis es la capacidad**: Nemotron gratuito razona peor, es más lento (6,5 s de mediana) y no tiene garantía de
  servicio (96,4 % de disponibilidad el último día). Ningún texto de instrucciones convierte un modelo en otro. Con costo cero, Jarvis será
  **disciplinado y estable**, no brillante.
- **Lo que más dolía (esperas de 30 min, pérdida de contexto) no era del proveedor**: era de la configuración de Hermes y del código de Jarvis.
  Eso sí se arregla gratis y está listo para instalar.
- **Lo que este proyecto tiene de único** no es el modelo: es que cada cambio lleva medición, prueba, respaldo y vuelta atrás, y que el sistema se
  vigila a sí mismo y dice cuándo se equivocó. Ese es el producto.

## 1-bis. INSTALADO el 14 nov 2026, 10:25 (lo ejecutó Walter con `instalar-fable.sh`)

Verificado en real después de instalar:
- Validador v2.3 como hook de Hermes: `hermes hooks test on_session_start` → exit 0, 0 fallos.
- `config.yaml`: respaldo solo Lightning, `providers.openrouter.stale_timeout_seconds: 300`, `auxiliary.free_only: true`; sin H3 ni H4.
- Gateway reiniciado 10:25:54, `/health` 200, sin avisos nuevos en el arranque.
- Auditor de las 10:30: `ok`, `congelado: false`, sin alarmas. Los 8 cron en `ok`.
- Orden real a Hermes (10:30:38): respondió en 12 s citando la jerarquía y el criterio de FABLE del SOUL nuevo.
- Una sesión de reposo real arrancó a las 10:30 con la configuración nueva.
- B14 está en disco, pero **no en uso hasta reabrir Jarvis** (el proceso en marcha es de las 08:51).
- Respaldos: `~/.claude/backups/fable-instalacion.ultima` (y copia `fable-instalacion.20261114-1026.copia`). Deshacer: `bash ~/fable/instalar-fable.sh --deshacer`.

## 1-ter. Costo real, comprobado en el panel de OpenRouter (14 nov 2026)

Cuenta personal `ibague@icdcbarzal.org` (distinta de la de Claude; sin problema técnico). Saldo **−0,18 USD**, una sola compra de 10 USD (1 jun).
**Gasto del 16 oct al 14 nov: 0,00 USD** (2.010 peticiones, 165 M de tokens, solo Nemotron e Inkling gratis). Los 9,98 USD de los 6 meses se gastaron
antes del 16 oct en modelos de pago (Claude, Qwen, DeepSeek). Por tanto: **costo cero real demostrado para el periodo actual**; la estimación de
Hermes (0,105 USD) era errónea. Riesgo abierto: el saldo negativo puede dar errores incluso en modelos gratis (documentación oficial); recargar es decisión de Walter.

## 1-quater. DeepSeek directo (14 nov 2026)

Walter tiene 3,81 USD en DeepSeek Platform. Documentación oficial: `deepseek-flash` (V4.1-Flash-1017) y `deepseek-v4-pro`; flash cuesta 0,15/0,60 por M (fallo de caché/salida)
y 0,003 por M con caché acertada, el doble en hora punta. Con su uso medido: **~4–8 USD/mes** (estimación mía), así que 3,81 USD dan unas 2–4 semanas.
**Riesgos:** sin garantía de no entrenar con la API ni nivel sin retención → solo tareas no sensibles (nada de la Fundación, menores, clientes);
y un gasto de 13,21 USD en 30 días sin explicar en su panel. **B15** (`propuestas/B15/`): banco de 20 tareas con verificación por código y tope de gasto
(peor caso 0,02 USD flash, 0,069 pro); probado contra un servidor de mentira (8/8), **no ejecutado contra ningún proveedor real**.

## 1-quinquies. Banco B15 ejecutado (14 nov 2026, autorizado hasta 0,10 USD)

| Modelo | Aciertos (20 tareas) | Costo | Mediana |
|---|---|---|---|
| `deepseek-flash` (DeepSeek directo) | **20/20** | **0,0049 USD** | 1,4 s |
| Nemotron 3 Ultra gratuito (OpenRouter) | 18/20 (fallaron dos con restricciones de formato) | 0 | 2,9 s |

Límites honestos: 20 tareas fáciles y cortas no separan modelos con confianza (la diferencia de 2 aciertos no es estadísticamente firme); no prueba bucles largos
de agente ni contextos de 100 k+. Lo que sí muestra: DeepSeek es ~2× más rápido en este muestreo y una tarea cuesta ~0,0002 USD. Resultados en `fable/pruebas/resultados/`.

## 1-sexies. B16 — motor de Jarvis conmutable (INSTALADO por Walter el 14 nov 20:08; verificado en una sesión de prueba)

Verificado 20:09: por el mismo camino que usa Jarvis (`hermes_runs.ejecutar`, sesión `fable-prueba-motor`) respondió `deepseek-flash` vía `deepseek` en 1,9 s (5 s en total). Validador v2.4 como hook: exit 0. Falta ver una orden real en la sesión de Jarvis ya existente (podría quedar fijada al modelo anterior).


```bash
bash ~/fable/motor.sh            # estado y saldo real de DeepSeek
bash ~/fable/motor.sh deepseek   # Jarvis -> DeepSeek V4.1 Flash (de pago); pide SI
bash ~/fable/motor.sh gratis     # vuelve todo al Nemotron gratuito
```
- **Qué cambia:** solo `config.yaml`: una ruta del api_server (lo que pide Jarvis va a `deepseek-flash`), respaldo Ultra gratis → Lightning, y paciencia de 180 s
  para DeepSeek. **Cron y `hermes chat` siguen gratis.** Instala antes el validador v2.4 (proveedor «pago-autorizado» con tope).
- **Tope de gasto:** el saldo prepago (3,81 USD leídos por API el 14 nov). El chequeo de cada hora vigila el saldo real y avisa por debajo de 1 USD o si se agota.
- **Pruebas:** validador 53/53 (dos intérpretes), B16 14/14, chequeo 17/17; ida y vuelta del config exacta sobre copia.
- **NO VERIFICADO (se sabrá al instalar):** que la ruta con alias «hermes-agent» surta efecto en Hermes real (leído en su código, no ejecutado) y que la sesión
  guardada de Jarvis no fije el modelo anterior. Si no surte efecto, Jarvis sigue en gratis sin daño y hay plan B (alias propio enviado por Jarvis).
- **Privacidad (decisión de Walter):** DeepSeek no garantiza no entrenar con la API. Todo lo que se hable con Jarvis **y su historial guardado** iría a DeepSeek.
  El motor gratuito actual tampoco tiene privacidad verificada; DeepSeek añade otra jurisdicción.

## 2. Qué está en producción (aplicado y verificado antes del 14 nov)

B9 (Gemini fuera), B11 (cron reparados), B10 v2.2 (validador), B7 (salud cada hora), B8 (Canva fuera), B1 (permisos), B5 (limpiador), C3 (reposo).

## 3. Qué está construido y probado, listo para instalar con un comando

| Pieza | Qué arregla | Pruebas |
|---|---|---|
| Validador v2.3 | Conoce las 19 tareas auxiliares de Hermes; da FALLO si el proveedor pasa a «auto» | 44/44, dos intérpretes |
| B13 mínimo (H1+H2+H5) | Groq fuera del respaldo (causó la pérdida de 507 mensajes); paciencia 600→300 s; auxiliares solo gratis | 22 (4 desactivadas por usar red) |
| B2 (criterio FABLE en SOUL) | Hermes trabaja con el criterio de arriba | Instalador probado en copia: aplicar dos veces = 1 bloque; reversión exacta |
| B14 (Jarvis) | Jarvis deja de esperar sin límite: avisa al minuto y detiene la tarea a los 5 min de silencio. Árbitro delante de los permisos | 10/10 contra un Hermes de mentira, con control negativo |
| Árbitro de permisos | Niega lo prohibido, avisa del riesgo, registra todo | 15/15 |

```bash
bash ~/fable/instalar-fable.sh --ensayo     # solo analiza
bash ~/fable/instalar-fable.sh              # instala (pide escribir SI) · --deshacer lo revierte
```

**No lo instalé yo:** el control de permisos de Claude Code bloqueó el primer paso sobre `~/.hermes` porque exige su autorización directa para
tocar producción. El instalador es esa autorización: lo ejecuta usted.

## 4. Lo que solo usted puede hacer

1. Ejecutar el instalador y reabrir Jarvis.
2. Mirar `openrouter.ai/activity` y el saldo: es lo único que confirma que el costo real fue cero.
3. Crear una clave de OpenRouter con límite de crédito y ponerla en `~/.hermes/.env` (protección que no depende de Hermes).
4. Decidir sobre `DEEPSEEK_API_KEY` y las claves de Gemini en `.env`.
5. B12 (reloj): `timedatectl set-local-rtc 0`, si el equipo no arranca también Windows.

## 5. Lo que no está hecho y por qué

| Cosa | Por qué |
|---|---|
| Compresión de contexto (H3) | Riesgo real de perder continuidad; falta medir la calidad del resumen (exige llamadas) |
| Segundo respaldo de otro fabricante | Falta medir velocidad y estabilidad (exige llamadas) |
| Menos reintentos internos (`HERMES_STREAM_RETRIES`) | Toca el servicio; el auditor lo tomaría como cambio grave. Queda propuesto |
| Carril de voz simple por Groq | Diseño de memoria compartida sin resolver |
| Prueba real de B14 con Jarvis en marcha | Necesita reabrir Jarvis; solo está probado contra un Hermes de mentira |
| Forma real del evento de permiso de Hermes | Nunca capturé uno real; el árbitro usa los campos que ya lee Jarvis |

## 6. Modelos de pago: comparación con evidencia independiente (14 nov 2026)

**Corrección:** dije que DeepSeek estaba vetado por Walter. No es así: «Nunca DeepSeek» solo está en el prompt del cron `sesion-reposo`
(30 oct) y no es regla suya. DeepSeek compite en igualdad.

Fuentes: Artificial Analysis Intelligence Index (artificialanalysis.ai/leaderboards/models, leído hoy), tabla agéntica de BenchLM
(benchlm.ai/agentic, verificada el 13 nov, 21 pruebas de herramientas y agentes) y precios del catálogo público de OpenRouter.
Costo mensual = cálculo propio con el uso medido (178 M de tokens de entrada y 0,78 M de salida en 18 días); rango «con caché al 95 % – sin caché».
**No es una factura** y subestima a los modelos que gastan muchos tokens de razonamiento.

| Modelo | Índice AA | Agéntico | Entrada / salida por M | Costo al mes con su uso |
|---|---|---|---|---|
| **Claude Fable 5.2** (n.º 1 en ambas) | 65 | 91 | $8 / $40 | 227 – 2.425 USD |
| Gemini 4 Carbon (n.º 2) | 60 | 84,6 | $2 / $10 | 71 – 606 USD |
| Claude Opus 5.5 | 59 | 83,9 | $4 / $20 | 142 – 1.213 USD |
| Gemini 4 Hydrogen | 54 | — | $1,5 / $7,5 | 53 – 455 USD |
| **Claude Haiku 5.5** | 36 | 60,1 | $0,10 / $0,50 | 5 – 30 USD |
| **DeepSeek V4.1 Flash** | 33 | 61,2 | $0,05 / $0,20 | 1 – 15 USD |
| Qwen 3.8 Flash | 29 | 60,7 | $0,15 / $0,47 | 7 – 45 USD |
| GLM 5.3 Flash | 28 | 56,7 | $0,04 / $0,08 | 9 – 12 USD |
| MiniMax M3 (pedido por Walter, 14 nov) | 19 | 38,6 (puesto 75) | $0,30 / $1,20 | 23 – 91 USD |
| MiniMax M3.1 Flash (su versión nueva) | 29 | 54,3 | $0,15 / $0,60 | 7 – 45 USD |
| Nemotron 3 Ultra (el actual, gratis) | — | **24,6** (puesto 113 de 135) | 0 | 0 |
| Nemotron 3.5 Lightning (respaldo actual) | — | **15,9** (puesto 126) | 0 | 0 |

Lectura: (1) el mejor del mundo es Fable 5.2 y con este uso no es pagable; (2) en el rango de 5–30 USD, Haiku 5.5 y DeepSeek V4.1 Flash están
**empatados** dentro del margen de error (uno gana por 3 puntos en un índice, el otro por 1 en el otro); DeepSeek es más barato por token y da el
primer token antes (45 s frente a 177 s a esfuerzo máximo), Haiku gasta menos por tarea ($0,41 frente a $0,60 en el índice AA);
(3) el motor gratuito actual está al fondo de la tabla agéntica: cualquiera de los dos lo multiplica por ~2,5.
Pendiente de verificar antes de pagar: privacidad de cada vía, que la caché funcione en Hermes, y una prueba propia de 20 tareas reales.

## 6-bis. Texto anterior (sustituido por la tabla de arriba)
 (decisión suya; hoy la regla es costo cero)

Precios del catálogo público de OpenRouter (14 nov 2026), por millón de tokens:

| Modelo | Entrada | Salida | Caché | Ventana |
|---|---|---|---|---|
| **Claude Haiku 5.5** | $0,10 | $0,50 | $0,01 | 1 M |
| GLM 5.3 Flash | $0,04 | $0,08 | $0,03 | 1 M |
| Qwen 3.8 Flash | $0,15 | $0,47 | $0,016 | 1 M |

- **Recomendación: Claude Haiku 5.5 solo para Jarvis** (lo interactivo), y lo gratuito para el trabajo de fondo. Es de la misma familia que Fable:
  es lo que más se le parecería de verdad en criterio y en uso de herramientas.
- **Costo estimado con su uso medido** (178 M de tokens de entrada y ~0,8 M de salida en 18 días): entre **5 USD/mes** (si la caché funciona como hoy,
  95 %) y **30 USD/mes** (sin caché). Es una estimación mía a partir de registros y precios de lista; **no verificada** con una factura.
- **Tope duro**: una clave de OpenRouter con límite de crédito (por ejemplo 5 USD/mes). Al agotarse, OpenRouter rechaza las peticiones (documentado).
- Por verificar antes: términos de privacidad de la vía de pago y que la caché de Hermes funcione con ese modelo.
- **Sin costo adicional ya existe una vía**: su plan de Claude es el motor de FABLE cuando trabaja conmigo aquí. Lo difícil se piensa aquí; Hermes ejecuta.
