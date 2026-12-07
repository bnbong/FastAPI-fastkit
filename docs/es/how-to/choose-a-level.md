# Elige un nivel o un ejemplo

`fastkit init` crea un proyecto en uno de cinco niveles, desde un único `main.py` hasta una estructura de producción. En su lugar, `fastkit init --template` copia uno de los cinco proyectos de ejemplo. Esta página te ayuda a elegir.

## Elige según lo que necesitas

| Quieres | Ejecuta |
|---|---|
| Aprender FastAPI con un solo archivo | `fastkit init` (nivel `hello`, el que se usa por defecto) |
| Escribir un servicio pequeño o un prototipo con configuración | `fastkit init --level single-file` |
| Dividir el código por capas: rutas, CRUD, esquemas | `fastkit init --level layered` |
| Hacer crecer una API por áreas de negocio | `fastkit init --level domain` |
| Desplegar con base de datos, cuentas, CI y Docker | `fastkit init --level production` |
| Ver un mismo envoltorio en todos los responses, incluidos los errores | `fastkit init --template fastapi-custom-response` |
| Empezar con cuentas reales: tokens de acceso y de actualización | `fastkit init --template fastapi-auth-jwt` |
| Construir sobre SQLModel y Alembic | `fastkit init --template fastapi-sqlmodel` |
| Exponer tu API a clientes de IA como herramientas MCP | `fastkit init --template fastapi-mcp` |
| Transmitir en streaming la respuesta de Claude en un chat, con un bucle de llamadas a herramientas | `fastkit init --template fastapi-llm-agent` |

Los niveles en detalle:

<!-- fastkit:generated levels -->

| Nivel | Descripción | Plantilla | Pregunta por la base de datos | Qué leer primero |
| --- | --- | --- | --- | --- |
| `hello` | Un solo main.py con 3 endpoints y datos en memoria, además de pruebas. | `fastapi-hello` | No | Lee `main.py` de principio a fin: cada comentario enlaza a la página del tutorial de FastAPI que explica ese código. |
| `single-file` | Toda la aplicación en un solo módulo; el proyecto incluye configuración y pruebas. | `fastapi-single-module` (preset `single-module`) | Sí (por defecto: None) | Lee `src/main.py`: la configuración, la aplicación y sus rutas están en un solo módulo. |
| `layered` | Capas separadas: rutas, CRUD, esquemas y configuración central (core). | `fastapi-default` (preset `classic-layered`) | Sí (por defecto: None) | Lee `src/main.py` y después `src/api/routes/items.py`, `src/crud/items.py` y `src/schemas/items.py`. |
| `domain` | Un paquete por dominio, con router, servicio y repositorio. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: None) | Lee `src/app/main.py` y después, en `src/app/domains/items/`, `router.py`, `service.py` y `repository.py`. |
| `production` | Lo mismo que domain, más PostgreSQL, Alembic, JWT, CI y Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: PostgreSQL) | Lee `src/app/main.py` y después `src/app/domains/items/`; README.md describe cada funcionalidad seleccionada. |

<!-- /fastkit:generated -->

[Empieza con un proyecto de ejemplo](example-projects.md) describe los cinco ejemplos.

## Niveles o `--template`

Un nivel es una plantilla de partida más las opciones que eliges sobre ella: una base de datos en todos los niveles posteriores a `hello` y las funcionalidades del paso de personalización ([Personaliza las funcionalidades](customise-features.md)). fastkit escribe en el proyecto el código de cada opción elegida.

`--template` copia una plantilla tal como es. No acepta opciones de base de datos ni de funcionalidades:

```console
$ fastkit init --template fastapi-default --level layered --project-name orders
╭────────────────── Error ───────────────────╮
│ ❌ Use --template or --level, not both.    │
╰────────────────────────────────────────────╯
$ fastkit init --template fastapi-default --feature authentication=JWT --project-name orders
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ --template copies the template as it is; --feature applies to levels. │
╰──────────────────────────────────────────────────────────────────────────╯
```

`fastkit list-templates` enumera todas las plantillas, de la más sencilla a la más elaborada. Las cuatro primeras son las plantillas en las que se basan los niveles.

## Qué añade cada nivel

Estas listas provienen de proyectos creados con `fastkit init --level <level> --no-venv -y`, sin ninguna otra opción.

- **`hello`**: `main.py`, `tests/test_main.py`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `README.md` y `.gitignore`. No tiene módulo de configuración ni secreto.
- **`single-file`**: la aplicación pasa a `src/main.py`, que también contiene la configuración. Añade `.env` (con una `SECRET_KEY` única) y `.env.example`, `.gitattributes`, y `tests/conftest.py` y `tests/test_config.py`. A partir de este nivel, `pyproject.toml` contiene la configuración de pytest y de cobertura, y las dependencias de desarrollo incluyen pytest-cov y ruff.
- **`layered`**: un paquete por capa dentro de `src/`: `api/` (`api.py`, `deps.py`, `routes/items.py`), `core/` (`config.py`, `pagination.py`, `responses.py`), `crud/items.py` y `schemas/items.py`. Los ítems se guardan en `src/mocks/mock_items.json`. Añade `scripts/` (`format.sh`, `lint.sh`, `run-server.sh`, `test.sh`) y pruebas para la API de ítems y para su almacén.
- **`domain`**: el código pasa a `src/app/`. Cada área de negocio es un paquete dentro de `src/app/domains/`; el ejemplo `items/` contiene `router.py`, `service.py`, `repository.py`, `schemas.py` y `models.py`. `src/app/api/health.py` sirve `/health`, y `src/app/db/memory.py` guarda los ítems en memoria.
- **`production`**: la estructura de `domain` con PostgreSQL (`src/app/core/database.py`), Alembic (`alembic.ini`, `alembic/`, `scripts/migrate.sh`), cuentas con JWT (`src/app/domains/auth/`), una sonda de preparación o readiness (`src/app/features/readiness.py`), logs estructurados (`src/app/logging_config.py`), un `Dockerfile`, `docker-compose.yml`, `.dockerignore` y `.github/workflows/test.yml`.

[Proyectos generados](../reference/generated-projects.md) describe lo que tienen en común los proyectos de los niveles posteriores a `hello`.

## Sube de nivel más adelante

fastkit no convierte un proyecto a otro nivel. Cuando quieras más estructura, crea un proyecto nuevo en el nivel siguiente y mueve tu código a él.

El panel «Next steps» de cada nivel indica ese comando; por ejemplo, en un proyecto `hello`:

```console
...
│ 7. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
...
```

[Pasa a una estructura por dominios y a una base de datos](../learn/migrate.md) recorre paso a paso uno de estos cambios.
