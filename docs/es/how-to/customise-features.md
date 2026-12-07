# Personaliza las funcionalidades

En todos los niveles posteriores a `hello`, fastkit puede añadir funcionalidades al proyecto:

- autenticación
- tareas en segundo plano
- caché
- monitorización
- logs
- pruebas
- migraciones
- utilidades
- herramientas de desarrollo
- archivos de despliegue

Cada funcionalidad incluye su código, su configuración y sus pruebas. Las eliges en las preguntas guiadas o con opciones `--feature`.

## El paso de personalización

Después del nivel y de la base de datos, `fastkit init` pregunta `Customise features?`. Si respondes `y`, hace una pregunta por cada grupo de funcionalidades y después pregunta por el gestor de paquetes y por los datos del proyecto. Pulsa Enter para conservar el valor por defecto que aparece entre corchetes.

La sesión siguiente elige:

- el nivel `layered`
- SQLite
- autenticación JWT
- migraciones con Alembic
- ruff

`--dry-run` muestra el resultado sin escribir nada.

![Terminal que ejecuta fastkit init --no-venv --dry-run: la tabla «Authentication Options» con la opción 1 (JWT) elegida y el resumen «Project summary» con su fila «Features»](../img/2.0/customise-features-dialogue.svg)

```console
$ fastkit init --no-venv --dry-run

⚡ Create a FastAPI project

Project name: shop
...
Select a level [1]: 3
...
Select database [6]: 5

Customise features? [y/N]: y

🔐 Authentication Selection
Choose your authentication strategy

                             Authentication Options
┏━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option ┃ Name          ┃ Description                                         ┃
┡━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1      │ JWT           │ OAuth2 password flow with JWT (recommended for      │
│        │               │ APIs)                                               │
│ 2      │ OAuth2        │ OAuth2 with authlib                                 │
│ 3      │ FastAPI-Users │ Complete user management (JWT; SQL databases only)  │
│ 4      │ Session-based │ Traditional session-based authentication            │
│ 5      │ None          │ No authentication                                   │
└────────┴───────────────┴─────────────────────────────────────────────────────┘

Select authentication method [5]: 1
...
Select migration tool [2]: 1
...
Your choice (or press Enter to skip): 1
...
Create the project in a new folder 'shop'? [Y/n]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
```

Coverage es la respuesta por defecto de la pregunta sobre pruebas, así que forma parte de cualquier selección de funcionalidades salvo que elijas otra opción de pruebas.

En el nivel `hello`, la pregunta es `Customise package manager and project details?`, porque `hello` no admite funcionalidades.

## Lo mismo con opciones

Cada respuesta tiene su opción. `--feature AXIS=VALUE` elige una funcionalidad y se puede repetir. En un grupo que admite varios valores, estos se separan con comas (`--feature tooling=ruff,pre-commit`).

Cuando las opciones responden a todas las preguntas, `init` solo pide confirmación.

Este comando hace la misma selección que la sesión anterior. Con `--dry-run` también enumera los archivos y los paquetes que añadiría (aquí, el paquete de autenticación) y no escribe nada:

```console
$ fastkit init --level layered --name shop --database SQLite --feature authentication=JWT --feature migrations=Alembic --feature tooling=ruff --dry-run
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
│   ├── auth/
...
Packages that would be installed (via uv):
...
├── pyjwt[crypto]
...
├── sqlalchemy[asyncio]
└── uvicorn[standard]>=0.52.4
╭───────────────────── Info ──────────────────────╮
│ ℹ Dry run complete — no files were written.     │
╰─────────────────────────────────────────────────╯
```

[Niveles y funcionalidades](../reference/levels-and-features.md#features) enumera los nombres de los ejes y sus valores.

`--extra-package` añade un paquete que tú elijas y se puede repetir. `--package-manager` elige pip, uv, pdm o poetry. Sin esta opción, fastkit usa uv si está instalado y pip en caso contrario.

`-y` conserva el valor por defecto de todas las preguntas que las opciones dejan sin responder:

```console
$ fastkit init --level layered --name shop --database None --feature deployment=docker-compose --extra-package httpx --package-manager pdm --dry-run -y
...
│ Features        │ Testing: Coverage; Deployment: Docker, docker-compose      │
│ Extra packages  │ httpx                                                      │
...
│ Package manager │ pdm                                                        │
...
```

## Reglas entre funcionalidades

Algunas funcionalidades dependen de otras:

<!-- fastkit:generated rules -->

- Elegir `FastAPI-Users` en «Autenticación» requiere `PostgreSQL`, `MySQL` o `SQLite` en «Base de datos».
- Elegir `docker-compose` en «Despliegue» también selecciona `Docker` en «Despliegue».
- Elegir `PostgreSQL` o `MySQL` en «Base de datos» añade `aiosqlite` (para desarrollo).
- Con `Redis` en «Caché» y `Celery` o `Dramatiq` en «Tareas en segundo plano»: Redis se usará tanto para la caché como para la cola de tareas (dependencia compartida).

<!-- /fastkit:generated -->

fastkit revisa las reglas antes de escribir nada. Una combinación que incumple alguna se rechaza con el código de salida 1:

```console
$ fastkit init --level layered --name shop --database MongoDB --feature authentication=FastAPI-Users --dry-run
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Authentication 'FastAPI-Users' needs a SQL database (PostgreSQL,      │
│ MySQL, SQLite), but database 'MongoDB' is selected. Choose one of those  │
│ databases, or the 'JWT' option, which works with every database.         │
╰──────────────────────────────────────────────────────────────────────────╯
```

## Consulta la lista de funcionalidades

`fastkit list-features` muestra una tabla por cada grupo de funcionalidades con los paquetes que instala cada opción, extras incluidos (`pyjwt[crypto]`), y termina con las funcionalidades que ya tiene todo proyecto:

![Terminal que ejecuta fastkit list-features: el panel «Feature Catalog» y las tablas de base de datos y de autenticación con sus paquetes](../img/2.0/customise-features-list.svg)

```console
$ fastkit list-features
...
         Container deployment files
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option         ┃ Packages                 ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Docker         │ (No additional packages) │
│ docker-compose │ (No additional packages) │
└────────────────┴──────────────────────────┘

Built into every project: CORS, Pagination.
```

Cada funcionalidad elegida tiene una sección en el `README.md` generado que nombra sus archivos y su configuración y enlaza la documentación de FastAPI.
