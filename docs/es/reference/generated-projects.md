# Proyectos generados

Esta página describe lo que tienen en común todos los proyectos que crea `fastkit init`:

- la API HTTP que sirven;
- su configuración;
- sus archivos de dependencias;
- el bloque de metadatos que leen los demás comandos de `fastkit`;
- los comentarios que fastkit deja en el código.

La página [Niveles y funcionalidades](levels-and-features.md) indica dónde coloca sus archivos cada nivel.

## API HTTP {#http-api}

Los niveles `layered`, `domain` y `production` sirven la misma API de ejemplo, y todos los recursos que añade `fastkit addroute` siguen las mismas reglas. Estas son las rutas de un proyecto `domain`:

| Método y path | Éxito | Errores |
| --- | --- | --- |
| `GET /health` | 200 `{"status": "ok"}` | |
| `GET /api/v1/items?limit=&offset=` | 200, una página de ítems | 422 |
| `POST /api/v1/items` | 201 con una cabecera `Location` | 422 |
| `GET /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PUT /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PATCH /api/v1/items/{item_id}` | 200 | 404, 422 |
| `DELETE /api/v1/items/{item_id}` | 204, cuerpo vacío | 404, 422 |

Las reglas que hay detrás de la tabla:

- Las rutas de negocio están bajo la opción de configuración `API_V1_PREFIX`, que vale `/api/v1` por defecto. Los paths no terminan en barra final.
- `GET /health` está en la raíz y responde sin pedir autenticación y sin acceder a ninguna base de datos.
- Con una base de datos o una caché Redis, se añade `GET /ready` en la raíz. Responde 200 `{"status": "ok"}`, o 503 `{"status": "unavailable"}` cuando una comprobación falla o tarda más de 2 segundos.
- Los endpoints de listado aceptan `limit` (de 1 a 100, 20 por defecto) y `offset` (0 o más) y devuelven `{"items": [...], "total": 0, "limit": 20, "offset": 0}`. Un valor fuera de rango provoca un response 422; no se ajusta al límite más cercano.
- `POST` responde 201 con una cabecera `Location` que contiene la URL completa del nuevo ítem.
- `PUT` reemplaza el ítem y acepta el mismo cuerpo que `POST`. `PATCH` cambia solo los campos que envías.
- `DELETE` responde 204 con el cuerpo vacío.
- Si el ítem no existe, el response es 404 con `{"detail": "Item not found"}`. Todos los responses 401 llevan una cabecera `WWW-Authenticate`.
- Los cuerpos de los requests y de los responses usan los esquemas `ItemCreate` (`POST`, `PUT`), `ItemUpdate` (`PATCH`) e `ItemRead` (responses). El response de listado es `Page[ItemRead]`.

Los campos de un ítem cambian según el nivel. Los ítems de `layered` tienen `name`, `description`, `price` y `category`; los de `domain` y `production` tienen `name`, `price` e `in_stock`.

`production` añade:

- `POST /api/v1/auth/register`;
- `POST /api/v1/auth/token` (con codificación de formulario);
- `GET /api/v1/users/me`;
- `GET /api/v1/users/{user_id}`.

Hay dos niveles más pequeños. `hello` sirve `GET /`, `POST /items` (201, sin cabecera `Location`) y `GET /items/{item_id}` (404 si el ítem no existe) desde un solo `main.py`, sin prefijo y sin `/health`. `single-file` sirve `GET /` y `GET /health` hasta que añades rutas.

## Configuración

Todos los niveles excepto `hello` tienen un único módulo de configuración, basado en pydantic-settings:

- `src/main.py` o `src/core/config.py` en `single-file`;
- `src/core/config.py` en `layered`;
- `src/app/core/config.py` en `domain` y `production`.

Este módulo lee primero las variables de entorno y después `.env`.

- `.env.example` es la copia que se puede compartir, con valores de relleno y un comentario para cada opción de configuración.
- fastkit crea `.env` a partir de `.env.example`, con una `SECRET_KEY` única. `.gitignore` deja `.env` y `.env.*` fuera de git y permite incluir `.env.example`.
- `ENVIRONMENT` vale `development`, `staging` o `production` (`development` por defecto).
- Con `ENVIRONMENT=staging` o `production`, la aplicación se niega a arrancar cuando `SECRET_KEY` no se ha definido explícitamente, es un valor de ejemplo público como `changethis` o tiene menos de 32 bytes. En `development`, un valor de ejemplo solo imprime un aviso.
- `BACKEND_CORS_ORIGINS` enumera los orígenes de navegador que pueden llamar a la API, separados por comas o como una lista JSON. Si no hay orígenes, el middleware de CORS no se instala; con `*`, las credenciales se desactivan.

Así se ve el rechazo con una clave corta en un proyecto `domain`:

```console
$ ENVIRONMENT=production SECRET_KEY=short uv run python -c "import src.app.core.config"
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti..., 'SECRET_KEY': 'short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## Archivos de dependencias

Todos los proyectos tienen las dependencias en dos formatos, para que funcionen con cualquier gestor de paquetes:

- `pyproject.toml`: `[project].dependencies` contiene los paquetes de ejecución, y el grupo de dependencias `dev` (`[dependency-groups]`) contiene las herramientas de pruebas y de lint. En `layered`, `domain` y `production`, las mismas herramientas también aparecen en `[project.optional-dependencies] dev`.
- `requirements.txt` contiene solo los paquetes de ejecución; es el archivo que instala un `Dockerfile`. `requirements-dev.txt` empieza con `-r requirements.txt` y añade las herramientas.

`uv sync`, `pdm install` y `poetry install` leen `pyproject.toml`; con pip, ejecuta `pip install -r requirements-dev.txt`. El `README.md` del proyecto muestra los comandos del gestor de paquetes que elegiste.

## Configuración de pruebas y herramientas

Toda la configuración de las herramientas está en `pyproject.toml`; no hay `pytest.ini` ni `setup.cfg`. `[tool.pytest.ini_options]` configura pytest en todos los niveles.

A partir de `single-file`:

- `[tool.coverage.run]` y `[tool.coverage.report]` hacen que `pytest --cov` mida el código de `src/` y enumere las líneas que las pruebas no llegaron a ejecutar;
- `[tool.black]`, `[tool.isort]`, `[tool.mypy]` y `[tool.ruff]` configuran las herramientas de lint.

En un proyecto `layered`:

```console
$ uv run pytest --cov -q
...
TOTAL                          232      4    98%
============================== 74 passed in 1.13s ==============================
```

Con una base de datos SQL, `[tool.coverage.run]` también define `concurrency = ["greenlet", "thread"]`, para que coverage cuente las líneas que se ejecutan después de esperar una consulta con await.

## El bloque `[tool.fastapi-fastkit]` {#the-fastapi-fastkit-block}

`pyproject.toml` termina con un bloque que registra cómo se creó el proyecto. Este procede de un proyecto `production`:

```toml title="pyproject.toml"
[tool.fastapi-fastkit]
managed = true
version = "2.0.0"
template = "fastapi-domain-starter"
preset = "domain-starter"
package_manager = "uv"
app_module = "src.app.main:app"
features = ["database:PostgreSQL", "authentication:JWT", "testing:Coverage", "migrations:Alembic", "logging:structured", "tooling:ruff", "tooling:github-actions", "deployment:Docker", "deployment:docker-compose"]
```

| Clave | Significado |
| --- | --- |
| `managed` | Marca la carpeta como proyecto de fastkit. `fastkit addroute`, `fastkit doctor` y `fastkit deleteproject` buscan esta clave. |
| `version` | La versión de fastkit que creó el proyecto. |
| `template` | La plantilla de la que partió el proyecto. |
| `preset` | El preset del nivel; no aparece en `hello`. |
| `package_manager` | El gestor de paquetes para el que se preparó el proyecto; `fastkit runserver` lo usa en los comandos que imprime cuando falta `.venv`. |
| `app_module` | La aplicación que sirve `fastkit runserver` (`main:app` en `hello`, `src.main:app` en `single-file` y `layered`). |
| `features` | Las opciones seleccionadas, con el formato `axis:option`; queda vacía si no se seleccionó ninguna funcionalidad. |

Además, la `description` de `[project]` empieza por `[FastAPI-fastkit templated]`.

Conserva el bloque cuando edites `pyproject.toml`: sin él, `fastkit doctor` necesita `--force` y omite las comprobaciones que usan el bloque.

## Próximos pasos en README.md

Cada `README.md` generado contiene los próximos pasos (Next steps) que `fastkit init` imprime al final, redactados para una copia recién clonada del proyecto:

- sin `cd`;
- con un paso que crea el entorno;
- con uvicorn para iniciar el servidor.

Los próximos pasos van entre dos líneas de comentario:

```markdown
<!-- fastkit:next-steps:start -->
## Next steps
...
<!-- fastkit:next-steps:end -->
```

Cuando seleccionas funcionalidades, el bloque también incluye una sección «Selected features» con un encabezado por opción (por ejemplo, `### Database: PostgreSQL`) que describe:

- lo que añade la opción;
- sus archivos;
- su configuración;
- un enlace a la documentación.

El texto que queda fuera de las dos líneas de comentario es tuyo: cuando fastkit vuelve a escribir el README, solo reemplaza lo que hay entre ellas.

## Comentarios de conceptos

En un proyecto creado a partir de un nivel, el código de la plantilla y el código que añaden las funcionalidades explican cada elemento de FastAPI en el lugar donde aparece por primera vez, con un comentario de dos líneas: una frase y, después, la dirección de la página de la documentación de FastAPI que trata sobre ese elemento.

```python title="src/main.py"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

Las plantillas de ejemplo no tienen estos comentarios; la guía práctica sobre los proyectos de ejemplo enumera los conceptos que muestra cada una.

Un proyecto lleva como máximo un comentario por concepto, y las direcciones salen de la lista de [Conceptos de FastAPI](levels-and-features.md#fastapi-concepts). El código que escribe `fastkit addroute` no tiene comentarios de conceptos.

## Líneas de comentario en main.py

Las plantillas marcan dos puntos en `main.py` y en el módulo de router que reúne los routers de los recursos (`src/api/api.py` en `layered`, `src/app/api/router.py` en `domain` y `production`):

```python title="src/app/api/router.py"
from src.app.domains.items import router as items_router

# fastkit:imports

# One APIRouter collects every domain's router; main.py mounts it under the prefix.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items_router.router)
# fastkit:routes
```

`fastkit init` añade en estas líneas las importaciones y los registros de routers de las funcionalidades seleccionadas, y `fastkit addroute` añade los de un recurso nuevo.

Deja ambas líneas en su sitio cuando edites estos archivos.

En un proyecto `single-file`, `src/main.py` también tiene `# fastkit:settings-start` y `# fastkit:settings-end` alrededor de la configuración, que fastkit mueve a `src/core/config.py` cuando un módulo generado la necesita.
