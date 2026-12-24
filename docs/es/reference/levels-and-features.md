# Niveles y funcionalidades

Esta página recoge lo que puede crear `fastkit init`:

- los cinco niveles;
- las opciones de funcionalidades y las reglas que las relacionan;
- los gestores de paquetes;
- los proyectos de ejemplo.

Las tablas salen del catálogo, el mismo que leen la línea de comandos y el generador web.

[Elige un nivel](../how-to/choose-a-level.md) y [Personaliza las funcionalidades](../how-to/customise-features.md) explican cómo elegirlos.

## Niveles

<!-- fastkit:generated levels -->

| Nivel | Descripción | Plantilla | Pregunta por la base de datos | Qué leer primero |
| --- | --- | --- | --- | --- |
| `hello` | Un solo main.py con 3 endpoints y datos en memoria, además de pruebas. | `fastapi-hello` | No | Lee `main.py` de principio a fin: cada comentario enlaza a la página del tutorial de FastAPI que explica ese código. |
| `single-file` | Toda la aplicación en un solo módulo; el proyecto incluye configuración y pruebas. | `fastapi-single-module` (preset `single-module`) | Sí (por defecto: None) | Lee `src/main.py`: la configuración, la aplicación y sus rutas están en un solo módulo. |
| `layered` | Capas separadas: rutas, CRUD, esquemas y configuración central (core). | `fastapi-default` (preset `classic-layered`) | Sí (por defecto: None) | Lee `src/main.py` y después `src/api/routes/items.py`, `src/crud/items.py` y `src/schemas/items.py`. |
| `domain` | Un paquete por dominio, con router, servicio y repositorio. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: None) | Lee `src/app/main.py` y después, en `src/app/domains/items/`, `router.py`, `service.py` y `repository.py`. |
| `production` | Lo mismo que domain, más PostgreSQL, Alembic, JWT, CI y Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: PostgreSQL) | Lee `src/app/main.py` y después `src/app/domains/items/`; README.md describe cada funcionalidad seleccionada. |

<!-- /fastkit:generated -->

`hello` copia `fastapi-hello` tal cual y no admite opciones de funcionalidades. Cada uno de los demás niveles indica un preset, y el preset indica la plantilla de la que parte el proyecto.

`production` es el preset `domain-starter` con una selección fija adicional:

- PostgreSQL;
- Alembic;
- JWT;
- Coverage;
- logs estructurados;
- ruff;
- GitHub Actions;
- Docker;
- docker-compose.

Puedes cambiar esa selección en el paso de personalización o con `--feature`.

Los archivos de configuración de fastkit 1.x que indican el preset `minimal` se siguen cargando: ahora `minimal` significa `single-module`.

## Dónde van los archivos generados

Cada preset coloca los módulos que generan las funcionalidades junto al código propio de la plantilla:

| Módulo | `single-module` (`single-file`) | `classic-layered` (`layered`) | `domain-starter` (`domain`, `production`) |
| --- | --- | --- | --- |
| Configuración | `src/main.py`; `src/core/config.py` en cuanto un módulo generado la lee | `src/core/config.py` | `src/app/core/config.py` |
| Base de datos | `src/core/database.py` | `src/core/database.py` | `src/app/core/database.py` |
| Autenticación | `src/auth/` | `src/auth/` | `src/app/domains/auth/` |
| Sonda de preparación (readiness), con una base de datos o una caché Redis | `src/features/readiness.py` | `src/features/readiness.py` | `src/app/features/readiness.py` |
| Paginación | `src/core/pagination.py` cuando se seleccionan funcionalidades | `src/core/pagination.py` | `src/app/core/pagination.py` |

Los módulos generados leen su configuración del módulo de configuración, que carga `.env`.

Con `layered`, `domain` o `production` y PostgreSQL, MySQL o SQLite, la API de ejemplo `/items` guarda sus ítems en esa base de datos. Con MongoDB o Redis, la API mantiene su propio almacén, y fastkit lo indica en una nota y en `README.md`.

## Herramientas de pruebas y de lint

| Nivel | Dependencias de desarrollo | Configuración de las herramientas |
| --- | --- | --- |
| `hello` | pytest, httpx | `[tool.pytest.ini_options]` en `pyproject.toml` |
| `single-file` | pytest, pytest-cov, httpx, black, isort, mypy, ruff | `pyproject.toml`: pytest, coverage, black, isort, mypy y ruff |
| `layered`, `domain` | las mismas | la misma, más `scripts/lint.sh` (black, isort, `mypy src`, `ruff check`) |
| `production` | las mismas, más aiosqlite, httpx2 y pytest-asyncio | la misma |

`uv run pytest --cov` informa de la cobertura en todos los niveles posteriores a `hello`.

Cuando seleccionas funcionalidades, fastkit también escribe un `conftest.py` en la raíz del proyecto que define una configuración exclusiva para las pruebas antes de que estas importen la aplicación.

## Cómo se conectan las funcionalidades en main.py

Todos los niveles conservan el `main.py` de la plantilla. fastkit añade cada funcionalidad en dos líneas de comentario de ese archivo:

- `# fastkit:imports`: las líneas de importación de los módulos generados.
- `# fastkit:routes`: una sentencia por funcionalidad. Los routers de negocio, como las rutas de autenticación, se montan bajo `settings.API_V1_PREFIX` (`/api/v1` por defecto); el router de lifespan de la base de datos y la sonda `/ready` se montan en la raíz.

La configuración de los middlewares, como `setup_logging(app)` para los logs estructurados, va encima del bloque de CORS, de modo que CORS sigue siendo el middleware más externo.

`fastkit --debug init` imprime una línea `Wired generated features into src/app/main.py: ...` que enumera lo que ha añadido fastkit.

## Lo que fastkit no cambia

fastkit solo cambia el `main.py` de una plantilla para añadir líneas de importación y sentencias sueltas en las dos líneas de comentario. No reescribe el código de la plantilla ni su lifespan: si una funcionalidad necesita hacer algo al arrancar o al apagarse la aplicación, lo aporta en su propio router.

La única excepción es `single-file`: cuando un módulo generado necesita la configuración, fastkit la mueve de `src/main.py` a `src/core/config.py` e imprime una nota, porque de lo contrario el módulo tendría que importar `src.main`.

## Funcionalidades {#features}

<!-- fastkit:generated features -->

### Base de datos

Elección de la base de datos y del ORM. Para elegir una opción, usa `--database OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `PostgreSQL` | PostgreSQL con SQLAlchemy asíncrono (asyncpg) | `asyncpg`, `sqlalchemy[asyncio]` |  | [Bases de datos SQL (relacionales)](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MySQL` | MySQL con SQLAlchemy asíncrono (aiomysql) | `aiomysql[rsa]`, `sqlalchemy[asyncio]` |  | [Bases de datos SQL (relacionales)](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MongoDB` | MongoDB con el cliente asíncrono de PyMongo | `pymongo>=4.13` |  | [Eventos de lifespan](https://fastapi.tiangolo.com/advanced/events/) |
| `Redis` | Redis como almacén de clave-valor (cliente asyncio de redis-py) | `redis[hiredis]` |  | [Eventos de lifespan](https://fastapi.tiangolo.com/advanced/events/) |
| `SQLite` | Archivo SQLite con SQLAlchemy asíncrono (aiosqlite), sin necesidad de servidor | `sqlalchemy[asyncio]`, `aiosqlite` |  | [Bases de datos SQL (relacionales)](https://fastapi.tiangolo.com/tutorial/sql-databases/) |

### Autenticación

Autenticación y autorización de usuarios. Para elegir una opción, usa `--feature authentication=OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `JWT` | Flujo de password de OAuth2 con JWT (recomendado para APIs) | `pyjwt[crypto]`, `pwdlib[argon2]`, `email-validator`, `python-multipart` |  | [OAuth2 con password (y hashing), Bearer con tokens JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `OAuth2` | OAuth2 con authlib | `authlib`, `itsdangerous`, `httpx2` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `FastAPI-Users` | Gestión completa de usuarios (JWT; solo bases de datos SQL) | `fastapi-users[sqlalchemy]>=15.0.5,<16` |  | [OAuth2 con password (y hashing), Bearer con tokens JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `Session-based` | Autenticación tradicional basada en sesiones | `itsdangerous`, `pwdlib[argon2]`, `email-validator` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |

### Tareas en segundo plano

Procesamiento de tareas en segundo plano. Para elegir una opción, usa `--feature async_tasks=OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `Celery` | Worker de Celery con Redis como broker | `celery[redis]`, `redis[hiredis]` |  | [Tareas en segundo plano](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| `Dramatiq` | Worker de Dramatiq con Redis como broker | `dramatiq[redis]`, `redis[hiredis]` |  | [Tareas en segundo plano](https://fastapi.tiangolo.com/tutorial/background-tasks/) |

### Pruebas

Framework y herramientas de pruebas. Para elegir una opción, usa `--feature testing=OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `Basic` | pytest + httpx para probar la API |  | `pytest`, `pytest-asyncio`, `httpx`, `httpx2` | [Pruebas](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Coverage` | Basic + cobertura de código |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2` | [Pruebas](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Advanced` | Coverage + faker + factory-boy para los fixtures |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2`, `faker`, `factory-boy` | [Pruebas](https://fastapi.tiangolo.com/tutorial/testing/) |

### Caché

Caché de responses y de datos. Para elegir una opción, usa `--feature caching=OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `Redis` | Caché de responses en Redis (fastapi-cache2) | `redis[hiredis]`, `fastapi-cache2`, `jinja2` |  | [Documentación](https://github.com/long2ice/fastapi-cache) |

### Monitorización

Monitorización y logs de la aplicación. Para elegir una opción, usa `--feature monitoring=OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `Loguru` | Logs mejorados con Loguru | `loguru` |  | [Documentación](https://loguru.readthedocs.io/en/stable/) |
| `OpenTelemetry` | Trazado distribuido y métricas | `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi`, `opentelemetry-exporter-otlp-proto-http` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Prometheus` | Instrumentación de métricas con Prometheus | `prometheus-client`, `prometheus-fastapi-instrumentator` |  | [Documentación](https://github.com/trallnag/prometheus-fastapi-instrumentator) |

### Utilidades

Utilidades y middleware adicionales. Para elegir una opción, usa `--feature utilities=OPTION`; separa varias opciones con comas.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `CORS` | Forma parte de todos los proyectos. |  |  | [CORS (Cross-Origin Resource Sharing)](https://fastapi.tiangolo.com/tutorial/cors/) |
| `Rate-Limiting` | Límites de requests a la API por cliente (limits) | `limits>=3.4` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Pagination` | Forma parte de todos los proyectos. |  |  | [Parámetros de query](https://fastapi.tiangolo.com/tutorial/query-params/) |
| `WebSocket` | Endpoint WebSocket de ejemplo (websockets) | `websockets` |  | [WebSockets](https://fastapi.tiangolo.com/advanced/websockets/) |

### Migraciones

Migraciones del esquema de la base de datos. Para elegir una opción, usa `--feature migrations=OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `Alembic` | alembic.ini + alembic/env.py asíncrono + scripts/migrate.sh | `alembic` |  | [Documentación](https://alembic.sqlalchemy.org/en/latest/) |

### Herramientas de desarrollo

Herramientas de desarrollo y configuración de CI. Para elegir una opción, usa `--feature tooling=OPTION`; separa varias opciones con comas.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `ruff` | Configuración de ruff + ruff-format en pyproject.toml (sustituye a black/isort) |  | `ruff` | [Documentación](https://docs.astral.sh/ruff/) |
| `pre-commit` | .pre-commit-config.yaml |  | `pre-commit` | [Documentación](https://pre-commit.com/) |
| `github-actions` | .github/workflows/test.yml (Python 3.12) |  |  | [Documentación](https://docs.github.com/en/actions) |
| `devcontainer` | .devcontainer/devcontainer.json |  |  | [Documentación](https://containers.dev/) |
| `makefile` | Makefile con install/test/lint/format/run |  |  | [Documentación](https://www.gnu.org/software/make/manual/make.html) |

### Logs

Formato de los logs de la aplicación. Para elegir una opción, usa `--feature logging=OPTION`.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `structured` | Logs en JSON + middleware de correlación X-Request-ID (solo la biblioteca estándar) |  |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |

### Despliegue

Archivos de despliegue con contenedores. Para elegir una opción, usa `--feature deployment=OPTION`; separa varias opciones con comas.

| Opción | Resumen | Paquetes de ejecución | Paquetes de desarrollo | Más información |
| --- | --- | --- | --- | --- |
| `Docker` | Genera un Dockerfile |  |  | [FastAPI en contenedores - Docker](https://fastapi.tiangolo.com/deployment/docker/) |
| `docker-compose` | Genera docker-compose.yml (incluye Docker) |  |  | [FastAPI en contenedores - Docker](https://fastapi.tiangolo.com/deployment/docker/) |

<!-- /fastkit:generated -->

## Reglas

<!-- fastkit:generated rules -->

- Elegir `FastAPI-Users` en «Autenticación» requiere `PostgreSQL`, `MySQL` o `SQLite` en «Base de datos».
- Elegir `docker-compose` en «Despliegue» también selecciona `Docker` en «Despliegue».
- Elegir `PostgreSQL` o `MySQL` en «Base de datos» añade `aiosqlite` (para desarrollo).
- Con `Redis` en «Caché» y `Celery` o `Dramatiq` en «Tareas en segundo plano»: Redis se usará tanto para la caché como para la cola de tareas (dependencia compartida).

<!-- /fastkit:generated -->

## Gestores de paquetes

<!-- fastkit:generated package-managers -->

| Gestor de paquetes | Archivo de dependencias | Descripción |
| --- | --- | --- |
| `pip` | `requirements.txt` | Gestor de paquetes estándar de Python |
| `uv` | `pyproject.toml` | Gestor de paquetes de Python rápido |
| `pdm` | `pyproject.toml` | Gestión moderna de dependencias de Python |
| `poetry` | `pyproject.toml` | Gestión de dependencias y empaquetado de Python |

<!-- /fastkit:generated -->

## Proyectos de ejemplo

<!-- fastkit:generated examples -->

| Plantilla | Descripción | Qué leer primero |
| --- | --- | --- |
| `fastapi-custom-response` | API asíncrona de gestión de ítems con un sistema de responses personalizado | Lee `src/main.py` y después `src/helper/responses.py` y `src/api/routes/items.py` para ver el envoltorio de los responses. |
| `fastapi-auth-jwt` | FastAPI con autenticación JWT | Lee `src/app/main.py` y después `src/app/domains/auth/` y `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI con SQLModel | Lee `src/app/main.py` y después `src/app/domains/items/` y `src/app/db/session.py`; el README explica cómo cambiar a PostgreSQL o MySQL. |
| `fastapi-mcp` | Proyecto FastAPI con MCP | Lee `src/main.py` y después `src/mcp_server/router.py` y `src/auth/`. |
| `fastapi-llm-agent` | Proyecto FastAPI con un agente LLM | Lee `src/app/main.py` y después `src/app/api/chat.py` y `src/app/llm/agent.py`. |
| `fastapi-report-worker` | Worker de FastAPI con SQLite para informes | Lee `src/main.py` y después `src/worker.py`. |

<!-- /fastkit:generated -->

## Conceptos de FastAPI {#fastapi-concepts}

<!-- fastkit:generated concepts -->

- [Primeros pasos](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [Parámetros de path](https://fastapi.tiangolo.com/tutorial/path-params/)
- [Parámetros de query](https://fastapi.tiangolo.com/tutorial/query-params/)
- [Request body](https://fastapi.tiangolo.com/tutorial/body/)
- [Modelo de response - tipo de retorno](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Código de estado del response](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [Manejo de errores](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Dependencias](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Dependencias con yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Aplicaciones más grandes - múltiples archivos](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Configuraciones y variables de entorno](https://fastapi.tiangolo.com/advanced/settings/)
- [Eventos de lifespan](https://fastapi.tiangolo.com/advanced/events/)
- [Bases de datos SQL (relacionales)](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [OAuth2 con password (y hashing), Bearer con tokens JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [CORS (Cross-Origin Resource Sharing)](https://fastapi.tiangolo.com/tutorial/cors/)
- [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/)
- [Pruebas](https://fastapi.tiangolo.com/tutorial/testing/)
- [Tareas en segundo plano](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)
- [FastAPI en contenedores - Docker](https://fastapi.tiangolo.com/deployment/docker/)
- [Concurrencia y async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->
