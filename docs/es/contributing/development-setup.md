# Configuración del entorno de desarrollo

Esta página explica cómo:

- preparar el repositorio de FastAPI-fastkit;
- ejecutar sus pruebas y comprobaciones;
- seguir sus reglas de código;
- compilar la documentación con el generador web;
- preparar una versión.

Para el proceso de los pull requests, lee `CONTRIBUTING.md` en el repositorio.

## Requisitos

- Python 3.12 o posterior (`requires-python = ">=3.12"`).
- git.
- PDM, que es el que usan los workflows de CI, o uv. pip también sirve.
- Node.js (CI usa la versión 22), solo para comparar el generador web con la línea de comandos.

## Instalación

Clona el repositorio e instala fastkit en modo editable junto con las herramientas de desarrollo:

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ pdm install -G dev -G test-runtime
$ pdm run pre-commit install
```

Con uv, ejecuta `uv sync --extra dev --group test-runtime`.

Con pip:

1. Crea y activa un entorno virtual.
2. Ejecuta `make dev-setup`, que:
    - actualiza pip;
    - instala fastkit con `pip install -e ".[dev]"`;
    - instala las dependencias de la documentación desde `requirements-docs.txt`;
    - ejecuta `pre-commit install`.
3. Para las pruebas de ejecución, añade `pip install --group test-runtime` (pip 25.1 o posterior).

Las herramientas de desarrollo tienen las mismas versiones en `pyproject.toml` y en los dos archivos de bloqueo:

- black 26.10.1;
- isort 9.0.1;
- mypy 2.3.1;
- ruff 0.17.6.

Los hooks de pre-commit fijan black, isort y mypy en esas mismas versiones.

Después de hacer pull, pon tu entorno al día con `pdm sync -G dev --clean` (o `uv sync --extra dev`).

Las pruebas que inician aplicaciones generadas necesitan FastAPI y algunos paquetes más, que aporta el grupo de dependencias `test-runtime`; sin ellos, esas pruebas se omiten.

CI lo instala con `pdm install -G dev -G test-runtime`. En tu máquina puedes usar:

- `pdm sync -G dev -G test-runtime --clean`;
- `uv sync --extra dev --group test-runtime`;
- `pip install --group test-runtime` (pip 25.1 o posterior).

## Ejecuta las pruebas

`pytest` ejecuta toda la suite desde la raíz del repositorio (`testpaths = ["tests"]`).

Las pruebas marcadas como `extended` son pruebas de extremo a extremo más lentas; déjalas fuera mientras iteras:

```console
$ pdm run pytest -m "not extended"
$ pdm run pytest tests/test_docs -q
```

`make test` ejecuta `pytest`, y `make test-coverage` lo ejecuta con cobertura (`--cov-fail-under=80`) y escribe `htmlcov/` y `coverage.xml`.

El workflow Test and Coverage ejecuta la suite en Ubuntu con Python 3.12, 3.13 y 3.14, y en Windows con Python 3.12 y 3.14. Un segundo job la ejecuta convirtiendo en errores las codificaciones de texto implícitas, y otra vez con una locale C que no es UTF-8.

## Comprobaciones

```console
$ make lint
Running isort check...
isort --sp pyproject.toml --check .
Skipped 5 files
Running black check...
black --config pyproject.toml --check .
All done! ✨ 🍰 ✨
253 files would be left unchanged.
Running mypy check...
mypy --config-file pyproject.toml src
Success: no issues found in 98 source files
```

| Comando | Qué hace |
| --- | --- |
| `make format` | Ordena los imports con isort y formatea con black. |
| `make format-check` | Muestra lo que cambiaría `make format`, sin cambiarlo. |
| `make lint` | isort y black en modo de comprobación y después `mypy src` (modo estricto). |
| `make dev-check` | `make format-check`, `make lint` y `make test`. |
| `make dev-setup` | Instala con pip fastkit con las herramientas de desarrollo, las dependencias de la documentación y los hooks de pre-commit. |
| `make help` | Enumera todos los targets. |

Los hooks de pre-commit ejecutan los mismos comandos de isort, black y mypy, además de comprobaciones de espacios en blanco, de final de archivo, de YAML y de TOML.

## Reglas de código

- El código de `src/fastapi_fastkit/` (fuera de las plantillas) lee y escribe archivos de texto mediante `src/fastapi_fastkit/utils/textio.py`, que fija UTF-8 y conserva o fija los finales de línea de forma explícita.
- Cada llamada a `subprocess` pasa `encoding="utf-8", errors="replace"`.
- Las diferencias entre plataformas (rutas de los entornos virtuales en Windows, ejecutables, codificación de la consola, borrado de archivos) pasan por `src/fastapi_fastkit/utils/platform.py`.
- Las pruebas deben pasar en Windows: nada de `/tmp` escrito a mano, nada de rutas esperadas unidas con `/` y un skip solo para POSIX en las pruebas de `chmod`. Para probar una rama de Windows, parchea la comprobación en `src/fastapi_fastkit/utils/platform.py`; nunca parchees `os.name`.
- Conserva los finales de línea de cada archivo.
- El código nuevo llega con pruebas de comportamiento.

### Opciones y código generado

Las opciones que ofrece `fastkit init`, sus paquetes y las reglas entre ellas vienen de `src/fastapi_fastkit/catalog/catalog.toml`.

Una opción nueva va en su grupo de funcionalidades dentro de ese archivo y en la lista de opciones correspondiente de `src/fastapi_fastkit/core/settings.py`; `tests/test_catalog/test_agreement.py` falla cuando los dos no coinciden.

Los archivos que las funcionalidades añaden a un proyecto son plantillas de Jinja2 dentro de `src/fastapi_fastkit/fragments/`, nunca strings construidos en Python. `src/fastapi_fastkit/fragments/README.md` describe la estructura y los pasos para añadir una funcionalidad. Cada fragmento termina con un salto de línea.

## Documentación

El sitio se compila con MkDocs y Material. Instala las dependencias de la documentación con `pdm install -G docs` o `pip install -r requirements-docs.txt` y después compila el sitio como lo hace CI:

```console
$ mkdocs build --strict -d site
```

`make serve-docs` lo sirve en `http://127.0.0.1:8000/` mientras editas; `make build-docs` compila sin `--strict`.

Las páginas en inglés están en `docs/en/`; la [Guía de traducción](translation-guide.md) cubre los demás idiomas.

### Bloques generados

Las tablas de referencia y los textos de ayuda quedan entre dos líneas de comentario dentro de la página y se generan a partir del catálogo y de la CLI:

```markdown
<!-- fastkit:generated cli init -->
...
<!-- /fastkit:generated -->
```

No edites nunca el interior de un bloque.

Después de cambiar el catálogo, el texto de ayuda de un comando o las revisiones de doctor, o después de añadir un bloque (las dos líneas de comentario sin nada entre ellas), ejecuta el script:

```console
$ python scripts/docs_blocks.py
$ python scripts/docs_blocks.py --check
```

El primer comando reescribe todos los bloques desactualizados; `--check` enumera los bloques desactualizados y termina con el código de salida 1. `--lang ko` limita cualquiera de los dos a un solo idioma.

`tests/test_docs` falla mientras haya un bloque desactualizado.

### Reglas de las páginas

`tests/test_docs` también comprueba las páginas en inglés:

- Cada página de `docs/en/` está en el `nav` de `mkdocs.yml`, y cada entrada del `nav` existe.
- Los enlaces a la documentación de FastAPI usan las direcciones de los conceptos del catálogo (los bloques generados `concepts`) o una dirección que aparece en `tests/test_docs/test_site_structure.py`.
- Nada de números de pull requests ni de issues.
- Un párrafo de texto tiene como máximo 50 palabras; divide uno más largo o conviértelo en una lista.
- En todos los idiomas, cada bloque de aviso lleva un título entre comillas (`!!! note "Title"`), y una página tiene como máximo cuatro bloques de aviso.

En los bloques ```` ```console ````, pon `$ ` delante de cada comando y no empieces nunca una línea con `# `: el botón de copiar copia esa línea como si fuera un comando. Pon los comentarios después del comando.

### Cuando mueves o eliminas una página

Añade la ruta antigua a `REDIRECTS` en `scripts/mkdocs_hooks/redirects.py`, con la dirección nueva como valor. Después de cada compilación, el hook escribe en la dirección antigua, en todos los idiomas, una página que lleva al lector a la nueva.

`tests/test_docs/test_redirects.py` comprueba que ninguna ruta antigua siga existiendo como página y que todos los destinos existan.

### Página del generador web

La página `docs/en/start/web-generator.md` ejecuta fastkit en el navegador con Pyodide. Carga archivos que `scripts/web_generator/build_assets.py` genera a partir del wheel de fastkit, así que genéralos antes de previsualizar la página.

!!! note "Node.js y un entorno virtual"
    Para la comparación que se describe más abajo necesitas Node.js (CI usa la 22) y un entorno virtual en el que puedas reinstalar fastkit, porque el wheel sustituye a una instalación en modo editable.

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

Después, abre `/start/web-generator/` en el servidor local.

La primera compilación descarga Pyodide en `.cache/web-generator` y comprueba cada archivo con los checksums fijados (`--no-cache` se salta la caché). `docs/en/assets/fastkit-generator/` y `.cache/web-generator/` están ignorados por git y nunca se suben al repositorio.

Sin esos archivos, la página muestra un mensaje que indica que los archivos del generador no se han generado.

Para comprobar que la página crea los mismos proyectos que la línea de comandos, pasa cada caso del archivo de fixtures por el generador de la página en Node y por el comando `fastkit` del wheel instalado:

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

Añade `--only 01-hello,03-layered` para ejecutar solo algunos casos (usa los ids del archivo de fixtures) y `--keep DIR` para conservar las dos salidas.

Para comparar un zip que descargaste de la página con el comando que se muestra a su lado, usa `compare_with_cli.py --zip demo.zip -- init --project-name demo ...`.

Para comprobar un sitio compilado, ejecuta `mkdocs build --strict -d site` y después `python scripts/web_generator/check_site.py site`.

Los textos de la página en cada idioma están en `docs/js/web-generator-strings/<lang>.json`, y los textos de los niveles y de las funcionalidades vienen de los overlays del catálogo en `src/fastapi_fastkit/catalog/i18n/`. `tests/test_docs` comprueba que todos los idiomas tengan las mismas claves y los mismos marcadores de posición.

En CI, el workflow Web generator se ejecuta en los push a `main` y en los pull requests que cambian cualquiera de estos elementos:

- `src/`, `docs/`, `README.md` o `CHANGELOG.md`;
- los scripts de la documentación y del generador web;
- `pyproject.toml` o `mkdocs.yml`.

El workflow:

- genera el wheel y los archivos del generador;
- compara cada caso con la línea de comandos;
- compila el sitio de la documentación en modo estricto;
- revisa la página en los siete idiomas.

El despliegue de la documentación repite la compilación y la comparación antes de publicar con `mkdocs gh-deploy --strict`.

## Pull requests

Empieza el título del pull request con una etiqueta de `CONTRIBUTING.md`: `[FEAT]`, `[FIX]`, `[DOCS]`, `[STYLE]`, `[TEST]`, `[REFACTOR]` o `[CHORE]`, por ejemplo `[FIX] Fix virtual environment activation in Windows`.

Ejecuta `make dev-check` antes de hacer push.

Un pull request que cambia una plantilla también ejecuta la inspección de plantillas que se describe en la [Guía de plantillas](template-creation-guide.md#checks).

## Versiones

1. Fija `__version__` en `src/fastapi_fastkit/__init__.py`; la versión del paquete se lee de ahí.
2. Añade la versión a `CHANGELOG.md` bajo un encabezado `## vX.Y.Z`. Cada entrada tiene una o dos frases, sin números de pull requests ni nombres de funciones internas.
3. Publica una versión (release) en GitHub. Después, el workflow Distribute escribe la etiqueta de la versión en `src/fastapi_fastkit/__init__.py`, compila el paquete con PDM y lo publica en PyPI.
