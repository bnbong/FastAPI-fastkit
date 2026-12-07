# Guía de plantillas

Esta página explica:

- cómo se organiza una plantilla incluida en fastkit;
- cómo se registra en el catálogo;
- las convenciones que sigue cada plantilla;
- las comprobaciones que se ejecutan sobre ella.

Antes, prepara el repositorio con la [Configuración del entorno de desarrollo](development-setup.md).

## Estructura de una plantilla

Cada plantilla es una carpeta dentro de `src/fastapi_fastkit/fastapi_project_template/` con el nombre del id de la plantilla (`fastapi-<purpose>`, por ejemplo `fastapi-auth-jwt`).

`modules/`, en la misma carpeta, no es una plantilla: contiene los archivos que escribe `fastkit addroute`.

Los archivos que terminan en `-tpl` pierden el sufijo cuando fastkit copia la plantilla: `src/main.py-tpl` pasa a ser `src/main.py`, y `.env.example-tpl` pasa a ser `.env.example`.

Todos los archivos de Python deben terminar en `.py-tpl`; la inspección falla si encuentra un archivo `.py` sin el sufijo.

Al generar el proyecto, se sustituyen cuatro marcadores de posición en los archivos copiados:

- `<project_name>`;
- `<author>`;
- `<author_email>`;
- `<description>`.

Una plantilla necesita como mínimo:

- `README.md-tpl` y un `main.py-tpl` que crea la aplicación `FastAPI`, en la raíz de la plantilla, en `src/` o en `src/app/`.
- `pyproject.toml-tpl` con `fastapi` en `[project].dependencies`.
- Una carpeta `tests/` con al menos un módulo `test_*.py-tpl`.

La mayoría de las plantillas incluyen también estos archivos; cópialos de `fastapi-default` y adáptalos:

```text
fastapi-default/
├── .env.example-tpl
├── .gitattributes-tpl
├── .gitignore-tpl
├── README.md-tpl
├── pyproject.toml-tpl
├── requirements-dev.txt-tpl
├── requirements.txt-tpl
├── scripts/
├── src/
│   ├── api/
│   ├── core/
│   ├── crud/
│   ├── main.py-tpl
│   ├── mocks/
│   └── schemas/
└── tests/
```

`template-config.yml-tpl` es opcional y solo lo lee la inspección. Por ejemplo, `requires_docker: true` ejecuta las pruebas de la plantilla en su stack de Docker Compose, y `app_module` indica la aplicación para la prueba de humo. Nunca se copia a un proyecto generado.

## Registra la plantilla en el catálogo

Añade una entrada `[[templates]]` a `src/fastapi_fastkit/catalog/catalog.toml`. El orden de las entradas es el orden de `fastkit list-templates`.

```toml title="src/fastapi_fastkit/catalog/catalog.toml"
[[templates]]
id = "fastapi-auth-jwt"
kind = "example"
description = "FastAPI JWT Authentication"
read_first = "Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`."
addroute = false
```

| Clave | Significado |
| --- | --- |
| `id` | El nombre de la carpeta. Las entradas y las carpetas deben ser el mismo conjunto. |
| `kind` | `level` (se llega a ella a través de un nivel), `example` (se llega a ella con `fastkit init --template`) o `internal` (incluida, pero no se ofrece). Un proyecto de ejemplo nuevo usa `example`. |
| `description` | El primer encabezado de `README.md-tpl` sin el `# `. |
| `read_first` | El paso «read first» de la lista de «Next steps»; es obligatorio para `level` y `example`. Cada ruta entre comillas invertidas debe existir en la plantilla. |
| `extend` | Texto opcional para el paso «extend». |
| `concepts` | Los ids de las entradas `[[concepts]]` cuyos comentarios lleva la plantilla; omítelo cuando no haya ninguno. |
| `addroute` | `false` cuando la lista de «Next steps» no debe sugerir `fastkit addroute`; el valor por defecto es `true`. |

El cargador del catálogo rechaza las claves desconocidas y los ids de concepto desconocidos. `tests/test_catalog/test_agreement.py` falla cuando una entrada no coincide con su carpeta o con el encabezado de su README.

Añade también la traducción de `description`, `read_first` y `extend` a cada overlay `src/fastapi_fastkit/catalog/i18n/<lang>.toml`; las pruebas de los overlays fallan hasta que todos los idiomas los tengan (consulta la [Guía de traducción](translation-guide.md#catalog-overlays)).

## Convenciones

### API HTTP

Las plantillas con rutas de negocio siguen la API que se describe en [Proyectos generados](../reference/generated-projects.md#http-api):

- rutas bajo `settings.API_V1_PREFIX`;
- `GET /health` en la raíz que devuelve `{"status": "ok"}`;
- listas con `limit` y `offset` que devuelven `Page[XRead]`;
- 201 con `Location`;
- 204 al borrar;
- `PUT` para reemplazar y `PATCH` para actualizar;
- 404 con `{"detail": "<Resource> not found"}`;
- los nombres de esquema `XCreate`, `XUpdate` y `XRead`.

Un router solo lleva el prefijo de su recurso (`APIRouter(prefix="/items", tags=["items"])`).

`core/pagination.py-tpl` y `core/responses.py-tpl`, cuando una plantilla los incluye, deben ser idénticos a los archivos de `fastapi_project_template/modules/core/`; una prueba del repositorio compara cada copia.

### Configuración y secretos

- Un único módulo de configuración basado en pydantic-settings lee el entorno y `.env`. Copia las comprobaciones de `SECRET_KEY` y la lista de claves de ejemplo públicas de `fastapi-default/src/core/config.py-tpl`: con `ENVIRONMENT=staging` o `production`, la aplicación rechaza una `SECRET_KEY` que falte, que sea pública o que sea corta (menos de 32 bytes).
- Incluye `.env.example-tpl` con valores de ejemplo, nunca un `.env-tpl`. fastkit crea `.env` a partir de él con una `SECRET_KEY` única.
- `.gitignore-tpl` ignora `.env` y `.env.*` y vuelve a incluir `!.env.example`.
- `.gitattributes-tpl` fija LF para los scripts de shell, los archivos de Docker, `Makefile` y los archivos env.
- Los orígenes de CORS vienen solo de `BACKEND_CORS_ORIGINS`, y `*` desactiva las credenciales.

### Dependencias y herramientas

- Apunta a Python 3.12 en todas partes: `requires-python = ">=3.12"`, `target-version = ["py312"]` de black, `python_version = "3.12"` de mypy y `python:3.12-slim` como imagen base de Docker. La inspección comprueba los tres primeros.
- Los paquetes de ejecución van en `[project].dependencies` y en `requirements.txt-tpl`; las herramientas de pruebas y de lint van en el grupo de dependencias `dev` y en `requirements-dev.txt-tpl`, que empieza con `-r requirements.txt`. Un `Dockerfile-tpl` solo instala `requirements.txt`. La inspección falla cuando falta en `requirements.txt-tpl` un paquete de `[project].dependencies`.
- No pongas nunca `FastAPI-fastkit` como dependencia del proyecto generado.
- Conserva la tabla `[tool.fastapi-fastkit]` con `managed = true` y el prefijo `[FastAPI-fastkit templated]` en `description`; fastkit completa el resto del bloque al generar el proyecto.
- Pon toda la configuración de las herramientas en `pyproject.toml-tpl` (`[tool.pytest.ini_options]`, `[tool.coverage.*]`, `[tool.black]`, `[tool.isort]`, `[tool.mypy]`, `[tool.ruff]`); ninguna plantilla incluye un `setup.cfg-tpl` ni un `pytest.ini-tpl`.
- Todas las plantillas excepto `fastapi-hello` incluyen el mismo bloque `[tool.ruff]` que escribe `fastkit init --feature tooling=ruff`, y los proyectos generados deben pasar black, isort, `ruff check` y `ruff format --check`.
- Las plantillas de nivel posteriores a `fastapi-hello` también incluyen pytest-cov, black, isort, mypy y ruff en su grupo `dev` y llevan la configuración de cobertura, así que `pytest --cov` funciona en todos los proyectos creados a partir de ellas.

### Líneas de comentario y marcador del README

- `main.py-tpl`, y el módulo que reúne los routers de los recursos, conservan las líneas de comentario `# fastkit:imports` y `# fastkit:routes`: `fastkit init` y `fastkit addroute` insertan código en ellas.
- `README.md-tpl` tiene exactamente una línea `<!-- fastkit:next-steps -->`, después de la introducción y antes del siguiente encabezado `##`, con una línea en blanco a cada lado. Al generar el proyecto, se sustituye por la lista de «Next steps».

### Comentarios de concepto

Un comentario de concepto explica una construcción de FastAPI en el lugar donde aparece por primera vez en la plantilla, en dos líneas justo encima del código:

```python title="fastapi-default/src/main.py-tpl"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

- La primera línea es una sola frase y no menciona fastkit; la segunda línea es solo la URL, que debe ser la URL de una entrada `[[concepts]]` del catálogo. Las dos líneas caben en 88 columnas.
- Una plantilla enlaza cada concepto como máximo una vez. Los ids de los comentarios de una plantilla `level` deben coincidir con su lista `concepts` del catálogo; los ids de los comentarios de una plantilla `example` deben estar en su lista.
- El bloque va justo encima del código: ni dentro de un bloque de imports ni entre un decorador y su función.
- Los archivos de `modules/` no llevan comentarios de concepto.

`tests/test_templates/test_concept_comments.py` comprueba todas las reglas de esta sección.

## Comprobaciones {#checks}

### Inspecciona una plantilla en tu máquina

`scripts/inspect-templates.py` crea un proyecto real a partir de la plantilla (sin entorno virtual), ejecuta una serie de comprobaciones sobre él y se detiene en el primer fallo:

| Paso | Qué comprueba |
| --- | --- |
| Estructura de archivos | Existen `tests/`, `README.md-tpl` y `pyproject.toml-tpl`. |
| Extensiones de archivo | Ningún archivo `.py` sin `-tpl`. |
| Presencia de pruebas | Al menos un `test_*.py-tpl` dentro de `tests/`. |
| Archivos basura | Nada de `.DS_Store`, `__pycache__`, `.venv`, `.pyc` ni archivos parecidos. |
| Dependencias | `fastapi` está declarado. |
| Coherencia de la configuración | Las versiones fijadas de Python 3.12, ningún paquete de `[project].dependencies` que falte en `requirements.txt-tpl` y ninguna dependencia de `FastAPI-fastkit`. |
| Implementación de FastAPI | El proyecto generado tiene un `main.py` en la raíz, en `src/` o en `src/app/`, y crea una aplicación `FastAPI(...)`. |
| Sustitución de marcadores | No queda ningún `<placeholder>` en el proyecto generado. |
| Compilación | Todos los archivos de Python compilan. |
| Pruebas de la plantilla | Crea un entorno virtual, instala las dependencias y ejecuta `scripts/test.sh`, o `pytest tests/ -v` cuando no existe ese script. |
| Comprobación de tipos | `mypy .` en el proyecto generado, pruebas incluidas, con la configuración de mypy de la plantilla (solo con `--mypy`). |
| Prueba de humo | Inicia la aplicación con uvicorn; `/docs` debe responder 200, y `/health`, si existe, también 200. |
| Actualidad de las dependencias | Avisa de las versiones fijadas que van por detrás de la última versión publicada en PyPI (se omite con `--offline`). |

```console
$ python scripts/inspect-templates.py --help
usage: inspect-templates.py [-h] [--templates TEMPLATES] [--output OUTPUT]
                            [--verbose] [--offline] [--no-smoke] [--mypy]

Inspect FastAPI templates locally

options:
  -h, --help            show this help message and exit
  --templates TEMPLATES
                        Specific templates to inspect (comma-separated, leave
                        empty for all)
  --output OUTPUT       Output JSON file for results
  --verbose             Enable verbose output
  --offline             Skip every network lookup (dependency freshness
                        reporting)
  --no-smoke            Skip booting the generated project with uvicorn
  --mypy                Type check the generated project with mypy (slow)
```

Las pruebas de la plantilla necesitan uv en el `PATH`. Sin `--output`, los resultados van a `template_inspection_results.json`.

Una ejecución sobre una plantilla:

```console
$ python scripts/inspect-templates.py --templates fastapi-hello --offline --output results.json
📋 Found 1 templates to inspect: fastapi-hello
============================================================
🔍 Inspecting template: fastapi-hello
...
✅ fastapi-hello: PASSED
----------------------------------------
============================================================
📊 INSPECTION SUMMARY
   Total templates: 1
   ✅ Passed: 1
   ❌ Failed: 0
🎉 All templates passed inspection!
📄 Results saved to: results.json
```

Con `make`:

- `make inspect-templates` inspecciona todas las plantillas.
- `make inspect-templates-verbose` añade `--verbose`.
- `make inspect-template TEMPLATES="fastapi-default,fastapi-hello"` inspecciona las que indiques.

Mientras iteras, `--offline --no-smoke` se salta la red y el paso más lento.

!!! note "--mypy es más estricto que las comprobaciones de los propios proyectos"
    `--mypy` es más estricto que lo que ejecutan los propios proyectos generados: su `scripts/lint.sh` solo comprueba `mypy src`, mientras que `--mypy` también comprueba los tipos de las pruebas. `fastapi-domain-starter` pasa todos los demás pasos, pero falla con `--mypy` porque sus pruebas no tienen anotaciones de tipos.

### Pruebas del repositorio

`pytest` también cubre las plantillas. Las pruebas de `tests/test_templates/`:

- crean un proyecto a partir de cada plantilla;
- ejecutan los linters sobre los proyectos generados;
- comparan los archivos de requirements con `pyproject.toml-tpl`;
- comprueban los comentarios de concepto y el marcador del README.

La mayoría de estas pruebas detectan por sí solas una carpeta de plantilla nueva; `tests/test_templates/test_template_requirements_split.py` enumera todas las plantillas por su nombre, así que añade la tuya ahí.

### En CI

- El workflow Template PR Inspection ejecuta `scripts/inspect-changed-templates.py --offline` en cada pull request que cambia un archivo dentro de `src/fastapi_fastkit/fastapi_project_template/` y publica el resultado como comentario en el pull request.
- El workflow Weekly Template Inspection inspecciona todas las plantillas los miércoles a las 00:00 UTC, con la comprobación de actualidad de las dependencias, y abre una issue cuando una plantilla falla. También se puede iniciar a mano para las plantillas que elijas.
