# Instalación

fastkit es una herramienta de línea de comandos escrita en Python. La instalas una sola vez y, a partir de ese momento, el comando `fastkit` crea, ejecuta y revisa proyectos FastAPI en cualquier lugar de tu equipo.

## Requisitos

- **Python 3.12 o posterior.** Revisa la versión con `python3 --version` (en Windows, `py -3.12 --version`).
- **uv (opcional).** Si [uv](https://docs.astral.sh/uv/) está instalado, fastkit lo usa para crear el entorno virtual de cada proyecto e instalar sus paquetes. Si no, usa pip. También puedes elegir pdm o Poetry (versión 2 o posterior) con `fastkit init --package-manager`.

## Instala con pip

Un entorno virtual es una carpeta con su propio Python y sus propios paquetes, de modo que las herramientas que instalas en él no se mezclan con el resto del sistema.

Crea uno, actívalo e instala fastkit en él:

```console
$ python3 -m venv .venv
$ source .venv/bin/activate  # Windows: .venv\Scripts\activate
$ pip install fastapi-fastkit
```

El comando `fastkit` está disponible mientras este entorno esté activo.

Para actualizar fastkit más adelante, ejecuta `pip install -U fastapi-fastkit` en ese mismo entorno.

## Instala con uv

`uv tool install` instala fastkit en un entorno propio y pone el comando `fastkit` en tu `PATH`, así que no necesitas activar nada:

```console
$ uv tool install fastapi-fastkit
```

Si uv muestra un aviso de que su directorio de herramientas no está en tu `PATH`, ejecuta `uv tool update-shell` y abre una terminal nueva.

Para actualizar fastkit más adelante, ejecuta `uv tool upgrade fastapi-fastkit`.

## Revisa la instalación

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0
```

`fastkit --help` enumera todos los comandos y termina con los que usarás primero:

```console
$ fastkit --help
Usage: fastkit [OPTIONS] COMMAND [ARGS]...

  Create FastAPI projects from templates, then run, extend and check them.
...
  Start here:
    fastkit init                 create a project (guided)
    cd <project>
    fastkit runserver            run it at http://127.0.0.1:8000
    fastkit addroute users       add a route
    fastkit doctor               check it for known problems
```

La [referencia de la CLI](../reference/cli.md) describe cada comando y cada opción.

## Sin instalar nada

El [generador web](web-generator.md) ejecuta el mismo generador de proyectos en tu navegador y te entrega el proyecto como un archivo zip. Aun así, necesitas Python en tu equipo para ejecutar el proyecto.

## Siguiente paso

[Genera tu primera aplicación FastAPI](../learn/generate.md) crea un proyecto y lo ejecuta.
