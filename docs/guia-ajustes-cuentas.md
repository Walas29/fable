# Guía: ajustes de privacidad en sus cuentas

Fecha: 13 nov 2026. Estos tres ajustes los hace usted: FABLE no entra a cuentas ni cambia ajustes.
Tiempo: unos 5 minutos. Ninguno cuesta dinero.

**Qué está comprobado y qué no:** las direcciones y lo que hace cada ajuste salen de la documentación
oficial leída hoy (fuentes al final). El **nombre exacto de cada interruptor no está en esa
documentación**: lo describo por su función. Si lo que ve no coincide, no cambie nada y dígamelo.

## 1. Groq — retención cero (hágalo primero: no tiene riesgo)

1. Entre a `https://console.groq.com/settings/data-controls` (página "Data Controls").
2. Active la retención cero de datos (Zero Data Retention) para toda la organización.
3. Qué debe aparecer: el ajuste queda activado al recargar la página.

- Quién puede: cualquier cliente, en cualquier plan; lo cambia el administrador de la organización.
- Qué deja de funcionar: solo el procesamiento por lotes y el ajuste fino de modelos. Hermes no usa
  ninguno de los dos. El chat y la transcripción de audio siguen igual.

## 2. Claude — uso de sus conversaciones para entrenar

1. Entre a `https://claude.ai/settings/data-privacy-controls` (Ajustes → Privacidad).
2. Busque el ajuste de mejora del modelo con sus conversaciones y desactívelo.
3. Qué debe aparecer: el ajuste queda desactivado al recargar.

- Aplica a su plan Pro, incluido Claude Code (las sesiones de código cuentan como conversaciones).
- No cambia límites ni funciones.

## 3. OpenRouter — no usar proveedores que entrenan (tiene un riesgo: léalo antes)

1. Entre a `https://openrouter.ai/settings/privacy`.
2. Hay ajustes separados para modelos de pago y para modelos gratis. Desactive el permiso de
   entrenamiento en los dos.
3. Qué debe aparecer: los dos ajustes quedan desactivados al recargar.

**Riesgo:** con ese ajuste, OpenRouter deja de enviar sus peticiones a proveedores que entrenan. Si el
modelo gratis que usa Hermes (`nvidia/nemotron-3-ultra-550b-a55b:free`) solo lo ofrece un proveedor que
entrena, Hermes dejará de poder usarlo. La documentación no dice qué pasa en ese caso; es una
inferencia mía. Hermes no se quedaría sin servicio: caería a Groq, que es su primer respaldo.

**Cómo comprobarlo justo después del cambio** (no gasta dinero; usa una petición del cupo gratis):

```bash
hermes chat --query-file <(echo "Responde solo: ok") --oneshot -Q
```

- Si responde "ok" con normalidad: el modelo principal sigue disponible.
- Si tarda o el registro muestra que cayó al respaldo: avíseme. Las opciones serían dejar Groq como
  principal o volver a permitir el ajuste solo para modelos gratis.

## Después

Dígame qué ajustes hizo y yo actualizo `docs/proveedores-modelos.md` (hoy figuran como "por confirmar").

## Fuentes

- openrouter.ai/docs/features/privacy-and-logging
- console.groq.com/docs/your-data
- privacy.claude.com/en/articles/10023580-is-my-data-used-for-model-training
