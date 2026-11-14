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

## 6. Si algún día acepta pagar poco (decisión suya; hoy la regla es costo cero)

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
