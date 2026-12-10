# SIGA — Sistema de Inventario y Gestión de Armamento

[![CI](https://github.com/Jhond521/MilitaryInventory/actions/workflows/ci.yml/badge.svg)](https://github.com/Jhond521/MilitaryInventory/actions/workflows/ci.yml)

Aplicación web interna para llevar el inventario de armamento de un batallón (Batallón de Selva
No. 52). Cada arma se identifica por su **número de serie**, pertenece a una **compañía** y está
**en mano** (asignada a un soldado) o **en depósito**. La munición y el material sin serie se
controlan **por cantidad**. Funciona desde el celular y se instala como app (PWA).

Además incluye un segundo módulo, aislado del primero: el **Log de Inteligencia**, que registra a
las personas que pasan por la unidad.

> Proyecto cerrado de uso interno. El detalle completo está en
> [`docs/PRD.md`](military-inventory-scaffold/docs/PRD.md).

---

## Tabla de contenido

- [Funcionalidades](#funcionalidades)
- [Roles y módulos](#roles-y-módulos)
- [Stack tecnológico](#stack-tecnológico)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Puesta en marcha local](#puesta-en-marcha-local)
- [Tests y calidad](#tests-y-calidad)
- [Comandos de gestión](#comandos-de-gestión)
- [Ambientes y despliegue](#ambientes-y-despliegue)
- [Flujo de trabajo (Kanban + Claude Code)](#flujo-de-trabajo-kanban--claude-code)
- [Documentación](#documentación)

---

## Funcionalidades

### SIGA — Inventario de armamento

| Área | Qué permite | Requerimientos |
|---|---|---|
| **Acceso** | Login por correo y contraseña. Solo los correos de una lista blanca pueden entrar, salvo el rol consulta. Cada usuario tiene un rol. | RF-01, RF-25 |
| **Compañía/depósito de trabajo** | Al entrar, el usuario elige compañía y/o depósito. Las listas se filtran por esa elección, pero no restringen permisos: siempre se puede "ver todas". | RF-02, RF-24 |
| **Datos maestros** | Compañías, depósitos, pelotones (4 por compañía), tipos de material y campos personalizados. | RF-03…RF-05, RF-16 |
| **Soldados** | Alta con cédula única, grado (selector agrupado) y pelotón. La ficha del soldado muestra todo lo que tiene a cargo y su historial. | RF-06, RF-19…RF-21 |
| **Armamento serializado** | Alta por número de serie, campos personalizados y ubicación (en mano / en depósito). La baja conserva el registro. | RF-07…RF-09, RF-11 |
| **Movimientos** | Entregar a un soldado y devolver al depósito. Cada movimiento queda registrado: quién, cuándo y qué. Historial unificado. | RF-10 |
| **Préstamo de armamento** | Préstamo temporal entre compañías. La compañía dueña nunca cambia. | RF-23 |
| **Consumo (munición y material sin serie)** | Existencias por compañía, depósito y lote. Entrega y devolución a soldados. | RF-14, RF-18 |
| **Préstamo de munición** | Préstamo entre compañías con devolución total o parcial y saldo pendiente. | RF-15, RF-22 |
| **Búsqueda global** | Por serie o por cualquier dato, incluidos los campos personalizados. | RF-12 |
| **Carga inicial** | Importación del inventario serializado desde Excel. Valida todo antes de guardar, así que no crea nada si hay un solo conflicto. | RF-13 |
| **Respaldo** | Exportar todo a Excel y restaurarlo (reemplazo completo), solo administradores. | RF-26, RF-27 |
| **Móvil / PWA** | Diseño mobile-first, navegación inferior e instalable en la pantalla de inicio. | RF-17 |

### Log de Inteligencia

- Registro de personas: cédula (única), nombres, celular, foto, procedencia y destino. La fecha y
  la hora las pone el sistema.
- Cada paso queda en un historial que no se puede editar ni borrar. El log se agrupa por persona,
  y la ficha muestra todos sus pasos.
- Las fotos se comprimen y se guardan en un bucket privado. Solo las ven usuarios con el módulo,
  a través de una vista autenticada.
- Está totalmente aislado de SIGA: quien no tiene el módulo recibe 403 y no ve nada de él.

---

## Roles y módulos

| Rol | Puede |
|---|---|
| **Administrador** | Todo: datos maestros, altas y bajas de material, usuarios, respaldo y movimientos. |
| **Enlace** | Ver y buscar, registrar movimientos (entregar, devolver, prestar) y **añadir soldados** (#43). No edita ni borra datos maestros. |
| **Consulta** | Solo ver y buscar. No necesita estar en la lista de correos: lo crea un administrador. |

Cada usuario tiene además un **módulo**: `SIGA`, `INTELIGENCIA` o `AMBOS`. El administrador
siempre tiene ambos. Los permisos están en `apps/accounts/permissions.py`, que define los
decoradores `requiere_admin`, `requiere_operador` y `requiere_autorizado`. El aislamiento entre
módulos lo aplica `ModuloMiddleware`.

---

## Stack tecnológico

- **Python 3.12+** y **Django 5.2 LTS**. No usa `django.contrib.admin`: todas las pantallas son
  vistas propias (ADR-0004).
- **PostgreSQL** en producción y en Docker. **SQLite** en desarrollo local si no hay `DATABASE_URL`.
- **Plantillas Django** renderizadas en el servidor, CSS propio mobile-first (`static/css/mobile.css`)
  y PWA (manifest y service worker).
- **Pillow** para las fotos, **django-storages (S3)** para el bucket y **openpyxl** para Excel.
- **gunicorn** y **whitenoise** en producción.
- **pytest + pytest-django** para los tests y **ruff** para lint.
- **Railway** para el despliegue (dev y producción) y **GitHub Actions** para CI.

---

## Estructura del repositorio

```
MilitaryInventory/
├── README.md                     ← este archivo
├── .github/workflows/ci.yml      ← CI: ruff + pytest en cada push y PR
├── .claude/                      ← comandos de flujo de Claude Code y QA automático
│   ├── commands/                 ←   /enriquecer-todo, /desarrollar, /publicar-dev, /probar-dev, …
│   ├── kanban.md                 ←   helper de GitHub Projects (IDs del tablero)
│   └── qa/                       ←   smoke_dev.py, run_smoke_dev.sh y specs/issue-N.json
└── military-inventory-scaffold/  ← el proyecto Django
    ├── config/                   ←   settings, urls (/health/, /manifest.json, /sw.js), wsgi
    ├── apps/
    │   ├── accounts/             ←   usuario por correo, roles, módulos, permisos, login, usuarios
    │   ├── inventory/            ←   dominio SIGA: armamento, soldados, existencias, préstamos, respaldo
    │   └── inteligencia/         ←   Log de Inteligencia: Persona, Paso, fotos
    ├── templates/                ←   toda la interfaz (accounts, inventory, inteligencia)
    ├── static/                   ←   CSS, íconos, manifest.json, sw.js
    ├── design_specs/             ←   maquetas de diseño de referencia
    ├── docs/                     ←   PRD, backlog y ADRs
    ├── CLAUDE.md                 ←   guía técnica del proyecto (reglas de dominio, convenciones)
    ├── pyproject.toml            ←   dependencias y configuración de ruff/pytest
    ├── Dockerfile, docker-compose.yml, Procfile
    └── .env.example              ←   variables de entorno documentadas
```

---

## Puesta en marcha local

Todos los comandos se corren dentro de `military-inventory-scaffold/`.

### Opción A — Python local con SQLite

Requiere Python 3.12+. Si el sistema no lo trae, una forma simple es usar
[uv](https://docs.astral.sh/uv/) con `uv python install 3.12`.

```bash
cd military-inventory-scaffold
python3.12 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e . --group dev                              # o: uv pip install -e . --group dev
cp .env.example .env                                      # y ajusta los valores

python manage.py migrate
python manage.py seed_initial       # 1 unidad, 7 compañías, 2 depósitos, 28 pelotones, 36 tipos
python manage.py createsuperuser    # primer usuario, rol ADMIN (el login es el correo)
python manage.py runserver          # http://localhost:8000  (login en /cuenta/login/)
```

> El login de administradores y enlaces solo acepta correos que estén en `AUTHORIZED_EMAILS`
> del `.env`. Agrega el tuyo antes de entrar.

### Opción B — Docker con PostgreSQL

Requiere Docker Desktop.

```bash
cd military-inventory-scaffold
cp .env.example .env
docker compose up -d --build                              # db (Postgres 16) + web (Django)
docker compose exec web python manage.py seed_initial
docker compose exec web python manage.py createsuperuser
```

- App: http://localhost:8000. Postgres queda expuesto en `localhost:5433`.
- El código está montado en el contenedor y el servidor recarga solo cuando cambias algo.
- Útiles: `docker compose logs -f web`, `docker compose down`. Los datos quedan en el volumen
  `pgdata`.

### Variables de entorno principales (`.env`)

| Variable | Para qué |
|---|---|
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | Configuración básica de Django. |
| `DATABASE_URL` | Postgres. Si se deja vacía, usa SQLite (`db.sqlite3`). |
| `AUTHORIZED_EMAILS` | Lista blanca de correos (separados por comas) que pueden iniciar sesión. |
| `DEFAULT_UNIDAD` | Nombre de la unidad que crea `seed_initial`. |
| `AWS_S3_BUCKET_NAME`, `AWS_ENDPOINT_URL`, `AWS_*` | Bucket privado para las fotos del Log de Inteligencia. Si se deja vacío, usa `media/` local. |

---

## Tests y calidad

```bash
ruff check .                                    # lint
python -m pytest                                # toda la suite
python -m pytest apps/inventory/test_enlace_soldados.py   # un archivo
python manage.py makemigrations --check --dry-run         # no deben faltar migraciones
```

GitHub Actions corre `ruff check .` y `python -m pytest` en cada push y en cada pull request.

---

## Comandos de gestión

| Comando | Qué hace |
|---|---|
| `python manage.py seed_initial` | Siembra idempotente de los datos maestros: unidad, compañías, depósitos, pelotones y tipos. |
| `python manage.py importar_armamento archivo.xlsx --deposito Apiay --dry-run` | Valida la carga inicial desde Excel sin guardar nada. |
| `python manage.py importar_armamento archivo.xlsx --deposito Apiay` | Carga el inventario serializado. Es todo o nada. |
| `python manage.py createsuperuser` | Crea un usuario con rol ADMIN. |
| `python manage.py changepassword <correo>` | Cambia la contraseña de un usuario. |

---

## Ambientes y despliegue

| Ambiente | Rama | Servicio Railway | Se despliega cuando… |
|---|---|---|---|
| **Dev** | `develop` | `web` (entorno `dev`) | hay un push a `develop` |
| **Producción** | `main` | `web-prod` (entorno `production`) | se hace merge del PR `develop → main` |

- El `Procfile` aplica las migraciones al desplegar y sirve con gunicorn.
- Cada ambiente usa su propio Postgres de Railway. Las fotos van a un Railway Storage Bucket
  (ADR-0009).
- Las variables se configuran en Railway: `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`,
  `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL`, `AUTHORIZED_EMAILS` y las `AWS_*` del bucket.
- `GET /health/` devuelve `{"status": "ok"}` y se usa para verificar cada despliegue.
- **Nunca** se hace push directo a `main`: todo pasa por PR con CI en verde.

Herramientas necesarias para operar los despliegues: `gh` (con permiso `project`) y la CLI de
`railway` con sesión iniciada. `railway ssh` requiere además una llave SSH registrada en Railway
(`railway ssh keys add`).

---

## Flujo de trabajo (Kanban + Claude Code)

Los tickets son issues de GitHub en el tablero **Military Kanban** (GitHub Projects #3):

**Backlog → Ready → In progress → In review → Done**

El ciclo se maneja con comandos de Claude Code, definidos en `.claude/commands/`:

| Comando | Qué hace | Tarjeta |
|---|---|---|
| `/enriquecer-todo` | Completa los tickets con contexto, alcance y criterios de aceptación numerados (AC-k) y verificables. | Backlog → Ready |
| `/desarrollar <#>` | Implementa el ticket en `develop`, con un test por cada AC, y lo deja para prueba local. | Ready → In progress |
| `/publicar-dev <#>` | Hace push a `develop` (deploy a dev) y lanza el QA automático. | In progress → In review |
| `/probar-dev [#…]` | QA automático: prueba cada AC con tests y contra dev, y corre la regresión. Si todo pasa, despliega a producción. | In review → Done |
| `/desplegar-prod` | PR `develop → main`, CI y merge, con lo que desplegó a producción. | → Done |
| `/quick-fix <#>` | Corre todo el pipeline sin pausas. Solo para cambios pequeños y de bajo riesgo. | Backlog → Done |

**QA automático** (`.claude/qa/`):
- `smoke_dev.py` se ejecuta dentro del contenedor de dev. Usa el cliente de pruebas de Django en
  una transacción que siempre se revierte, así que en dev no queda ningún dato.
- Cada ticket aprobado deja `specs/issue-<N>.json`, con un check por cada AC. Esos specs se
  vuelven a correr como regresión en cada QA.
- Producción nunca se prueba por SSH: solo se consulta `/health/`.

Más detalle en [`.claude/commands/README.md`](.claude/commands/README.md).

---

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/PRD.md`](military-inventory-scaffold/docs/PRD.md) | Requerimientos del producto (RF-01…RF-29), usuarios, reglas y alcance. |
| [`docs/backlog.md`](military-inventory-scaffold/docs/backlog.md) | Épicas, historias y estado de cada una. |
| [`docs/adr/`](military-inventory-scaffold/docs/adr/) | Decisiones de arquitectura (ADR-0001…0009). |
| [`CLAUDE.md`](military-inventory-scaffold/CLAUDE.md) | Guía técnica: reglas de dominio, permisos y convenciones. |
| [`design_specs/`](military-inventory-scaffold/design_specs/) | Maquetas de las pantallas principales. |

**Decisiones de arquitectura (ADRs):**
- 0001 — Stack tecnológico.
- 0002 — Modelo de dominio alineado al PRD.
- 0003 — Interfaz móvil como superficie principal.
- 0004 — Se retira el admin de Django.
- 0005 — Entrega de existencias a soldados.
- 0006 — Devolución de préstamos de munición.
- 0007 — Préstamo de armamento entre compañías.
- 0008 — Respaldo en Excel por reemplazo completo.
- 0009 — Módulos (SIGA / Inteligencia) y fotos en bucket privado.

**Convenciones:** código y commits en inglés (Conventional Commits). PRD, backlog e interfaz en
español. Todo cambio de comportamiento lleva su test.
