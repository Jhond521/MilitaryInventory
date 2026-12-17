# Backlog — SIGA

Derivado de `docs/PRD.md`. Cada historia apunta al requerimiento que la origina.

**Convención de estado**: `Pendiente` → `En curso` → `Hecho`.

> Estado del scaffold: el modelo de dominio, el usuario por correo con roles, la
> lista blanca de correos, la siembra de datos maestros y el panel de
> administración de Django ya están construidos y con tests. Las historias
> marcadas ✅ quedaron cubiertas por el esqueleto inicial; el resto está pendiente.

## Fase 1 — v1 (MVP)

### Épica E-01 — Acceso y usuarios

Controlar quién entra y qué puede hacer.

#### H-01 — Usuario por correo con dos roles ✅

- **Requerimiento**: RF-01
- **Estado**: Hecho (scaffold)
- **Historia**: Como comandante, quiero que cada usuario tenga correo y un rol (administrador/enlace).
- **Criterios de aceptación**:
  - [x] Modelo `User` con login por correo y campo `role` (ADMIN/ENLACE).
  - [x] Pantalla para crear/editar usuarios y asignar rol.
- **Actualización (ADR-0004)**: la gestión de usuarios se reconstruyó en
  `apps/accounts/views.py` (`usuario_list`/`_crear`/`_editar`/`_restablecer_password`,
  `UsuarioForm` en `apps/accounts/forms.py`) — solo ADMIN, enlazada desde "Ajustes". El
  login/logout/cambio de contraseña propios (antes del `AdminSite`) también viven ahí,
  sobre las vistas genéricas de `django.contrib.auth.views`.
- **Mejora post-E2E**: `usuario_editar` bloquea que un ADMIN se quite a sí mismo el rol o
  se desactive — con 6 usuarios en total (y sin el admin de Django como red de
  seguridad), eso podía dejar a todos sin nadie que gestione usuarios. Sí puede hacerlo
  sobre *otro* administrador.

#### H-02 — Lista blanca de correos ✅

- **Requerimiento**: RF-01
- **Estado**: Hecho (scaffold)
- **Criterios de aceptación**:
  - [x] `AllowlistModelBackend` rechaza correos fuera de `AUTHORIZED_EMAILS`.
  - [x] Test que verifica correo autorizado (pasa) y no autorizado (rechazado).

#### H-03 — Permisos por rol en la interfaz ✅

- **Requerimiento**: RF-01, RF-10
- **Estado**: Hecho
- **Historia**: Como comandante, quiero que el rol enlace solo vea/busque y registre movimientos, sin tocar datos maestros.
- **Criterios de aceptación**:
  - [x] El rol enlace no puede crear/editar compañías, depósitos, tipos, usuarios ni dar altas/bajas.
  - [x] El rol enlace sí puede registrar entregas y devoluciones.
- **Notas técnicas**: `apps/accounts/admin_mixins.py` define los gates por rol (no grupos/permisos
  de Django — con solo 2 roles fijos, comprobar `user.role` directamente es más simple y evita
  depender de `auth.Permission`/grupos que este proyecto nunca asigna):
  - `ViewOnlyForEnlaceMixin` (Unidad, Compañía, Depósito, Pelotón, Soldado, Tipo de armamento,
    Campo personalizado, Armamento, Movimiento, Existencia): cualquier usuario autorizado ve;
    solo Administrador agrega/edita/borra.
  - `MovimientoRegistrableMixin` (Préstamo): agregar también es "registrar un movimiento"
    (RF-15) — ambos roles pueden; editar/borrar sigue siendo solo Administrador.
  - `AdminOnlyMixin` (Usuarios): Enlace ni siquiera ve la sección — gestión de cuentas es
    sensible y el PRD no pide que Enlace la vea.
  - Las acciones de entrega/devolución de `ArmamentoAdmin` (H-09) se validan contra
    `has_view_permission`, no `has_change_permission` — RF-10 autoriza a Enlace a registrar
    movimientos aunque no tenga permiso de edición sobre Armamento; Django ya sirve el
    detalle de solo lectura cuando hay `view` pero no `change`.
  - Al implementar esto se corrigieron dos brechas reales: `has_module_permission` (por
    defecto usa permisos reales de Django, que este proyecto nunca asigna, así que ocultaría
    toda la app hasta a un Administrador no-superusuario) se sobreescribió con la misma
    lógica de rol; y `PrestamoAdmin` pedía elegir "usuario" en una lista al registrar un
    préstamo — ahora se asigna solo con `request.user` (RNF-03).
  - **Supuesto**: "datos maestros" se interpretó en sentido amplio (incluye Soldado y
    Pelotón, agrupados como tal en la Épica E-02 del backlog, aunque el PRD no los nombra
    en la lista literal de RF-01/sección 3) — a confirmar con David si Enlace necesita poder
    reasignar el pelotón de un soldado directamente (cambia con frecuencia, S-8).
  - **Actualización (T-06/H-17, luego ADR-0004)**: el admin de Django se retiró por
    completo — toda la app, incluidos login y datos maestros, vive en la superficie móvil.
    `apps/accounts/admin_mixins.py` (mixins de `ModelAdmin`) se reemplazó por
    `apps/accounts/permissions.py` (`es_administrador`/`usuario_autorizado` + decoradores
    `requiere_admin`/`requiere_autorizado` para vistas función, `UserPassesTestMixin` para
    las CBV de `apps/inventory/crud.py`) — mismas reglas de rol, expresadas para vistas
    normales en vez de `ModelAdmin`.

### Épica E-02 — Datos maestros

Compañías, depósitos, tipos y soldados.

#### H-04 — CRUD de compañías, depósitos y tipos ✅

- **Requerimiento**: RF-03, RF-04, RF-05
- **Estado**: Hecho
- **Criterios de aceptación**:
  - [x] Modelos y CRUD para Compañía, Depósito y TipoArmamento; se pueden crear nuevos.
- **Actualización (ADR-0004)**: el admin de Django se retiró por completo; el CRUD ahora
  vive en `apps/inventory/crud.py` (`ListView`/`CreateView`/`UpdateView`/`DeleteView`
  genéricas de Django + `templates/inventory/master_*.html`, reusadas también por Pelotón
  y CampoPersonalizado) — accesible desde "Ajustes" en el header. Solo ADMIN
  añade/edita/borra (RF-01), cualquiera ve.
- **Mejora post-E2E**: borrar un registro referenciado por otro (p.ej. una compañía con
  pelotones — todas las FK de datos maestros son `on_delete=PROTECT`) reventaba con un
  `ProtectedError` sin capturar (500). `MasterDeleteView.form_valid()` ahora lo atrapa y
  muestra un mensaje claro en vez de la página de confirmación. Se probó borrando
  compañías, tipos y depósitos con dependientes.

#### H-05 — Siembra de datos iniciales ✅

- **Requerimiento**: RF-03, RF-04, RF-05
- **Estado**: Hecho (scaffold)
- **Criterios de aceptación**:
  - [x] `seed_initial` crea 1 unidad, 7 compañías, 2 depósitos y 23 tipos, de forma idempotente.

#### H-06 — Registro de soldados ✅

- **Requerimiento**: RF-06
- **Estado**: Hecho
- **Criterios de aceptación**:
  - [x] Soldado con apellidos/nombres y una sola compañía; no es usuario.
- **Actualización (ADR-0004)**: alta/edición propias (`inventory:soldado_crear`/
  `_editar`, `SoldadoForm` en `forms.py`) enlazadas desde la pantalla de Soldados —
  solo ADMIN, mismo criterio que el resto de datos maestros.
- **Mejora post-E2E**: faltaba borrar un soldado (el admin retirado sí lo permitía).
  `inventory:soldado_borrar` lo agrega, con el mismo manejo de `ProtectedError` que el
  CRUD genérico (`_borrar_protegido()` en `views.py` — reusado también por
  `existencia_borrar`, que tenía el mismo hueco).

### Épica E-03 — Armamento y movimientos

El corazón del sistema.

#### H-07 — Alta de armamento con serie ✅

- **Requerimiento**: RF-07
- **Estado**: Hecho
- **Criterios de aceptación**:
  - [x] Arma con serie única, tipo y compañía; ubicación por defecto "en depósito".
  - [x] Validación de coherencia ubicación/soldado/depósito en `clean()`.
- **Actualización (ADR-0004)**: pantalla propia `inventory:armamento_crear`
  (`ArmamentoCrearForm` en `forms.py`, restringe `tipo` a `control=SERIE` y fija
  `ubicacion=DEPOSITO`) — botón "+ Añadir" en Inventario, solo ADMIN.

#### H-08 — Selección de compañía de trabajo ✅

- **Requerimiento**: RF-02
- **Estado**: Hecho
- **Historia**: Como usuario, al ingresar elijo la compañía con la que trabajo y los listados se filtran a ella.
- **Criterios de aceptación**:
  - [x] Selector de compañía tras el login; contexto guardado en sesión.
  - [x] Listados de inventario y soldados filtrados por el contexto; se puede cambiar sin cerrar sesión.
- **Notas técnicas**: `CompaniaContextMiddleware` (`apps/inventory/middleware.py`) manda a
  `/compania/` (`apps/inventory/views.py::elegir_compania`) a quien no tiene compañía en
  sesión; `CompaniaContextoMixin` (`admin.py`) filtra por defecto el changelist de
  Armamento y Soldado. Header ("Compañía: X — ver todas — cambiar compañía") vía
  `templates/admin/base_site.html` + `context_processors.compania_actual`. Es solo un
  valor por defecto (S-2): "ver todas" y el filtro explícito de compañía lo desactivan.
- **Actualización (T-06/H-17)**: el selector de compañía (`/compania/`) sigue igual, pero
  ahora redirige por defecto a la nueva pantalla de Inventario (`inventory:armamento_list`,
  en `/`) en vez de al admin — el admin se movió a `/admin/` (ADR-0003). El badge de
  compañía y el enlace "cambiar compañía" también viven en el header de la nueva UI móvil
  (`templates/inventory/base_mobile.html`), no solo en el admin.

#### H-09 — Entregar y devolver con historial ✅

- **Requerimiento**: RF-10
- **Estado**: Hecho (vía acciones del admin)
- **Historia**: Como administrador o enlace, entrego un arma a un soldado y la recibo de vuelta, dejando rastro.
- **Criterios de aceptación**:
  - [x] Acción de entrega (depósito → mano) validando que el soldado sea de la compañía del arma.
  - [x] Acción de devolución (mano → depósito).
  - [x] Cada acción crea un `Movimiento` con usuario y fecha/hora.
- **Notas técnicas**: `Armamento.entregar()`/`.devolver()` (transaccionales, en `models.py`) hacen el
  cambio de ubicación y crean el `Movimiento`; expuestos como acciones masivas del admin
  ("Entregar a un soldado" / "Devolver a depósito") con una página intermedia
  (`templates/admin/inventory/armamento/`) para elegir soldado/depósito y observación.
  Falta una pantalla guiada propia (H-08…H-11) y el filtrado de permisos por rol (H-03).
- **Actualización (T-06/H-17)**: pantallas guiadas propias añadidas —
  `inventory:armamento_entregar` (`templates/inventory/armamento_entregar.html`, flujo de
  3 pasos Arma → Soldado → Confirmar) e `inventory:armamento_devolver`
  (`templates/inventory/armamento_devolver.html`, un solo paso). Ambas llaman a
  `Armamento.entregar()`/`.devolver()` igual que las acciones del admin — no duplican la
  lógica, solo dan una UI mobile-first propia. Las acciones del admin (`entregar_view`/
  `devolver_view`) siguen existiendo tal cual, para operar por lote desde `/admin/`.

#### H-10 — Baja de armamento ✅

- **Requerimiento**: RF-11
- **Estado**: Hecho (vía acción del admin)
- **Criterios de aceptación**:
  - [x] Solo administrador; registra motivo (dañada/perdida/robada) y fecha.
  - [x] El arma sale del inventario activo pero conserva su historial.
- **Notas técnicas**: `Armamento.dar_de_baja(motivo, fecha, usuario, observacion="")` (transaccional,
  en `models.py`) marca `estado=BAJA` y crea un `Movimiento` tipo BAJA (RNF-03) — funciona sin
  importar si el arma está en mano o en depósito, a diferencia de entregar/devolver. `clean()`
  exige motivo y fecha siempre que `estado=BAJA` (aunque se edite por el form crudo del admin,
  no solo por esta acción), y `entregar()` ahora rechaza un arma que no esté `ACTIVO`. Expuesta
  como acción masiva del admin ("Dar de baja") con página intermedia
  (`templates/admin/inventory/armamento/dar_de_baja.html`); a diferencia de H-09, esta acción
  declara `permissions=["change"]` para que ni siquiera aparezca en el desplegable de Enlace
  (RF-11 es "solo administrador", no ambos roles como RF-10).
- **Actualización (ADR-0004)**: pantalla propia `inventory:armamento_baja`
  (`templates/inventory/armamento_baja.html`, mismo estilo que Devolver), enlazada como
  botón de "zona de peligro" desde `armamento_editar` — sigue siendo `@requiere_admin`
  (Enlace ni la ve ni puede llamarla directamente, RF-11).

#### H-11 — Búsqueda global por cualquier dato ✅

- **Requerimiento**: RF-12
- **Estado**: Hecho (vía el buscador del admin)
- **Historia**: Como usuario, busco por serie (o cualquier dato) y veo de inmediato tipo, compañía, estado y ubicación.
- **Criterios de aceptación**:
  - [x] Búsqueda por serie devuelve el estado completo del arma en < 2 s (RNF-01).
  - [x] Filtros por compañía, depósito y estado.
- **Notas técnicas**: `ArmamentoAdmin.search_fields` (RF-12: "por cualquier dato") cubre
  serie, soldado, tipo, compañía, depósito y campos personalizados (`datos_extra`, JSON).
  `numero_serie` ya tenía índice de BD (RNF-01) y el changelist ya muestra tipo, compañía,
  ubicación, depósito, soldado, pelotón y estado en cada fila. Al arreglar la búsqueda en
  `datos_extra` se encontró y corrigió un bug real: `JSONField` escapa por defecto los
  acentos como `\uXXXX` (`ensure_ascii=True`), lo que rompía la búsqueda de texto en
  español con tildes — se agregó `UnicodeJSONEncoder` (`models.py`) para guardarlos tal
  cual.
- **Actualización (T-06/H-17, luego ADR-0004)**: la pantalla de Inventario
  (`inventory:armamento_list`, `/`) tiene su propio buscador reusando el mismo criterio
  (serie, soldado, tipo, compañía, depósito, `datos_extra`), más chips de filtro por
  pelotón/ubicación/tipo. El admin de Django (y su buscador) ya no existe (ADR-0004) —
  esta es la única búsqueda global del sistema.

#### H-12 — Campos personalizados del armamento ✅

- **Requerimiento**: RF-08
- **Estado**: Hecho
- **Criterios de aceptación**:
  - [x] El administrador define un campo (nombre + tipo texto/número/fecha).
  - [x] El campo aparece para capturar/ver en cada arma; aplica solo al armamento.
- **Notas técnicas**: `ArmamentoAdmin.get_form()`/`get_fieldsets()` (`apps/inventory/admin.py`)
  generan un campo de formulario propio (texto/número/fecha según `CampoPersonalizado.tipo`)
  por cada `CampoPersonalizado` sembrado, agrupados en una sección "Campos personalizados";
  `save_model()` los guarda/quita de `Armamento.datos_extra`. El primer diseño (un campo de
  formulario por cada uno, sea o no editable) chocó con una limitación real de Django: cuando
  Enlace solo tiene permiso de "view", el admin excluye TODOS los campos reales del modelo y
  cambia a un modo de solo lectura que solo sabe leer atributos reales o métodos del
  ModelAdmin — nunca entradas sueltas de `form.fields` — así que esos campos dinámicos se
  veían como "Campo 1: None" en vez del valor real. La solución: cuando el usuario no tiene
  permiso de "change", en vez de los campos por uno se muestra un único método de solo lectura
  (`campos_personalizados_resumen`) con el resumen real. De paso, otro intento de arreglar el
  formulario ("fields=None" para que `ModelAdmin.get_form()` no derive `fields` desde
  `get_fieldsets()`, que incluye los campo\_&lt;pk&gt; y no son campos reales) causó
  recursión infinita: `get_fieldsets()`/`get_fields()` internamente llaman a `self.get_form()`,
  que siempre resuelve al método sobreescrito — la solución fue filtrar la lista de `fields`
  ya recibida en vez de recalcularla llamando a esos métodos.
- **Actualización (ADR-0004)**: con el admin retirado, `ArmamentoEditarForm`
  (`apps/inventory/forms.py`) reemplaza a `ArmamentoAdmin.get_form()` — agrega los mismos
  campos `campo_<pk>` en `__init__()`, y `aplicar_campos_personalizados()` (también en
  `forms.py`, llamada desde `inventory:armamento_editar`) reemplaza `save_model()`. Mucho
  más simple sin la dualidad admin/no-admin: `armamento_editar` es `@requiere_admin`
  directamente, así que no hace falta el modo de solo lectura ni el resumen — Enlace ni
  ve el formulario.

### Épica E-04 — Carga inicial

#### H-13 — Importar el inventario del Excel ✅

- **Requerimiento**: RF-13
- **Estado**: Hecho — verificado contra el Excel real de David
  (`ACTIVOS FIJOS COMPAÑIA.xlsx`), cargado en Railway dev (1135 elementos
  serializados + 664 cascos sin serie).
- **Historia**: Como equipo, cargamos el inventario inicial (Excel por compañías) antes de operar.
- **Criterios de aceptación**:
  - [x] Script/management command que lee el Excel entregado y crea armamento con serie, tipo, compañía y ubicación.
  - [x] Valida unicidad de serie y reporta conflictos antes de cargar.
- **Notas técnicas**: `python manage.py importar_armamento archivo.xlsx [--deposito NOMBRE] [--dry-run]`
  (`apps/inventory/management/commands/importar_armamento.py`). Valida el archivo completo
  antes de crear nada — todo o nada: si hay un solo conflicto (serie repetida en el archivo
  o ya existente en la base, tipo/depósito no reconocido, serie o denominación vacía), no crea
  ningún registro y reporta todos los conflictos encontrados. Todo lo importado queda "en
  depósito" (asignar soldados es un paso posterior, RF-10).
  - Al escribir esto se notó que el catálogo sembrado (`seed_initial`) no tenía Pistolas ni
    Visores nocturnos pese a estar en el Anexo A del PRD — se agregaron 5 tipos nuevos (todos
    por SERIE): PISTOLA PX4 STORM, PISTOLA PRIETO BERETTA, VISOR NOCTURNO AN PVS 14, VISOR
    NOCTURNO AN PVS 7B, VISOR NOCTURNO DUAL/DOBLE (24 → 29 tipos).
  - **Actualización (Excel real recibido)**: el layout real no calzaba con lo asumido
    arriba — una misma hoja trae varios bloques repetidos por categoría (título +
    encabezado + datos, separados por filas en blanco), no un único encabezado al
    principio; las hojas se llaman "CP <código>" (p. ej. "CP A"), no el nombre de
    compañía tal cual; y los cascos vienen como serie "SIN SERIE" (van a `Existencia`
    por cantidad, no a `Armamento`). El comando se reescribió para detectar el
    encabezado cada vez que reaparece, resolver "CP <código>" contra el mismo mapeo
    letra→compañía que usa el selector de compañía (issue #6: A=Alcatraz, B=Bisonte,
    C=Córsega, D=Delta, E=Escorpión), y enrutar las filas "SIN SERIE" a `Existencia`.
    `--deposito` ahora acepta una lista separada por comas y reparte las filas por
    turnos entre ellos (ninguno de los dos Excel reales trae columna de depósito). El
    catálogo de tipos se amplió otra vez (29 → 55) con las denominaciones exactas del
    archivo real (los nombres viejos, inventados antes de tener el archivo, se dejaron
    intactos por si representan algo real que no está en este archivo). Los dos Excel
    reales viven en `test files/` (gitignored, nunca se suben a git — datos militares
    reales). Cargado en Railway **dev** únicamente; producción sigue sin datos de
    inventario reales.

## Actualizaciones v1.4 (feedback de David, issue #11)

- H-24 — Entrega y devolución de existencias (munición) a un soldado, espejo de H-09 (RF-18)
  - **Estado**: Pendiente. Requiere decisión de modelado previa (candidato: generalizar
    `Existencia` con `ubicacion` EN_MANO/DEPOSITO y `soldado` opcional, permitiendo varias
    filas "en mano" por tipo/lote — documentar como ADR-0005 antes de codificar). Ver issue
    de GitHub dedicado para el detalle completo.
- H-25 — Grado del soldado: campo fijo opcional con selector agrupado, mostrado como prefijo del nombre (RF-19)
  - **Estado**: Pendiente. Ver issue de GitHub dedicado para el detalle completo (valores
    exactos por categoría, alcance de la visualización).

## Actualizaciones v1.5 (feedback de David, issue #15)

- H-26 — Ficha del soldado: armas y munición en mano, más su historial de entregas/devoluciones (RF-20) ✅
  - **Estado**: Hecho (issue #17). Ruta `inventory:soldado_detalle` (`/soldados/<pk>/`), a la
    que se llega desde cada fila de Soldados. Muestra primero el resumen "A cargo actualmente"
    por tipo, luego el detalle de armas y existencias en mano (con Devolver, que vuelve a la
    ficha vía `?next=`) y los últimos 50 movimientos. El bug relacionado (munición ausente en
    Movimientos, #16) no lleva historia, por convención.

## Actualizaciones v1.6 (feedback de David, issues #18 y #20)

- H-27 — Cédula del soldado: única, solo dígitos, obligatoria al crear/editar, buscable (RF-21) ✅
  - **Estado**: Hecho (issue #21). Campo `Soldado.cedula` (nulo para los soldados ya cargados),
    obligatorio en el formulario, búsqueda por nombre o cédula en Soldados y al entregar, y
    visible en la ficha.
- H-28 — Devolver préstamos de munición (total o parcial) y resaltar lo prestado/recibido en Munición (RF-22) ✅
  - **Estado**: Hecho (issue #22, ADR-0006). `Prestamo.devolver()` + modelo
    `DevolucionPrestamo` y saldo pendiente en `Prestamo.cantidad_devuelta`. Ruta
    `inventory:prestamo_devolver` (`/prestamos/<pk>/devolver/`). Munición resalta cada
    existencia con préstamos pendientes ("En préstamo de X" con Devolver / "Prestado a Y"),
    Préstamos muestra el estado y Movimientos las devoluciones (clase "Préstamos").
- H-29 — Préstamo temporal de armamento serializado entre compañías, con devolución y resaltado (RF-23) ✅
  - **Estado**: Hecho (issue #23, ADR-0007). Campo `Armamento.compania_en_prestamo` (la
    dueña nunca cambia) y `Armamento.prestar()` / `.devolver_prestamo()`, solo con el arma
    en depósito. Movimientos de tipo `PRESTAMO` / `DEV_PRESTAMO`. Rutas
    `inventory:armamento_prestar` y `inventory:armamento_devolver_prestamo`. La compañía
    que la recibe la entrega a sus soldados; Inventario muestra "Prestada por X" /
    "Prestada a Y" y la cuenta en la compañía que la tiene. Sin baja ni préstamo en cadena
    mientras está prestada.
- H-30 — Lista de soldados numerada 1…N y con la cédula visible (RF-06/RF-21) ✅
  - **Estado**: Hecho (issue #20). Soldados y los selectores de soldado al entregar (arma y
    munición) numeran cada fila con su posición en la lista visible y muestran la cédula.
    Solo plantillas y CSS (`.siga-pick-item__num`).

## Actualizaciones v1.7 (issue #25)

- H-31 — Selección global de compañía y/o depósito (RF-24, amplía RF-02/H-08) ✅
  - **Estado**: Hecho (issue #25). `/compania/` muestra compañías y depósitos, y cada lado
    tiene la opción "Todas"/"Todos". Hay que elegir al menos uno. La sesión guarda
    `compania_actual_id` y `deposito_actual_id`, y `_alcance(request)` devuelve el alcance
    efectivo (`?todas=1` quita ambos). Inventario con depósito muestra solo lo que está en
    él; Munición, Préstamos, Movimientos y Munición asignada también filtran por depósito;
    Soldados solo por compañía. Los formularios preseleccionan la selección, que se puede
    cambiar. No hay migraciones.

- H-32 — Renombres de interfaz: "Munición" → "Consumo" y acrónimo SIGA completo en el login ✅
  - **Estado**: Hecho (issue #26). Solo textos visibles: navegación, títulos, ficha del soldado,
    clase de Movimientos, el login ("Sistema de Inventario y Gestión de Armamento") y el `name`
    del manifest de la PWA. Rutas, modelos y nombres de tipos no cambian.

## Correcciones (issue #29)

- Devolver consumo eligiendo el depósito receptor (RF-18) ✅
  - **Estado**: Hecho (issue #29). "Devolver consumo" ahora tiene el mismo selector
    "Depósito receptor" que Inventario. Preselecciona el depósito de trabajo y, si no hay uno,
    el de origen. `ExistenciaAsignada.devolver(..., deposito=None)` suma la cantidad a la
    existencia de mismo tipo, compañía y lote en el depósito elegido, y la crea si no existe.
    El `MovimientoExistencia` queda sobre esa existencia. No hay migraciones.

- Consumo con los filtros de Inventario: Categoría, Pelotón y KPIs ✅
  - **Estado**: Hecho (issue #31). `existencia_list` agrega los chips Categoría (tipos
    CANTIDAD) y Pelotón, y se mantiene el chip Depósito. Pelotón es indirecto: muestra las
    existencias que tienen en mano soldados de ese pelotón, y "En mano" muestra solo lo suyo.
    Los KPI En depósito / En mano / Total suman cantidades sobre el alcance (compañía y
    depósito), sin chips ni búsqueda. No hay Estado ni Baja. No hay migraciones.

## Actualizaciones v1.8 (issue #35)

- H-33 — Usuario de solo consulta (RF-25, amplía RF-01/H-03) ✅
  - **Estado**: Hecho (issue #35). Nuevo rol `User.Role.CONSULTA` ("Consulta"), migración
    `accounts.0002_user_role_consulta` (solo cambia las opciones de `role`). El administrador
    los crea desde Usuarios, sin tope. `AllowlistModelBackend` los exime de
    `AUTHORIZED_EMAILS` según el rol guardado, después de validar la contraseña. Nueva puerta
    `requiere_operador` (ADMIN o ENLACE) en las 8 vistas de entregar/devolver/prestar; las
    plantillas ocultan esos botones con `user.puede_operar`. Puede cambiar su contraseña.

## Actualizaciones v1.9 (issues #33 y #34)

- H-34 — Exportar respaldo en Excel (RF-26, RNF-06) ✅
  - **Estado**: Hecho (issue #33). La tarjeta "Exportar respaldo" de Ajustes (solo ADMIN)
    descarga un `.xlsx` con `_meta` y 15 hojas. El formato vive en
    `apps/inventory/respaldo.py` (`MODELOS_RESPALDO`) y lo comparte la restauración. No hay
    migraciones.
- H-35 — Reestablecer respaldo (RF-27, RNF-06) ✅
  - **Estado**: Hecho (issue #34). La tarjeta "Reestablecer respaldo" (solo ADMIN) sigue tres
    pasos: subir y validar (en memoria y en seco con rollback), vista previa y confirmación
    `REESTABLECER`. Reemplaza todo en una transacción, sin lógica de negocio (ADR-0008). Los
    usuarios se cruzan por correo. No hay migraciones.

## Actualizaciones v2.0 (issue #38)

- H-36 — Acceso por módulo: SIGA, Log de Inteligencia o ambos (RF-28, amplía RF-01/H-03) ✅
  - **Estado**: Hecho (issue #38). Campo `User.modulos` (migraciones `accounts.0003` y
    `0004`, esta última de datos: los usuarios existentes quedan en SIGA y los ADMIN en Ambos).
    `ModuloMiddleware` da 403 por prefijo de ruta. `/modulo/` es la pantalla para elegir
    módulo, y el encabezado tiene un selector para quien tiene ambos. Los usuarios solo de
    Inteligencia están exentos de la lista de correos (ADR-0009).
- H-37 — Log de Inteligencia: registro de personas y de sus pasos, con foto (RF-29) ✅
  - **Estado**: Hecho (issue #38). App `apps/inteligencia/` con `Persona` y `Paso`. Pantallas:
    Registrar (por cédula), Log (búsqueda y fechas), Ficha y Editar persona (ADMIN). Las fotos
    se redimensionan a 1280 px en JPEG y se sirven por una vista con permiso. Se guardan en un
    Railway Storage Bucket (`django-storages`) o, sin bucket, en disco local.
  - **Ajuste (issue #40)**: el Log agrupa por persona. Muestra una fila por persona con pasos,
    ordenada por su último paso, con el conteo y el último procedencia → destino. Al tocarla se
    abre la ficha con todos los pasos.
  - **Ajuste (issue #46)**: en la interfaz el paso se llama **ingreso**. Cada ingreso guarda
    opcionalmente el vehículo: `TipoVehiculo` (catálogo que crece solo, sin distinguir mayúsculas
    ni tildes), placa (`ABC123` o `ABC12D`) y foto (servida por `paso_foto_vehiculo`). Tipo y
    placa se precargan del último ingreso; la ficha muestra el vehículo y el Log busca por placa.

## Ajustes de permisos (issue #43)

- El enlace puede añadir soldados (amplía RF-10/H-03) ✅
  - **Estado**: Hecho (issue #43). `soldado_crear` pasa a `requiere_operador` (ADMIN o ENLACE)
    y el botón "+ Añadir" de Soldados se muestra con `user.puede_operar`. Editar y borrar
    soldados siguen siendo solo del administrador; consulta sigue sin poder crear.

## Fase 2 — Siguiente

- H-20 — Módulo de importación de Excel autoservicio (que David suba y cargue) (RF-13)
- H-21 — Reportes/exportes por compañía y depósito
- H-22 — Sub-depósitos por compañía con responsable (P-3)
- H-23 — Tablero de resumen (conteos por compañía/estado/ubicación)

## Fase 3 — Algún día

- Multi-unidad con configurador de unidades
- Firma o acuse de entrega del soldado
- Escaneo de código o serie con la cámara

## Trabajo técnico

- [x] T-01 — Scaffold Django, modelos, migraciones, tests, siembra, admin
- [x] T-02 — Configurar despliegue en Railway (variables, Postgres, primer deploy + seed)
  - **Notas técnicas**: proyecto `inventario-militar`, dos entornos — `dev` (servicio `web`,
    sigue `develop`) y `production` (servicio `web-prod`, sigue `main`), cada uno con su
    propio Postgres, `SECRET_KEY` y dominio `*.up.railway.app`. `Root Directory` de ambos
    servicios apunta a `military-inventory-scaffold/` (el código no vive en la raíz del
    repo). El dominio de cada servicio debe apuntar al puerto real de gunicorn (el que
    asigna Railway vía `$PORT`, no el `8000` del `Dockerfile`) — verificar con
    `railway domain list` si un dominio nuevo devuelve 502. `seed_initial` corrido en
    ambos vía `railway ssh -- python manage.py seed_initial`. Inventario real (H-13) y
    existencias (H-15) ya cargados en **dev**; producción sigue sin datos de inventario.
    Falta la lista completa de usuarios autorizados (P-1) y cargar producción cuando
    se decida arrancar la operación ahí.
- [x] T-03 — CI (tests + ruff en cada push)
  - **Notas técnicas**: `.github/workflows/ci.yml` — un solo job en Ubuntu con Python 3.12
    (fijo por `requires-python` en `pyproject.toml`), corre en cada push y pull request.
    Usa `pip install -e . --group dev` (PEP 735, ya documentado en `CLAUDE.md`) tras
    actualizar pip (el soporte de `--group` requiere pip ≥25.1). No necesita Postgres ni
    variables de entorno — corre igual que en local, con el fallback a SQLite y los
    valores por defecto de `AUTHORIZED_EMAILS`/`SECRET_KEY` ya presentes en `settings.py`.
- [ ] T-04 — Definir política de respaldo del Postgres (RNF-06). El respaldo manual en Excel ya existe (H-34/H-35). David confirmó que no hace falta un respaldo automático (2026-11-23).
- [ ] T-05 — Cerrar la lista de 6 correos y el rol de cada persona (P-1, P-2)
- [x] T-06 — Habilitar PWA: web app manifest + service worker, íconos (escudo), responsive mobile-first, navegación inferior (RF-17, RNF-04)
  - **Notas técnicas**: manifest/service worker ya existían (T-07); esta historia agregó
    las plantillas mobile-first reales — `templates/inventory/base_mobile.html` (header +
    navegación inferior de 4 ítems) y las 6 pantallas que cuelgan
    de ella (`armamento_list`, `armamento_entregar`, `armamento_devolver`,
    `movimiento_list`, `soldado_list`, `existencia_list`), estilizadas con
    `static/css/mobile.css` (Oswald + IBM Plex Sans/Mono, paleta extraída de un canvas de
    diseño). Ver ADR-0003: esto implicó mover el admin de Django de `/` a `/admin/` —
    luego, ADR-0004 lo retiró por completo (login/datos maestros/usuarios también se
    reconstruyeron en el diseño móvil; `/admin/` ya no existe). El ícono sigue siendo el
    placeholder (`static/icons/icon.svg`) — falta el escudo real.

## Actualizaciones v1.1–v1.3 (nuevas historias)

Derivadas del PRD actualizado. T-07 (Hecho) alineó el modelo del scaffold; las
historias H-14…H-17 siguen pendientes en su parte de interfaz/UI.

- H-14 — Pelotones: 4 por compañía; pelotón como dato del soldado (editable), mostrado en inventario/detalle/entrega; el arma deriva su pelotón del soldado (RF-16)
  - **Estado**: modelo listo (T-07) — `Peloton`, `Soldado.peloton` (validado contra su compañía) y `Armamento.peloton_actual` (derivado, `None` en depósito). Falta mostrarlo en pantallas propias (H-08…H-11).
- H-15 — Existencias por cantidad: munición y cascos por cantidad; carga desde "CARGOS SAP" (RF-14) ✅
  - **Estado**: Hecho — modelo `Existencia` (T-07) + nuevo comando
    `python manage.py importar_existencias archivo.xlsx --deposito NOMBRE[,NOMBRE2] [--dry-run]`
    (`apps/inventory/management/commands/importar_existencias.py`), mismo criterio de
    validación todo-o-nada que `importar_armamento` (material o depósito no reconocido,
    cantidad inválida/negativa bloquea toda la carga) y mismo mapeo de hoja "CP <código>"
    → compañía. Suma a la `Existencia` existente en vez de reemplazarla, para componer
    bien con los cascos que carga `importar_armamento` desde el otro archivo. Lote queda
    en blanco (P-6 sigue pendiente — David no ha entregado el número de lote). Verificado
    contra el archivo real de David (`PROYECTO APP CONTROL MATERIAL DE CONSUMO.xlsx`) y
    cargado en Railway **dev** (370.075 unidades en 76 existencias). Sigue pendiente una
    pantalla de ajuste manual guiado (hoy se edita desde el CRUD genérico de Munición).
- H-16 — Préstamo de munición entre compañías con saldos y trazabilidad (RF-15) ✅
  - **Estado**: Hecho (ADR-0004) — `inventory:prestamo_transferir` (un solo formulario,
    mismo estilo que Devolver; ambos roles pueden registrar, RF-15) construye el
    `Prestamo` y llama a `full_clean()`/`.save()`, que ya hacía el ajuste atómico de
    existencias (T-07) y toda la validación (tipo, cantidad, saldo). `inventory:
    prestamo_list` de solo lectura. No hay pantalla de edición/borrado de préstamos
    existentes — nadie la pidió y el admin tampoco la exponía de forma guiada.
- H-17 — App móvil responsive e instalable (PWA): manifest, service worker, íconos, navegación móvil (RF-17) ✅
  - **Estado**: Hecho (T-06) — plantillas mobile-first y navegación inferior reales, ver
    notas técnicas de T-06 arriba. Sigue pendiente el ícono real del escudo del batallón
    (placeholder en `static/icons/icon.svg`).
- T-07 — Ajustar modelos del scaffold: separar control por SERIE vs CANTIDAD, agregar Pelotón, existencias y préstamos
  - **Estado**: Hecho — ver detalle de estado en cada historia (H-14…H-17) arriba.

## Orden sugerido para arrancar

Las 5 completadas (✅ arriba). Siguiente candidato natural: H-10 (baja de
armamento, cierra la Épica E-03) o H-12 (campos personalizados, ya tiene el
modelo listo desde el scaffold).

1. H-09 — Entregar/devolver con historial: es el flujo operativo central y el que más valor da sobre el Excel. ✅
2. H-08 — Selección de compañía: da el marco de trabajo diario a los usuarios. ✅
3. H-11 — Búsqueda global: la pregunta "¿dónde está la serie X?" es la razón de ser del sistema. ✅
4. H-03 — Permisos por rol: cierra el control de acceso antes de abrirlo a los 6 usuarios. ✅
5. H-13 — Carga inicial: para arrancar con datos reales (a falta del Excel real de David). ✅
