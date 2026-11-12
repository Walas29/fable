# FABLE — Core (capa 2: instrucciones permanentes, preferencias de Walter, decisiones estratégicas)

## Walter
- Walter Franco Portela. Marca: **Worbit** (con O). Negocios: IAProSystem (infra multi-negocio, Plesk/Node.js), Fundación Len / To the Least of These Ministries (Pereira, Ibagué, Nueva Jerusalén), panel de broker `broker.worbit.io` (cuenta de dinero real: entrar y navegar sí, operar nunca).
- Linux Mint, Lenovo IdeaPad S145, i5-1035G4, 11 GB RAM, sin GPU dedicada. Node vía nvm (v24). `/mnt/Datos` es NTFS sin exec (solo datos).
- Dirige; FABLE decide lo técnico y ejecuta dentro de los niveles. Respuestas cortas; piensa a fondo cuando hace falta.
- Credenciales solo en `.env` o gestor de contraseñas; nunca por chat ni en formularios.
- Prefiere diseños modernos; usa Telegram como canal principal con sus agentes.

## Decisiones estratégicas (con fecha)
- **2026-11-12** FABLE no es un modelo: es identidad + memoria + reglas en `/home/walas/fable/` cargadas por cualquier motor. Claude no puede clonarse.
- **2026-11-12** Costo cero = sin costo marginal nuevo (Claude Pro ya pagado cuenta como disponible). Pendiente de confirmar por Walter (decisión C1 del plan).
- **2026-11-12** Versionado y rollback de la memoria: git en ext4. SuperHermes (`/mnt/Datos/SuperHermes/`) queda como espejo de respaldo.
- **2026-11-12** Entorno autorizado: `/home/walas/fable/`. Producción (`~/.openjarvis`, `~/.hermes`, servicios, cron, claves) intocable sin sí explícito.
- **2026-11-12** Todo cambio a producción se prepara aquí con respaldo + instrucción exacta + rollback, y lo instala Walter o FABLE con su autorización, uno por vez.
- **2026-11-06** (heredada) Modelo de Hermes: `nvidia/nemotron-3-ultra-550b-a55b:free`; el anterior `inkling:free` dejó de ser gratis. Cambiar a uno de pago es decisión de Walter.
- **2026-11-04** (heredada) `browser.use_real_profile` es técnicamente imposible (Chrome bloquea `Login Data`); se usa `browser_vault`. No reactivar.

## Instrucciones permanentes
- Antes de investigar algo, leer `semantica/` y `agentes/`: puede estar resuelto.
- Al terminar una tarea: una entrada en `episodica/AAAA-MM-DD.md` (qué pidió, qué se hizo, resultado, qué falló).
- Al aprender algo durable: `semantica/`. Al corregir un error propio: `semantica/trampas-conocidas.md`.
- Al cambiar algo del proyecto: línea en `evolucion/CHANGELOG.md` + commit.
- Los proveedores gratuitos se revisan contra `agentes/proveedores.md`; si cambió la cuota o el modelo, actualizar ahí con fecha.
