# SIGA — proyecto Django

[![CI](https://github.com/Jhond521/MilitaryInventory/actions/workflows/ci.yml/badge.svg)](https://github.com/Jhond521/MilitaryInventory/actions/workflows/ci.yml)

Esta carpeta contiene la aplicación Django de **SIGA (Sistema de Inventario y Gestión de
Armamento)** y del módulo **Log de Inteligencia**.

La documentación completa del proyecto está en el **[README de la raíz del repositorio](../README.md)**:
funcionalidades, roles, stack, puesta en marcha, despliegue y flujo de trabajo.

## Arranque rápido

```bash
# Python local + SQLite
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e . --group dev
cp .env.example .env              # agrega tu correo a AUTHORIZED_EMAILS
python manage.py migrate
python manage.py seed_initial
python manage.py createsuperuser
python manage.py runserver        # http://localhost:8000/cuenta/login/

# o Docker + Postgres
docker compose up -d --build
docker compose exec web python manage.py seed_initial
docker compose exec web python manage.py createsuperuser
```

## Tests

```bash
ruff check . && python -m pytest
```

## Más documentación

- [`docs/PRD.md`](docs/PRD.md): requerimientos del producto.
- [`docs/backlog.md`](docs/backlog.md): historias y estado.
- [`docs/adr/`](docs/adr/): decisiones de arquitectura.
- [`CLAUDE.md`](CLAUDE.md): guía técnica (reglas de dominio, permisos, convenciones).
