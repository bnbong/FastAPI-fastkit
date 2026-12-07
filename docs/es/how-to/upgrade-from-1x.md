# Actualiza desde fastkit 1.x

fastkit 2.0 cambia la forma de crear proyectos y lo que generan las plantillas. Los proyectos que ya tienes siguen funcionando.

Esta página enumera lo que debes cambiar en tus comandos, tus scripts y tus configuraciones guardadas. El [registro de cambios](../changelog.md) contiene la lista completa.

## Proyectos existentes

Actualizar fastkit no modifica los proyectos que fastkit generó antes. Los proyectos creados con las plantillas eliminadas siguen funcionando con `addroute`, `doctor` y `runserver`.

Ejecuta `fastkit doctor` en cada proyecto para ver cuáles de los problemas corregidos en las plantillas 2.0 sigue teniendo y cuáles puede corregir fastkit por ti. Consulta [Revisa y corrige un proyecto](doctor.md).

## `startdemo` pasa a ser `init --template`

`fastkit startdemo` sigue funcionando y muestra una nota de una línea. Con `-y` solo pregunta el nombre del proyecto:

```console
$ fastkit startdemo fastapi-default --no-venv -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-default'. startdemo keeps working.
Enter the project name: orders2
...
```

Para hacer el cambio, usa `fastkit init --template <name> --project-name <name>`.

`init` no pregunta el autor, el correo ni la descripción. Pasa `--author`, `--author-email` y `--description`, o deja que `git config user.name` y `user.email` rellenen los dos primeros.

## Plantillas eliminadas

`fastapi-async-crud`, `fastapi-dockerized`, `fastapi-psql-orm` y `fastapi-empty` ya no existen:

```console
$ fastkit init --template fastapi-async-crud --project-name x --no-venv -y
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Template 'fastapi-async-crud' does not exist. Run 'fastkit            │
│ list-templates' to see the available templates.                          │
╰──────────────────────────────────────────────────────────────────────────╯
```

| Eliminada | Usa en su lugar |
|---|---|
| `fastapi-async-crud`, `fastapi-psql-orm` | `fastkit init --template fastapi-sqlmodel` (asíncrona; SQLite, PostgreSQL o MySQL), o un nivel con `--database` |
| `fastapi-dockerized` | `fastkit init --template fastapi-default`, o un nivel con `--feature deployment=Docker` |
| `fastapi-empty` | `fastkit init --level single-file` |

## Desaparece la pregunta sobre el stack

`init` ya no pregunta por un stack `minimal`, `standard` o `full`. Esos stacks añadían paquetes sin código; los niveles y las funcionalidades generan el código de lo que añaden.

Los equivalentes más cercanos son `--level single-file` para `minimal`, y un nivel con `--database` y `--feature migrations=Alembic` o `--feature async_tasks=Celery` para `standard` y `full`. [Elige un nivel o un ejemplo](choose-a-level.md) compara los niveles.

## Scripts que envían respuestas por una tubería

`init` ya no lee respuestas de la entrada estándar. Sin una terminal no pregunta nada y necesita `--project-name`:

```console
$ printf 'shop\n2\n' | fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

Sustituye las respuestas por opciones o por `--config` (consulta [Crea proyectos desde scripts y archivos de configuración](scripts-and-config.md)):

```console
$ fastkit init --project-name api --level layered --database SQLite -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage                                          │
...
```

`--interactive` se sigue aceptando, pero no tiene ningún efecto.

Los archivos de configuración guardados por fastkit 1.x se siguen cargando, aunque un resultado cambia: un preset `minimal`, o la ausencia de preset, crea ahora un proyecto `single-file` (plantilla `fastapi-single-module`). Consulta [Configuraciones guardadas por fastkit 1.x](scripts-and-config.md#configurations-saved-by-fastkit-1x).

## Qué ha cambiado en el código generado

Estas diferencias afectan a los proyectos que generas con fastkit 2.0 y al código que tomes de ellos; un proyecto generado con 1.x se queda como estaba.

Todas las plantillas excepto `fastapi-hello`, el código que `init` genera para sus opciones y el código que escribe `addroute` siguen un mismo contrato HTTP:

- las rutas de negocio están bajo `API_V1_PREFIX` (por defecto, `/api/v1`), `GET /health` está en la raíz y `GET /ready` existe donde hay una base de datos o una caché;
- los endpoints de listado aceptan `limit` y `offset` y devuelven `{"items", "total", "limit", "offset"}`;
- un endpoint que crea un recurso responde 201 con una cabecera `Location`; el borrado responde 204, PUT reemplaza el recurso y PATCH actualiza los campos enviados;
- un recurso inexistente responde 404 `{"detail": "<Resource> not found"}`;
- todos los proyectos excepto `hello` leen su configuración de un único módulo de configuración que carga `.env`, y fuera de `development` se niegan a arrancar si `SECRET_KEY` falta, es la de ejemplo o es demasiado corta.

Algunos cambios son propios de una plantilla o de una opción:

- `fastapi-mcp`: se elimina `POST /api/v1/auth/login` (usa `POST /api/v1/auth/token`), `/auth/me` pasa a ser `GET /api/v1/users/me` y `/mcp-routes/*` se sustituye por `GET /api/v1/mcp-server`.
- `fastapi-auth-jwt`: cuando se rechaza un token de actualización, el servidor responde 400 `{"error": "invalid_grant"}` en lugar de 401.
- `fastapi-llm-agent`: el servidor genera los ids de conversación; un `conversation_id` desconocido responde 404.
- La opción WebSocket: la lista de conexiones pasa de `/api/v1/ws/connections` a `/api/v1/connections`.

La sección «Breaking changes» del [registro de cambios](../changelog.md) enumera el resto, y sus notas de actualización indican las migraciones de base de datos que necesitan los proyectos `fastapi-auth-jwt` y `fastapi-sqlmodel`.

## Imágenes de Docker

Las imágenes construidas con los Dockerfiles de la versión 2.0 definen `ENVIRONMENT=production` y no contienen `.env`.

Pasa la configuración al ejecutar el contenedor, incluida una `SECRET_KEY` de al menos 32 bytes, o la aplicación se negará a arrancar.

El `Dockerfile` generado de un proyecto `production` muestra el comando:

```text
docker run -p 8000:8000 --env-file .env -e ENVIRONMENT=production <image>
```

`-e ENVIRONMENT=production` es necesario porque el `.env` generado define `ENVIRONMENT=development`.
