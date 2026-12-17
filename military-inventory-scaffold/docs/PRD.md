# PRD — SIGA: Sistema de Inventario y Gestión de Armamento

| | |
|---|---|
| **Estado** | En revisión (v2.1 — vehículo en el Log de Inteligencia) |
| **Autor** | John Cuervo (para David Bolaños — Batallón de Selva No. 52) |
| **Última actualización** | 2026-12-17 |
| **Versión** | v2.1 |

> **Terminología** (issue #26, 2026-10-21): en la interfaz, el módulo de existencias por
> cantidad (munición, cascos sin serie, granadas, etc.) se llama **Consumo**. En este
> documento "munición" sigue nombrando ese mismo material.
>
> **Cambios v2.1** (issue #46, 2026-12-17): en **RF-29**, cada ingreso puede registrar el
> **vehículo** (tipo, placa y foto), todo opcional. El tipo sale de un catálogo que crece solo;
> la placa acepta el formato de carro `ABC123` y el de moto `ABC12D`. En la interfaz el "paso"
> se llama ahora **"ingreso"**. El Log busca también por placa.
>
> **Cambios v2.0** (issue #38, 2026-12-01): se agregan **RF-28** (acceso por módulo: SIGA,
> Log de Inteligencia o ambos) y **RF-29** (Log de Inteligencia: registro de personas que pasan
> por la unidad, con foto). Quien tiene un solo módulo no ve nada del otro; el administrador
> ve ambos. Las fotos se guardan en un bucket privado (ADR-0009).
>
> **Cambios v1.9** (issues #33 y #34, 2026-11-23): se agregan **RF-26** (exportar un
> respaldo completo en Excel) y **RF-27** (reestablecer ese respaldo). Ambos son solo para
> administradores y cubren RNF-06. No hay respaldo automático: lo genera David o el
> administrador que él designe.
>
> **Cambios v1.8** (issue #35, 2026-11-23): se agrega **RF-25**, un tercer rol **Consulta**
> (solo lectura). Lo crea un administrador, sin tope de cantidad, y no necesita estar en la
> lista de correos. Ve todo y no ejecuta ninguna acción. La lista de correos sigue aplicando
> a administradores y enlaces.
>
> **Cambios v1.7** (issue #25, 2026-10-21): se agrega **RF-24**. La selección de
> trabajo al ingresar ya no es solo de compañía: el usuario elige **compañía y/o
> depósito**, al menos uno. Todo se filtra por esa combinación y sigue siendo
> contexto, no permiso (S-2).
>
> **Cambios v1.6** (feedback de David, issues #18 "Set de correcciones nuevo" y #20,
> 2026-10-20): se agrega **RF-21** (cédula del soldado como identificador único),
> **RF-22** (devolver préstamos de munición y resaltar lo prestado/recibido) y
> **RF-23** (préstamo temporal de armamento serializado entre compañías). Por RF-23 se
> **reescribe NO-3**: el arma nunca cambia de compañía **dueña**, pero sí puede
> prestarse temporalmente. Además, la lista de Soldados se numera y muestra la cédula
> (issue #20, sin RF nuevo). Issues #21, #22 y #23.
>
> **Cambios v1.5** (feedback de David, issue #15 "Correcciones Nuevas", 2026-10-06):
> se agrega **RF-20** (ficha del soldado: todo el material que tiene a cargo,
> armas y munición, más su historial). Además, un bug sobre RF-18/RNF-03: las
> entregas y devoluciones de munición no aparecían en Movimientos (issue #16).
> La ficha va en el issue #17.
>
> **Cambios v1.4** (feedback de David, issue #11 "Fixes Generales", 2026-09-16):
> se agrega **RF-18** (entrega/devolución de munición y demás existencias a un
> soldado, espejo del flujo de Armamento) y **RF-19** (grado del soldado, campo
> fijo opcional con selector agrupado por categoría, mostrado como prefijo del
> nombre en todo el sistema). Separado en issues de GitHub propios (uno por
> requerimiento) más un bug de visualización de observaciones sin relación con
> el PRD.
>
> **Cambios v1.3**: la aplicación debe **funcionar bien desde el celular** y ser
> **instalable** (PWA — se agrega a la pantalla de inicio y se abre como una app),
> con navegación adaptada a móvil (ver RF-17 y RNF-04).
>
> **Cambios v1.2** (feedback de David al diseño y archivo de munición):
> se agrega el concepto de **Pelotón** (4 por compañía; es un **dato del soldado**,
> editable manualmente porque cambia con frecuencia); el pelotón del arma se **deriva**
> del soldado que la tiene y se muestra en inventario, detalle y entrega. En la UI, la
> columna "Ubicación" del inventario se llama **"Responsable"**. La munición del archivo
> de consumo se lleva por **MATERIAL + cantidad** (columna "CARGOS SAP" = cantidad); el
> **número de lote** está pendiente (David lo agregará).
>
> **Cambios v1.1** (revisión de David y análisis del Excel de inventario):
> la munición se controla **por lote y cantidad** y **sí se presta entre compañías**;
> el material se controla en **dos formas** (por serie individual y por cantidad);
> roles definidos (comandante, auxiliar y bodegueros = administradores; enlaces =
> restringido); no se modelan sub-depósitos; y el catálogo real de material es más
> amplio que la lista inicial (incluye visores nocturnos y cascos).

## 1. Resumen

SIGA es una aplicación web para llevar el inventario de material de guerra de un
batallón. Cada elemento serializado (fusil, ametralladora, mortero, visor, etc.)
se registra por su **número de serie**, sabe a qué **compañía** pertenece y dónde
está (en mano de un soldado o guardado en un depósito). La **munición** y los
elementos sin serie (p. ej. cascos) se controlan **por cantidad**, sabiendo qué
compañía tiene cuánto. Un grupo pequeño y restringido de usuarios busca cualquier
elemento y registra entregas, devoluciones y préstamos. Cuando exista, reemplaza
el control en Excel por una fuente única, buscable y con trazabilidad.

## 2. Problema

Hoy el control del material del batallón vive en hojas de Excel separadas por
compañía (una hoja por cada una: ASPC, A, B, C, D, E, IR), con bloques por tipo de
material. Eso hace lento y frágil responder la pregunta que más importa —*"¿dónde
está la serie X y quién la tiene?"*—, no controla quién modifica la información, no
deja rastro de las entregas/devoluciones, y no refleja bien la munición, que se
presta entre compañías y cambia de cantidad. En una unidad donde el material se
identifica y audita por su serie (o por cantidad, en el caso de munición), esa
opacidad es un riesgo operativo y de responsabilidad.

## 3. Usuarios

Solo **6 personas** usan la aplicación (acceso restringido por lista de correos).
Los soldados **no** son usuarios: son registros a los que se les asigna material.

| Perfil | Descripción | Rol en el sistema |
|---|---|---|
| Comandante | David — mando de todos. | **Administrador** |
| Auxiliar de bodegas | Apoyo en la gestión. | **Administrador** |
| Bodegueros / administradores de depósito (2) | Uno por cada depósito físico (Apiay y Caruru). | **Administrador** |
| Enlaces (2) | Encargados de los movimientos de material. | **Restringido (enlace)** |
| Consulta (sin tope) | Personas que solo necesitan ver el inventario (RF-25). | **Consulta** |
| Log de Inteligencia (sin tope) | Personas que registran el paso de personas por la unidad (RF-29). | Módulo **Log de Inteligencia** (RF-28) |

- **Administrador**: control total — crear/editar datos maestros (compañías,
  depósitos, tipos, campos personalizados, usuarios), altas y bajas de material,
  y registrar movimientos.
- **Enlace (restringido)**: ver/buscar y **registrar movimientos** (entregas,
  devoluciones y préstamos de munición). No crea ni borra datos maestros, con una
  excepción: puede **añadir soldados** (issue #43), pero no editarlos ni borrarlos.
- **Consulta** (RF-25): solo ver y buscar. No registra movimientos ni toca datos
  maestros. No está sujeto a la lista de correos: lo crea un administrador.

## 4. Objetivos y criterios de éxito

**Objetivos**

- O-1: Fuente única del inventario del batallón, buscable por número de serie.
- O-2: Saber en todo momento el estado y ubicación de cada elemento serializado, y
  qué compañía tiene qué cantidad de munición.
- O-3: Restringir quién modifica la información y dejar rastro de entregas,
  devoluciones y préstamos.

**Criterios de éxito** (medibles)

- CE-1: Buscar por número de serie devuelve, en < 2 s, tipo, compañía, estado y
  ubicación actual (soldado y compañía, o depósito).
- CE-2: El inventario serializado del Excel (aprox. 1.800 ítems) queda cargado y
  consultable antes de arrancar la operación.
- CE-3: Solo los correos de la lista autorizada pueden ingresar.
- CE-4: Toda entrega, devolución o préstamo queda registrada con elemento/cantidad,
  origen, destino, usuario y fecha/hora.

## 5. No-objetivos

- NO-1: **No** hay gestión de unidades en la interfaz. Existe una sola unidad
  (Batallón de Selva No. 52), sembrada; el modelo queda normalizado para varias
  unidades a futuro, sin configurador ahora.
- NO-2: **No** se agregan atributos personalizados a soldados ni a tipos de material.
  Los campos personalizados solo aplican al material serializado (armamento).
- NO-3: **No** se transfiere de forma definitiva material **serializado** entre
  compañías: un arma pertenece a una compañía **dueña** y esa nunca cambia. Desde
  v1.6 sí puede **prestarse temporalmente** a otra compañía y devolverse (RF-23). (La
  **munición** se presta entre compañías — ver RF-15/RF-22.)
- NO-4: **No** hay app móvil nativa en v1 (la web debe verse bien en celular).
- NO-5: **No** se modelan sub-depósitos por compañía dentro de cada depósito; basta
  con depósito + compañía dueña (decisión de David, P-3).
- NO-6: **No** hay reportes/tableros analíticos avanzados en v1 (más allá de
  búsqueda y listados filtrables).

## 6. Requerimientos funcionales

### RF-01 — Acceso restringido por lista de correos y rol
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Solo los correos de la lista autorizada pueden autenticarse; otro correo se rechaza.
- [ ] Cada usuario tiene un rol: **administrador**, **enlace** o **consulta** (RF-25).
- [ ] Excepción: un usuario **consulta** activo puede autenticarse aunque su correo no esté en la lista.
- [ ] El rol determina qué acciones habilita la interfaz.

### RF-02 — Selección de compañía de trabajo al ingresar
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Tras autenticarse, el usuario elige una compañía como contexto de trabajo.
- [ ] El contexto filtra por defecto los listados a esa compañía.
- [ ] Se puede cambiar de compañía sin cerrar sesión.

### RF-03 — Gestión de compañías
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Arranca con las 7 compañías: ASPC, A (Alcatraz), B (Bisonte), C (Córsega),
  D (Delta), E (Escorpión), IR — *mapeo de nombres a confirmar (P-5)*.
- [ ] Un administrador puede crear/editar una compañía; un enlace no.

### RF-04 — Gestión de depósitos
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Arranca con 2 depósitos: Apiay (cantón) y Caruru (batallón).
- [ ] Los depósitos son agnósticos a la compañía; sin sub-depósitos internos (NO-5).

### RF-05 — Catálogo de tipos de material con dos formas de control
**Prioridad**: Alta
**Descripción**: Como administrador, quiero un catálogo de tipos de material,
ampliable, donde cada tipo se controla **por serie** (individual) o **por cantidad**.
**Criterios de aceptación**:

- [ ] Cada tipo indica su forma de control: **SERIE** (una fila por unidad con serie
  única) o **CANTIDAD** (se lleva por existencias/lote, sin serie individual).
- [ ] El catálogo arranca con las denominaciones reales del Excel (ver Anexo A),
  agrupadas por categoría (fusil, ametralladora, lanzagranadas, mortero, pistola,
  visor nocturno, casco, munición).
- [ ] Un administrador puede crear tipos nuevos y elegir su forma de control.

### RF-06 — Gestión de soldados
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Un soldado tiene, mínimo, Apellidos y Nombres, una sola Compañía y un **Pelotón**.
- [ ] El pelotón del soldado se edita manualmente (cambia con frecuencia).
- [ ] Los soldados no son usuarios y tienen esquema fijo (sin campos personalizados).

### RF-07 — Alta de material serializado con número de serie
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Cada elemento serializado se registra con: número de serie (único), tipo y
  compañía dueña.
- [ ] Un elemento no asignado queda "en depósito" en el depósito indicado.
- [ ] Todo el material serializado de una compañía existe con su serie, esté en mano
  o en depósito.

### RF-08 — Campos personalizados en el material serializado
**Prioridad**: Media
**Criterios de aceptación**:

- [ ] Un administrador define un campo personalizado (texto, número o fecha).
- [ ] Aplica **solo** al material serializado (no a soldados ni a tipos).

### RF-09 — Ubicación y estado del material serializado
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Un elemento serializado está **en mano** (soldado de su misma compañía) o
  **en depósito** (Apiay, Caruru u otro).
- [ ] La búsqueda muestra el soldado y compañía, o el depósito, según el caso.

### RF-10 — Movimientos de material serializado: entregar y devolver
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Entregar mueve un elemento de "en depósito" a "en mano" de un soldado **de la
  misma compañía** dueña del arma.
- [ ] Devolver mueve un elemento de "en mano" a "en depósito".
- [ ] Cada movimiento queda registrado con elemento, soldado, tipo, usuario y fecha/hora.
- [ ] Administrador y enlace pueden registrar movimientos.

### RF-11 — Baja de material
**Prioridad**: Media
**Criterios de aceptación**:

- [ ] Solo administrador; registra motivo (dañado/perdido/robado) y fecha.
- [ ] El elemento sale del inventario activo pero conserva su historial.

### RF-12 — Búsqueda global por cualquier dato (principalmente serie)
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Buscar por serie devuelve tipo, compañía, estado y ubicación.
- [ ] Busca también por tipo, soldado, compañía, depósito y campos personalizados.
- [ ] Resultados filtrables por compañía, depósito y estado.

### RF-13 — Carga inicial del inventario serializado desde Excel
**Prioridad**: Alta
**Criterios de aceptación**:

- [ ] Se cargan los ~1.800 ítems serializados del Excel (una hoja por compañía,
  bloques por denominación), con serie, tipo, compañía y ubicación inicial (depósito).
- [ ] Enfoque v1: John hace la carga con un script de importación; valida unicidad de
  serie y reporta conflictos antes de cargar.

### RF-14 — Existencias por cantidad (munición y elementos sin serie)
**Prioridad**: Alta
**Descripción**: Como usuario, quiero llevar por **cantidad** los elementos que no
tienen serie individual (munición por lote; cascos), sabiendo cuánto tiene cada
compañía y en qué depósito.
**Criterios de aceptación**:

- [ ] Una existencia se identifica por tipo (y **número de lote**, en munición),
  compañía, ubicación (depósito) y **cantidad**.
- [ ] Se puede aumentar/disminuir la cantidad con su registro de movimiento.
- [ ] Los cascos "SIN SERIE" del Excel se cargan como existencias por cantidad por
  compañía.
- [ ] En el archivo de consumo (munición, magazines, cañones de repuesto, etc.) la
  cantidad es la columna **"CARGOS SAP"**; el número de lote se agregará (pendiente, P-6).

### RF-15 — Préstamo de munición entre compañías
**Prioridad**: Alta
**Descripción**: Como usuario, quiero prestar munición de una compañía a otra y saber
en todo momento qué cantidad tiene cada compañía, según cómo se entregó.
**Criterios de aceptación**:

- [ ] Un movimiento de préstamo traslada una **cantidad** de munición (de un lote)
  de la compañía origen a la compañía destino.
- [ ] El sistema refleja la cantidad resultante en cada compañía tras el préstamo.
- [ ] Cada préstamo queda registrado con lote, cantidad, compañía origen, compañía
  destino, usuario y fecha/hora (trazabilidad, RNF-03).
- [ ] A diferencia del material serializado, la munición **sí** cruza entre compañías.

### RF-16 — Pelotones
**Prioridad**: Alta
**Descripción**: Como usuario, quiero manejar el pelotón para saber en qué pelotón está
cada soldado y, por él, cada arma entregada.
**Criterios de aceptación**:

- [ ] Cada compañía tiene 4 pelotones (p. ej. Alcatraz 1, Alcatraz 2, Alcatraz 3, Alcatraz 4).
- [ ] Un soldado pertenece a **exactamente un** pelotón (dentro de su compañía).
- [ ] El **arma no tiene pelotón propio**: su pelotón se **deriva** del soldado que la
  tiene en mano; en depósito no muestra pelotón.
- [ ] El pelotón se muestra en el inventario (columna), en el detalle del arma y en la
  entrega/devolución.

### RF-17 — Acceso móvil e instalable (PWA)
**Prioridad**: Alta
**Descripción**: Como usuario, quiero usar SIGA desde el celular e instalarla como una
app, para operar en terreno sin depender del computador.
**Criterios de aceptación**:

- [ ] La misma aplicación web funciona bien en celular (diseño responsive): búsqueda,
  inventario, detalle, entrega/devolución y munición usables con una mano.
- [ ] Es **instalable** (PWA): se puede "agregar a la pantalla de inicio" y abrir como
  app, con nombre e ícono propios (escudo del batallón).
- [ ] En móvil hay navegación inferior (inventario, munición, soldados, movimientos) y
  las acciones cumplen tamaños táctiles adecuados (mínimo 44 px).
- [ ] No requiere publicarse en tiendas de aplicaciones (se instala desde el navegador).

### RF-18 — Entrega y devolución de existencias (munición) a un soldado
**Prioridad**: Alta
**Descripción**: Como administrador o enlace, quiero entregar una cantidad de
munición (u otro tipo CANTIDAD) a un soldado y poder devolverla al depósito,
igual que con el material serializado (RF-10).
**Criterios de aceptación**:

- [ ] Entregar mueve una cantidad de una existencia "en depósito" a "en mano"
  de un soldado **de la misma compañía** dueña de la existencia.
- [ ] Devolver mueve una cantidad (total o parcial) de "en mano" de un
  soldado a "en depósito".
- [ ] No se puede entregar más cantidad de la disponible en la existencia de
  origen.
- [ ] Cada entrega/devolución queda registrada con tipo, cantidad, soldado,
  usuario y fecha/hora (RNF-03).
- [ ] Administrador y enlace pueden registrar estos movimientos.

### RF-19 — Grado del soldado
**Prioridad**: Media
**Descripción**: Como administrador, quiero registrar el grado militar de
cada soldado, para identificarlo correctamente en todo el sistema.
**Criterios de aceptación**:

- [ ] El soldado tiene un campo **Grado** opcional, elegido con un selector
  de 2 niveles: categoría (Oficial / Suboficial / Soldado) y, dentro de
  ella, la abreviatura. Solo se guarda la abreviatura.
- [ ] Valores — Oficial: TC, MY, CT, TE, ST · Suboficial: SM, SP, SV, SS, CP,
  CS, C3 · Soldado: SLP, SL18.
- [ ] Dondequiera que el sistema muestre el nombre de un soldado, si tiene
  grado, se antepone como "GRADO Apellidos Nombres" (ej. "CT Bolaños Gómez
  David"); sin grado, se muestra el nombre solo.
- [ ] No es un campo personalizado (NO-2 sigue aplicando solo a
  `CampoPersonalizado`): es un campo fijo del modelo, igual que Pelotón.

### RF-20 — Ficha del soldado
**Prioridad**: Alta
**Descripción**: Como administrador o enlace, quiero abrir un soldado y ver
todo el material que tiene a cargo (armas y munición/existencias), para saber
en un solo lugar qué le fue entregado.
**Criterios de aceptación**:

- [ ] Desde Soldados, al tocar un soldado se abre su ficha con grado, nombre,
  compañía y pelotón.
- [ ] Lo primero que muestra la ficha es un resumen de lo que el soldado tiene
  **a cargo actualmente**, con el total por tipo de material (ej. "Fusil Galil
  · 1", "Cartucho 5.56 · 120", "Granada de mano · 15", "Casco · 1"),
  incluidos todos los tipos por cantidad, no solo munición.
- [ ] Debajo del resumen, la ficha lista el armamento activo que tiene en mano
  (RF-10) y las existencias que tiene en mano con su cantidad (RF-18), cada
  uno con acceso a devolver. Las entregas no se inician desde la ficha.
- [ ] La ficha muestra los últimos 50 movimientos de entrega y devolución del
  soldado (armas y existencias), con usuario y fecha/hora (RNF-03).
- [ ] Administrador y enlace pueden ver la ficha. Los soldados siguen sin
  campos personalizados (NO-2).

### RF-21 — Cédula del soldado
**Prioridad**: Alta
**Descripción**: Como administrador, quiero registrar la cédula de cada soldado
para identificarlo sin depender de cómo se escribió su nombre.
**Criterios de aceptación**:

- [ ] El soldado tiene un campo **Cédula**, solo dígitos, **única** en todo el
  batallón. Es obligatoria al crear un soldado y al editar uno que no la tenga.
- [ ] Los soldados ya registrados quedan sin cédula hasta que se editen.
- [ ] Se puede buscar a un soldado por cédula (Soldados y elegir soldado al entregar).
- [ ] La cédula se muestra en la ficha del soldado y en las listas de soldados,
  que además van numeradas 1…N (issue #20).
- [ ] Es un campo fijo del modelo, como Grado. NO-2 sigue aplicando.

### RF-22 — Devolución y visibilidad de préstamos de munición
**Prioridad**: Alta
**Descripción**: Como administrador o enlace, quiero devolver lo que una compañía
recibió en préstamo y ver claramente qué está prestado, a quién y de dónde viene.
**Criterios de aceptación**:

- [ ] Cada préstamo (RF-15) lleva un **saldo pendiente**: lo prestado menos lo devuelto.
- [ ] La compañía que recibió puede **devolver** total o parcialmente, sin superar
  el saldo ni lo disponible en depósito. Cada devolución queda registrada (RNF-03)
  y aparece en Movimientos.
- [ ] En Munición, las existencias con préstamos pendientes se ven **resaltadas**:
  "Recibido en préstamo de X: N" (con Devolver) en la compañía que recibió y
  "Prestado a Y: N" en la que prestó.
- [ ] Administrador y enlace pueden devolver.

### RF-23 — Préstamo temporal de armamento serializado entre compañías
**Prioridad**: Alta
**Descripción**: Como administrador o enlace, quiero prestar un arma de mi
compañía a otra desde Inventario y que se devuelva después, igual que con la
munición.
**Criterios de aceptación**:

- [ ] Solo se presta un arma activa, en depósito y no prestada, a otra compañía.
  La compañía **dueña** del arma no cambia nunca (NO-3).
- [ ] Mientras está prestada, la compañía que la recibe puede entregarla a sus
  soldados y devolverla a depósito. La dueña no puede entregarla ni prestarla.
- [ ] El préstamo se devuelve a la dueña solo con el arma en depósito.
- [ ] En Inventario el arma se ve resaltada: "Prestada por X" en la que la recibe
  (con Devolver préstamo) y "Prestada a Y" en la dueña.
- [ ] Préstamo y devolución quedan en el historial del arma y en Movimientos (RNF-03).
- [ ] Administrador y enlace pueden prestar y devolver.

### RF-24 — Selección global de compañía y/o depósito
**Prioridad**: Alta
**Descripción**: Como usuario, quiero elegir con qué compañía y/o depósito trabajo
para que todo el sistema se filtre por esa combinación. Amplía RF-02.
**Criterios de aceptación**:

- [ ] La pantalla de selección muestra las compañías a un lado y los depósitos al otro.
  Hay que elegir al menos una de las dos y se pueden elegir ambas.
- [ ] El encabezado muestra la compañía y el depósito elegidos. La que no se eligió
  aparece como "Todas" o "Todos".
- [ ] Con un depósito elegido se ve solo lo que está **físicamente** en él. Un arma en
  mano no tiene depósito, así que no aparece.
- [ ] Soldados se filtra solo por compañía, porque los soldados no tienen depósito.
- [ ] Movimientos muestra solo las filas que tocan el depósito elegido. La munición
  asignada se filtra por el depósito del que salió.
- [ ] En los formularios, la compañía y el depósito elegidos vienen preseleccionados,
  pero se pueden cambiar.
- [ ] "Ver todas" quita ambos filtros. Sigue siendo contexto, no permiso (S-2).

### RF-25 — Usuario de solo consulta
**Prioridad**: Media
**Descripción**: Como administrador, quiero crear usuarios de solo consulta, sin
límite de cantidad, para dar visibilidad del inventario sin agregar sus correos a la
lista ni permitirles registrar nada. (Issue #35.)
**Criterios de aceptación**:

- [ ] Existe el rol **Consulta**. Solo un administrador crea, edita o desactiva estas cuentas,
  desde la pantalla de Usuarios.
- [ ] Un usuario consulta activo entra aunque su correo no esté en la lista. Administradores y
  enlaces siguen necesitando estar en la lista.
- [ ] Ve todas las pantallas de lectura (Inventario, Movimientos, Soldados, Consumo,
  Préstamos, Ajustes y datos maestros) y elige su compañía y/o depósito de trabajo.
- [ ] No puede entregar, devolver ni prestar (armas o consumo), ni crear, editar o borrar
  nada: esas rutas responden 403 y la interfaz no le muestra los botones.
- [ ] Puede cambiar su propia contraseña.

### RF-26 — Exportar respaldo en Excel
**Prioridad**: Media
**Descripción**: Como administrador, quiero descargar un Excel con todos los datos del
sistema, para tener un respaldo que pueda volver a cargar. (Issue #33.)
**Criterios de aceptación**:

- [ ] En Ajustes, solo el administrador ve "Exportar respaldo". Las demás personas reciben 403.
- [ ] El archivo `SIGA-respaldo-AAAAMMDD-HHMM.xlsx` trae una hoja `_meta` (formato, fecha,
  quién lo generó, versión de la base y conteos) y una hoja por tabla, relacionadas por ID.
  Incluye todas las compañías, sin importar la compañía de trabajo.
- [ ] Los usuarios van sin contraseña. Un texto que empieza por `=` sale como texto, no como
  fórmula. Exportar no cambia nada.

### RF-27 — Reestablecer respaldo
**Prioridad**: Media
**Descripción**: Como administrador, quiero cargar un respaldo de RF-26 para dejar el
sistema exactamente como estaba en ese momento. (Issue #34.)
**Criterios de aceptación**:

- [ ] Solo el administrador puede hacerlo. Primero se revisa todo el archivo y los errores
  se muestran con hoja, fila y columna, sin cambiar nada.
- [ ] Una vista previa muestra los conteos actuales y los del respaldo. Para confirmar hay
  que escribir `REESTABLECER`. Se recomienda exportar antes el estado actual, pero no se
  obliga.
- [ ] Es un reemplazo completo y todo o nada: conserva IDs, fechas, saldos y ubicaciones, y
  no recalcula ni registra movimientos nuevos.
- [ ] Los usuarios se cruzan por correo: no se borran ni se modifican, y los que faltan se
  crean inactivos.
- [ ] Un respaldo de otra versión de la base se rechaza.

### RF-28 — Acceso por módulo
**Prioridad**: Alta
**Descripción**: Como administrador, quiero indicar si cada usuario es de SIGA, del Log de
Inteligencia o de ambos, para que cada persona vea solo lo que le corresponde. (Issue #38.)
**Criterios de aceptación**:

- [ ] Al crear o editar un usuario se elige **Módulos**: SIGA, Log de Inteligencia o Ambos. Un
  administrador siempre tiene ambos.
- [ ] Con ambos módulos, al ingresar se elige a cuál ir. En el menú superior hay un selector
  para cambiar de módulo.
- [ ] Con un solo módulo se entra directo a ese módulo, y no se ve **absolutamente nada** del
  otro: sus rutas responden 403 y la interfaz no muestra enlaces, menús ni datos del otro módulo.
- [ ] Un usuario solo del Log de Inteligencia lo crea un administrador y no necesita estar en
  la lista de correos, igual que Consulta (RF-25).
- [ ] Los usuarios que ya existían conservan SIGA.

### RF-29 — Log de Inteligencia
**Prioridad**: Alta
**Descripción**: Como usuario del Log de Inteligencia, quiero registrar a las personas que pasan
por la unidad, con su foto y la fecha y hora automáticas, y consultar su historial. (Issue #38.)
**Criterios de aceptación**:

- [ ] Se escribe la cédula. Si la persona es nueva, se piden nombres, celular, procedencia,
  destino y foto. Si ya está registrada, se muestran sus datos y su foto y solo se piden
  procedencia y destino, precargados con los del último paso.
- [ ] Cada paso guarda automáticamente la fecha y hora y quién lo registró. Los pasos no se
  editan ni se borran.
- [ ] Hay un log de pasos, el más reciente primero, con búsqueda por cédula o nombre y filtro
  por fechas. Cada persona tiene una ficha con su foto y todos sus pasos.
- [ ] Solo el administrador corrige nombres, celular y foto de una persona. La cédula no cambia.
- [ ] Las fotos se comprimen al guardarse y solo las ven usuarios con el módulo. No hay enlaces
  públicos (ADR-0009).
- [ ] (Issue #46) En la interfaz cada paso se llama **ingreso**. Cada ingreso puede llevar,
  opcionalmente, el **vehículo**: tipo (se escribe; si ya existe se reutiliza sin importar
  mayúsculas ni tildes, si no se crea), placa colombiana (`ABC123` carro o `ABC12D` moto,
  guardada en mayúsculas) y foto (cámara o archivo, igual que la de la persona). Tipo y placa
  se precargan del último ingreso; la foto no. La ficha muestra el vehículo de cada ingreso y
  el Log busca también por placa.

## 7. Requerimientos no funcionales

| ID | Categoría | Requerimiento | Cómo se verifica |
|---|---|---|---|
| RNF-01 | Rendimiento | Búsqueda por serie < 2 s con ~1.800+ ítems. | Prueba con la carga real. |
| RNF-02 | Seguridad | Acceso por lista de correos (salvo el rol consulta, que crea un administrador, RF-25); acciones por rol; HTTPS. | Correo no autorizado (rechazado); acción de enlace sobre datos maestros (bloqueada). |
| RNF-03 | Trazabilidad | Todo movimiento (entrega/devolución/préstamo/baja) queda con usuario y fecha/hora, sin borrado silencioso. | Revisar historial tras cada tipo de movimiento. |
| RNF-04 | Usabilidad / Móvil | Interfaz en español, responsive (escritorio y celular) e instalable como PWA, usable por personal no técnico. | Prueba en celular por las 6 personas; instalar en pantalla de inicio. |
| RNF-05 | Disponibilidad | Accesible por internet; tolerante a conectividad intermitente (Apiay/Caruru). | Verificar acceso desde ambas sedes. |
| RNF-06 | Respaldo | Respaldo del inventario: el administrador lo exporta en Excel y lo reestablece (RF-26, RF-27). | Confirmar respaldo y restauración de prueba. |

## 8. Flujo principal

**Buscar un arma y ver quién la tiene**

1. El usuario ingresa y elige la compañía de trabajo.
2. Escribe el número de serie en la búsqueda.
3. Ve tipo, compañía, estado y ubicación; si está en mano, el soldado y compañía; si
   en depósito, cuál.

**Entregar un arma a un soldado**

1. El usuario ubica el arma por serie (en depósito).
2. Elige "Entregar" y un soldado de la misma compañía del arma.
3. El sistema la pasa a "en mano" y registra el movimiento.

**Prestar munición a otra compañía**

1. El usuario elige el lote de munición y la compañía origen (con existencia).
2. Indica cantidad y compañía destino.
3. El sistema descuenta de origen, suma a destino y registra el préstamo.

## 9. Datos

Fuente inicial: el Excel `ACTIVOS FIJOS COMPAÑIA.xlsx`, con **7 hojas** (una por
compañía) y bloques por denominación. Contiene ~1.800 ítems, casi todos con número
de serie individual; los **cascos** figuran "SIN SERIE" (se llevan por cantidad). La
**munición no está** en ese archivo y se incorporará aparte (por lote y cantidad).
El sistema maneja material de guerra (series, tipos, ubicaciones, cantidades) y datos
personales básicos de soldados (nombres y compañía) y de los 6 usuarios (correo). Por
la naturaleza militar, el acceso es restringido, los movimientos son trazables y la
información se respalda. Los elementos dados de baja se conservan (no se eliminan).

## 10. Restricciones y dependencias

- **Técnicas**: web accesible desde dos sedes remotas con conectividad limitada;
  escala pequeña (6 usuarios, ~2.000 ítems serializados + existencias de munición).
- **De negocio / plazos**: reemplazar el Excel y arrancar con la data cargada. Falta
  la lista completa de 6 correos con su rol, y el archivo/fuente de munición.
- **Integraciones externas**: carga inicial desde Excel.

## 11. Alcance por fases

| Fase | Contenido | Requerimientos |
|---|---|---|
| v2.0 | Acceso por módulo y Log de Inteligencia (registro de personas con foto). | RF-28, RF-29 |
| v2.1 | Vehículo (tipo, placa, foto) en cada ingreso del Log de Inteligencia; "paso" pasa a "ingreso". | RF-29 |
| v1 (MVP) | Acceso + roles, selección de compañía, CRUD de datos maestros, pelotones, material serializado (alta/ubicación/estado/movimientos/baja), existencias por cantidad y préstamo de munición, entrega/devolución de existencias a un soldado, grado del soldado, búsqueda, campos personalizados, carga inicial serializada, ficha del soldado, cédula del soldado, devolución de préstamos de munición, préstamo temporal de armamento, selección global de compañía y/o depósito, usuario de solo consulta, respaldo en Excel (exportar y reestablecer), y app **móvil responsive e instalable (PWA)**. | RF-01 a RF-27 |
| Siguiente | Importador de Excel autoservicio, carga de munición inicial, reportes/exportes, tablero de resumen por compañía, acuse de entrega. | — |
| Algún día | Multi-unidad con configurador, app móvil, escaneo de serie. | — |

## 12. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Series duplicadas/inconsistentes en el Excel. | Carga sucia. | Validar unicidad e informar conflictos antes de cargar. |
| Denominaciones escritas distinto entre hojas (p. ej. "VOSIRES"/"VISORES", "AMETRALALDORAS"). | Catálogo con duplicados. | Normalizar denominaciones al cargar; mapa de equivalencias. |
| Falta la fuente de munición y la lista completa de correos/roles. | Bloquea parte del v1. | David entrega ambos antes del despliegue (P-1, P-6). |
| Conectividad limitada en Apiay/Caruru. | Uso interrumpido. | Hosting confiable; UI liviana. |

## 13. Supuestos

- S-1: "Unidad" del soldado = su **compañía**. Una sola unidad (Batallón de Selva No. 52).
- S-2: La selección de compañía y/o depósito al ingresar (RF-02, RF-24) es **contexto
  de trabajo**, no restricción de permisos: los 6 usuarios ven todas las compañías y
  todos los depósitos.
- S-3: **Administrador** = comandante, auxiliar y bodegueros; **enlace** = los 2 de
  movimientos (confirmado por David, P-2).
- S-4: La munición se controla por **lote + cantidad** y **se presta entre compañías**
  (confirmado por David, P-4). Desde v1.6 el material serializado también puede
  prestarse temporalmente, sin cambiar su compañía dueña (RF-23).
- S-5: Las bajas son poco frecuentes (daño, pérdida o robo).
- S-6: La carga inicial serializada la hace John con un script desde el Excel.
- S-7: Los cascos "SIN SERIE" se llevan por cantidad por compañía (no se prestan entre
  compañías salvo indicación contraria).
- S-8: El **pelotón** es un dato del soldado (4 por compañía), editable manualmente; el
  arma no tiene pelotón propio, se deriva del soldado que la tiene (confirmado por David).

## 14. Preguntas abiertas

| # | Pregunta | Quién decide | Para cuándo |
|---|---|---|---|
| P-1 | Los 6 correos completos y su rol. Hasta ahora: Davidbg91, Jhon1991losada, Pololuis500. | David | Antes del despliegue |
| P-5 | Confirmar el mapeo de códigos a nombres: A=Alcatraz, B=Bisonte, C=Córsega, D=Delta, E=Escorpión (ASPC e IR igual). | David | Antes de la carga |
| P-6 | Munición: el archivo trae MATERIAL + cantidad (CARGOS SAP), falta el **número de lote** por cada material/compañía. David lo agregará. | David | Antes de la carga de munición |
| P-7 | ¿Los cascos y otros elementos sin serie se prestan entre compañías, o solo la munición? | David | Fase siguiente |
| P-8 | Log de Inteligencia: ¿la foto es obligatoria al registrar una persona nueva? Hoy: sí. | David | — |
| P-9 | ¿El celular es obligatorio? Hoy: sí, de 7 a 15 dígitos. | David | — |
| P-10 | ¿Procedencia y destino son texto libre o un catálogo? Hoy: texto libre con sugerencias. | David | — |
| P-11 | ¿Un usuario Consulta de SIGA con el módulo de Inteligencia puede registrar pasos? Hoy: sí. | David | — |
| P-12 | ¿Cuánto tiempo se conservan los registros y las fotos del log (habeas data)? Hoy: sin borrado. Incluye fotos de vehículos y placas (#46). | David | — |
| P-13 | ¿Un administrador debe poder corregir o fusionar tipos de vehículo mal escritos? Hoy: el catálogo solo crece. | David | — |
| P-14 | ¿Qué se registra si el vehículo es extranjero, diplomático o no tiene placa? Hoy: la placa se deja vacía. | David | — |

## Anexo A — Catálogo real de material (del Excel), por categoría

- **Fusiles** (serie): GALIL AR, GALIL AR PLUS, ACE-23, FUSIL AR.
- **Ametralladoras** (serie): M-60 E-4, M-249, M-2 HB QCB (.50).
- **Lanzagranadas** (serie): TIPO MK1, MK-19 MOD-3, TIPO MGL.
- **Morteros** (serie): 81 mm (C-576 T/C), SOLTAN, B-500, C-06 L/A, tipo comando.
- **Pistolas** (serie): PX4 STORM, PRIETO BERETTA.
- **Visores nocturnos** (serie): AN PVS 14, AN PVS 7B, duales/dobles.
- **Cascos** (cantidad): BALISTICO HELMET KEVLAR N. III (SIN SERIE).
- **Munición y consumibles** (cantidad, columna CARGOS SAP; lote pendiente): munición
  5.56 mm, 5.56 eslabonada, 7.62 mm, 7.62 eslabonada, 12.7×99 (.50), 9 mm; granadas
  40 mm (40×46 / 40×53 HE), IMC 60 mm y 81 mm, de mano M26, de humo, de práctica;
  además magazines (MAGAZINE,CARTRIDGE), compás magnético y cañones de repuesto (M60/.50).
