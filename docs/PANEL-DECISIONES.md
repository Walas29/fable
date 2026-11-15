# Panel de decisiones de Walter — estado al 13 nov 2026, 07:30

Todo lo que necesita su sí, en el orden que recomiendo. Cada propuesta está preparada y probada
sobre copias. Para aplicar una basta con decirme "aplica Bx".
Antes de cada una compruebo que Hermes esté ocioso. Si algo sale mal, cada una tiene su comando para deshacerla.

| # | Qué | Por qué ahora | Riesgo | Requiere reinicio |
|---|---|---|---|---|
| ✅ | **B11 APLICADO 13 nov 07:49** (auditor `ok` 07:50) reparar `auditor` y `revision-diaria` | **El auditor no vigila nada desde el 12 nov 12:40**. Lo causó mi A6 | Bajo: cambio de import; resultado idéntico comprobado | No |
| 2 | **B12** reloj (`timedatectl set-local-rtc 0`) | Cada arranque, unas 5 h sin cron de vigilancia ni limpieza | Solo si en este equipo arranca Windows | No |
| ✅ | **B10 APLICADO 13 nov 10:52** validador v2.2 | La v1 no valida de verdad y su ayuda dice cosas falsas | Bajo; no toca `config.yaml` | No |
| ✅ | **B7 APLICADO 13 nov 10:53** (1.er aviso real 11:00) salud FABLE cada hora → Jarvis | Que un fallo como el de B11 avise solo (hoy lo detectaría como CRÍTICO) | Bajo; sin modelo, costo cero | No |
| 5 | **B8** desactivar MCP canva (o usted ejecuta `hermes mcp login canva`) | Falla cada ~5 min | Bajo | Gateway |
| 6 | **B1** permisos 777 de skills | Higiene; hoy no es explotable | Mínimo | No |
| — | B2 (FABLE en el SOUL) | Primero, prueba de Nivel 2 en el sandbox | — | — |
| — | B3 (STT local) | **Aplazado**: faster-whisper ya no está instalado; valor bajo | — | — |
| — | B4, B5, B6 | Preparados desde el 12 nov; menor prioridad | — | — |

## Comandos
```bash
FABLE_B11_OK=1 bash ~/fable/propuestas/B11/b11.sh --aplicar
hermes cron run d35fc1f2ca80            # confirma B11 sin esperar (auditor)
timedatectl set-local-rtc 0             # B12: lo ejecuta usted
FABLE_B10_OK=1 bash ~/fable/propuestas/B10/b10.sh --aplicar
FABLE_B7_OK=1 bash ~/fable/propuestas/B7/b7.sh --aplicar
FABLE_B8_OK=1 bash ~/fable/propuestas/B8/b8.sh --aplicar   # + reinicio del gateway + comun/aceptar_config.py
FABLE_B1_OK=1 bash ~/fable/propuestas/B1/permisos-b1.sh --aplicar
```

## Decisiones (sin script)
- **C3:** reanudar `sesion-reposo` (`hermes-reanudar`). Recomiendo hacerlo **después** de B11 y B7: así hay vigilancia antes de devolverle autonomía a Hermes.
- **Ajustes de sus cuentas:**
  - OpenRouter: opt-out de entrenamiento (quita 2 AVISOS del validador).
  - Groq: Zero Data Retention.
  - Claude: ajuste de entrenamiento.
- **`DEEPSEEK_API_KEY`** en `~/.hermes/.env`: es de un proveedor de pago y ninguna ruta la usa. ¿La retiro? Es Nivel 3 y la quitaría usted.
- **Nivel 2:** probar Hermes dentro del sandbox (necesario para B2).

## Lo que reconozco como error mío en esta etapa
- A6 (12 nov) rompió el auditor y `revision-diaria` (B11). Debí revisar todos los cron después de ese incidente.
- `--aceptar` en B9 borró la marca `congelado`. B11 la restaura, y `comun/aceptar_config.py` evita que se repita.
- 4 entradas mías en el log real del validador (13 nov 06:23).

## Estado al 13 nov 17:10

- ✅ **B8** aplicado 17:04 (Canva desactivado; rollback: `b8.sh --revertir ~/.claude/backups/config.yaml.20261113-170453.pre-B8` + reinicio + `aceptar_config.py`).
- ✅ **B1** aplicado 17:05 (rollback: `permisos-b1.sh --revertir <snapshot en ~/.claude/backups/permisos-hermes-*.txt>`).
- ✅ **B5** instalado 17:06 (rollback: copiar `~/.claude/backups/limpiar_navegadores.py.20261113-170658.pre-B5` a `~/.hermes/scripts/limpiar_navegadores.py`).
- ✅ **C3** `sesion-reposo` reanudada 15:23, entrega a local desde 17:01. Falta ver la primera sesión real.
- Pendientes: B12 (Walter), B2, B4, B6.
- **B4** preparado 17:24: `propuestas/B4/b4.sh` + 4 pruebas (con el Python de Jarvis), probado en copia con vuelta atrás. Solo cambia `hermes_cliente.py` de Jarvis; entra en el siguiente arranque de Jarvis. Mientras `hermes.env` conserve su clave, no cambia nada.
- **B6** preparado 17:25: `propuestas/B6/b6.sh` mueve solo `~/jarvis_voz.py` viejo. **Corrección:** el venv `~/.openjarvis/.venv` lo usa el comando `jarvis` y ocupa 390 MB (no 1 GB): recomiendo NO tocarlo.

## B13 — motor de IA (preparado 13 nov 20:25, esperando su autorización)

- Paquete completo en `propuestas/B13/` y `docs/B13-motor-ia-propuesta.md`. Orden si autoriza: validador v2.3 (`b10.sh`) → `b13.sh --aplicar` → usted reinicia el gateway con Hermes ocioso → `aceptar_config.py`.
- Decisión abierta: segundo proveedor (Cerebras, cuenta suya) o solo OpenRouter.

## 14 nov — todo listo en un instalador

- `bash ~/fable/instalar-fable.sh` instala: validador v2.3, B13 mínimo (H1+H2+H5), B2 (criterio FABLE en SOUL) y B14 (Jarvis: plazo de silencio + árbitro). `--ensayo` solo analiza; `--deshacer` revierte.
- Estado y valoración: `docs/ESTADO-Y-RUTA.md`.
- Suyo: ejecutar el instalador, reabrir Jarvis, panel de OpenRouter, clave con límite, `DEEPSEEK_API_KEY`, B12.
- ✅ **14 nov 10:25: instalado por Walter** (validador v2.3, B13 mínimo, B2, B14) y verificado: hook ok, gateway 200, auditor ok, Hermes responde en 12 s con el criterio de FABLE. Falta: reabrir Jarvis para que cargue B14.
- ✅ **Costo real comprobado en el panel (14 nov):** 0,00 USD del 16 oct al 14 nov. Saldo −0,18 USD (riesgo de errores en modelos gratis; recargar lo decide Walter). Cuenta ibague@icdcbarzal.org.
- ⏳ **B16 (motor DeepSeek para Jarvis)** preparado el 14 nov: `bash ~/fable/motor.sh deepseek` (vuelve con `gratis`). Decisión de Walter: privacidad y gasto del saldo prepago.
- ✅ **14 nov 20:08–20:20:** motor de Jarvis = DeepSeek V4.1 Flash (instalado por Walter, verificado en su sesión real) y criterio FABLE v3 en el SOUL. Volver a gratis: `bash ~/fable/motor.sh gratis`.
