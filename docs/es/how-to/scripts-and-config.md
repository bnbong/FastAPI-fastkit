# Crea proyectos desde scripts y archivos de configuración

`fastkit init` se ejecuta sin hacer preguntas cuando no hay una terminal, como ocurre en un script o en un job de CI. También puede guardar en un archivo las opciones elegidas para un proyecto y volver a crear el mismo proyecto a partir de ese archivo.

## Sin una terminal

Sin una terminal, `init` no pregunta nada. Necesita un nombre de proyecto y se niega a ejecutarse si no lo recibe:

```console
$ fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

Pasa `--project-name` y las opciones que necesites; todas las demás elecciones toman su valor por defecto. `init` no lee las respuestas que le envíes a la entrada estándar mediante una tubería.

En una terminal, `-y` hace lo mismo: conserva el valor por defecto de todas las preguntas que las opciones dejan sin responder y crea el proyecto sin preguntar.

## Guarda una configuración

`--save-config PATH` escribe en un archivo las elecciones de una ejecución. Funciona con cualquier ejecución de `init` excepto con `--dry-run`:

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT --no-venv --save-config shop.toml
...
╭──────────────────── Success ─────────────────────╮
│ ✨ Saved project configuration to 'shop.toml'    │
╰──────────────────────────────────────────────────╯
...
$ cat shop.toml
async_tasks = "None"
authentication = "JWT"
author = ""
author_email = ""
caching = "None"
custom_packages = []
database = "SQLite"
deployment = []
description = ""
level = "domain"
logging = "None"
migrations = "None"
monitoring = "None"
package_manager = "uv"
project_name = "shop"
testing = "Coverage"
tooling = []
utilities = []
```

El formato del archivo depende de la extensión: `.json` y `.toml` funcionan siempre, y `.yaml` cuando PyYAML está instalado. `project_name` es la única clave obligatoria. Un archivo indica o bien un `level`, o bien un `template`.

## Crea un proyecto a partir de una configuración

`--config PATH` crea el proyecto a partir del archivo sin preguntar nada. `--project-name`, `--author`, `--author-email` y `--description` sustituyen los valores del archivo:

```console
$ fastkit init --config shop.toml --project-name shop2 --no-venv
╭─────────────────────── Info ────────────────────────╮
│ ℹ Loaded project configuration from 'shop.toml'     │
╰─────────────────────────────────────────────────────╯

...
│ Project name    │ shop2                                                      │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage                     │
...
```

## Define la versión del proyecto

Una configuración puede definir `version`, una versión PEP 440 como `1.2.0` (en YAML, ponla entre comillas). El proyecto generado empieza entonces en esa versión en lugar de `0.1.0`.

El archivo `release.toml` del ejemplo siguiente es `shop.toml` con la línea `version = "1.2.0"` añadida:

```console
$ fastkit init --config release.toml --project-name shop3 --no-venv
...
$ head -4 shop3/pyproject.toml
[project]
name = "shop3"
version = "1.2.0"
description = "[FastAPI-fastkit templated]"
```

Si el valor no es válido, fastkit lo indica (`Config key 'version' must be a PEP 440 version such as 1.0.0, got 'one'`) y no escribe nada.

## Configuraciones guardadas por fastkit 1.x {#configurations-saved-by-fastkit-1x}

Los archivos escritos por fastkit 1.x siguen funcionando. Un preset `minimal` (o la ausencia de preset) crea un proyecto `fastapi-single-module`, y se aceptan las utilidades CORS y Pagination, que ahora incluyen todos los proyectos.

Para un archivo `old.json` de la versión 1.x con `"architecture_preset": "minimal"` y `"utilities": ["CORS", "Pagination"]`:

```console
$ fastkit init --config old.json --no-venv --dry-run
...
│ Template        │ fastapi-single-module                                      │
│ Database        │ None                                                       │
│ Features        │ Utilities: CORS, Pagination                                │
...
```

## Ejemplo: un job de CI

El job siguiente es un ejemplo, no un archivo que incluya fastkit. Crea un proyecto a partir de una configuración guardada en el repositorio y ejecuta sus pruebas:

```yaml
name: generate
on: workflow_dispatch
jobs:
  generate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv tool install fastapi-fastkit
      - run: fastkit init --config shop.toml --no-venv
      - run: cd shop && uv sync && uv run pytest
```
