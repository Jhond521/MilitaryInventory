# ADR-0009: Separación por módulos (SIGA / Log de Inteligencia) y fotos en un bucket privado

- **Fecha**: 2026-12-01
- **Estado**: Aceptada
- **Decide**: John Cuervo. El usuario confirmó las decisiones en el issue #38 el 2026-12-01.

## Contexto

Issue #38 (RF-28, RF-29): David pide un módulo nuevo, el **Log de Inteligencia**. Sirve para
registrar a las personas que pasan por la unidad: cédula, nombres, celular, procedencia,
destino, foto, y fecha y hora automáticas.

Cada usuario tiene acceso a SIGA, al log o a ambos. Quien tiene un solo módulo no debe ver
**absolutamente nada** del otro. David, como administrador, ve los dos. Además, preguntó dónde
guardar las fotos sin que el almacenamiento resulte costoso.

## Decisiones

### 1. El módulo es un campo del usuario, separado del rol

- `User.modulos` puede valer `SIGA`, `INTELIGENCIA` o `AMBOS`.
- El rol (ADMIN, ENLACE o CONSULTA) sigue rigiendo solo dentro de SIGA.
- Un ADMIN siempre queda en `AMBOS`: lo fuerza `User.save()`.
- Dentro del log no hay roles: todo el que tiene el módulo registra y consulta. La única
  excepción es corregir los datos de una persona, que solo puede hacer un ADMIN.

### 2. El aislamiento se aplica por prefijo de ruta, en un middleware

`apps.accounts.middleware.ModuloMiddleware` decide así:

- `/inteligencia/` exige el módulo de Inteligencia.
- Las rutas compartidas no exigen módulo: login, logout, mi cuenta, contraseña, `/modulo/`,
  PWA, health y static.
- Todo lo demás es SIGA y exige el módulo SIGA.

**Por qué así:** depender de que cada una de las ~50 vistas de SIGA tenga un decorador más
deja abierta cualquier vista nueva que se olvide. El middleware cierra el módulo completo, y
un test recorre todas las rutas con nombre de los dos `urls.py`.

**Consecuencias:**

- Las vistas mantienen sus propios decoradores de rol.
- La única excepción es `GET /` para un usuario solo de Inteligencia: se redirige a
  `/inteligencia/`, porque es el `start_url` de la PWA.
- El módulo activo se guarda en la sesión solo para pintar el encabezado y la navegación. No
  es un permiso.

### 3. Exención de la lista de correos

Un usuario sin el módulo SIGA no entra a nada de SIGA y lo crea un ADMIN. Por eso queda
exento de `AUTHORIZED_EMAILS`, igual que el rol CONSULTA (RF-25). La exención se decide con
lo guardado en la base, después de validar la contraseña. Un ENLACE o un ADMIN con SIGA sigue
necesitando estar en la lista.

### 4. Fotos en un Railway Storage Bucket privado, servidas por Django

| Opción | Costo | Por qué sí o por qué no |
|---|---|---|
| **Railway Storage Bucket** (elegida) | US$0,015/GB-mes; salida y operaciones gratis | Compatible con S3 y privado. Vive en el mismo proyecto de Railway. |
| Railway Volume | US$0,15/GB-mes | Cuesta 10 veces más. Queda atado a un solo servicio y complica los despliegues. |
| Cloudflare R2 | US$0,015/GB-mes | Mismo precio, pero suma otro proveedor y otra cuenta. |
| AWS S3 | US$0,023/GB-mes + salida | Más caro. |

- Cada foto se redimensiona en el servidor (`apps/inteligencia/fotos.py`) a un máximo de
  1280 px y se guarda como JPEG con calidad 80. Así queda entre ~100 y 300 KB y pierde el
  EXIF, incluido el GPS.
- Se guarda **una foto por persona**, no una por paso. Con 10.000 personas son unos 2–3 GB,
  es decir, unos US$0,03–0,05 al mes.
- El nombre del archivo es un UUID. La cédula nunca aparece en la ruta del archivo.
- La foto **no** tiene URL pública. La vista `inteligencia:persona_foto` la sirve después de
  comprobar el módulo. En el bucket queda `default_acl=None` y `querystring_auth=True`.
- Sin las variables del bucket, el almacenamiento cae a `FileSystemStorage` (`media/`). Eso
  solo sirve para desarrollo local: en Railway el disco del contenedor se borra en cada
  despliegue.

## Consecuencias

- Los modelos `Persona` y `Paso` viven en `apps/inteligencia/`, no en `inventory`. Por eso no
  van en `MODELOS_RESPALDO`: el respaldo en Excel (RF-26/RF-27) **no** incluye el log, y las
  fotos no caben en un Excel. Respaldar el log queda para otro ticket.
- Las migraciones `accounts.0003` y `accounts.0004` cambian la versión de la base que lleva el
  respaldo. Los respaldos exportados antes de este cambio ya no se pueden reestablecer, porque
  RF-27 rechaza otras versiones. Conviene exportar uno nuevo después del despliegue.
- Un `Paso` no es un `Movimiento` y **no** se mezcla en `_mezclar_por_fecha()`, para no romper
  el aislamiento.
- Antes de desplegar, hay que crear un bucket para dev y otro para prod, y enlazar sus
  variables en el servicio web correspondiente (ver `.env.example`).
- Los datos son personales (Ley 1581 de 2012). La política de retención (P-12) está pendiente
  de que David la decida. Hasta entonces, nada se borra.
