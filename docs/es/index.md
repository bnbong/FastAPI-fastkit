<p align="center">
    <img align="top" width="70%" src="img/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
</p>
<p align="center">
<em><b>FastAPI-fastkit</b>: kit de inicio rápido y fácil de usar para nuevos usuarios de Python y FastAPI</em>
</p>
<p align="center">
<a href="https://pypi.org/project/fastapi-fastkit" target="_blank">
    <img src="https://img.shields.io/pypi/v/fastapi-fastkit" alt="PyPI - Version">
</a>
<a href="https://github.com/bnbong/FastAPI-fastkit/releases" target="_blank">
    <img src="https://img.shields.io/github/v/release/bnbong/FastAPI-fastkit" alt="GitHub Release">
</a>
<a href="https://pepy.tech/project/fastapi-fastkit">
    <img src="https://static.pepy.tech/personalized-badge/fastapi-fastkit?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="PyPI Downloads">
</a>
</p>

FastAPI-fastkit crea proyectos [FastAPI](https://github.com/fastapi/fastapi) con código que funciona y con pruebas. Cinco niveles llevan desde un único `main.py` de tres endpoints hasta una estructura de producción con base de datos, autenticación, CI y Docker, y cada uno se basa en el anterior.

El código de cada nivel se explica a sí mismo: para cada concepto, los comentarios enlazan a la página de la documentación de FastAPI que lo explica, y cada proyecto se entrega con una lista de próximos pasos.

## Por dónde empezar {#where-to-start}

- **Pruébalo en tu navegador**: el [generador web](start/web-generator.md) crea un proyecto sin que tengas que instalar nada y te lo entrega como archivo zip.
- **Instala fastkit y crea un proyecto**: sigue la página [Instalación](start/installation.md) y después ejecuta `fastkit init`.
- **Aprende FastAPI paso a paso**: la sección «Aprender» empieza con [Genera tu primera aplicación FastAPI](learn/generate.md) y sigue un mismo proyecto hasta producción.
- **Consulta algo concreto**: cada página de las [guías prácticas](how-to/choose-a-level.md) resuelve una tarea, y la [referencia](reference/cli.md) describe cada comando, opción, nivel y funcionalidad.
- **Actualiza desde fastkit 1.x**: la página [Actualiza desde fastkit 1.x](how-to/upgrade-from-1x.md) indica qué debes cambiar en tus comandos y scripts. Los proyectos que ya tienes siguen funcionando.

## En el navegador {#in-your-browser}

El [generador web](start/web-generator.md) funciona como Spring Initializr:

1. Elige un nivel, una base de datos y funcionalidades.
2. Observa cómo cambia la lista de archivos.
3. Descarga el proyecto como archivo zip.

La página ejecuta en tu navegador el propio generador de fastkit mediante [Pyodide](https://pyodide.org/), así que nada de lo que escribes se envía a ninguna parte.

El zip contiene los mismos archivos que el comando `fastkit init ... --no-venv` que la página muestra junto al formulario.

![La página del generador web con el nivel layered y SQLite seleccionados: el formulario, la lista de archivos, el comando fastkit init equivalente y el botón «Generate and download»](img/2.0/index-web-generator.png)

Tras la descarga, la página muestra los próximos pasos para este proyecto y lo que ha añadido cada funcionalidad seleccionada: sus archivos, sus valores de configuración y un enlace a la documentación.

![El generador web después de la descarga: shop.zip descargado con 52 archivos, los pasos numerados de «Next steps» desde cd shop hasta fastkit init --level production y la sección «Selected features» con la base de datos SQLite](img/2.0/web-generator-result.png)

## En la terminal {#in-your-terminal}

`fastkit init` sigue estos pasos:

1. Te pide un nombre de proyecto y un nivel.
2. Muestra un resumen.
3. Crea el proyecto.
4. Instala las dependencias del proyecto.

Escribe un nombre de proyecto y pulsa Enter en todas las demás preguntas para quedarte con el nivel `hello`.

La ejecución termina con el panel «Next steps», y el `README.md` del proyecto indica los pasos para una copia recién clonada.

![Terminal que ejecuta fastkit init: el nombre de proyecto shop, la tabla «Levels», el resumen «Project summary» y el panel «Next steps»](img/2.0/generate-init-dialogue.svg)

En scripts y en CI, indica cada elección con una opción y fastkit no pregunta nada:

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

Dentro del proyecto:

- `fastkit runserver` inicia la aplicación.
- `fastkit addroute` añade un recurso con sus rutas, esquemas, capa de datos y pruebas (en cualquier nivel salvo `hello`).
- `fastkit doctor` revisa el proyecto en busca de problemas conocidos.

fastkit necesita Python 3.12 o posterior y funciona con uv, pip, pdm y Poetry.

## Niveles {#levels}

Cada nivel añade estructura al anterior. fastkit no convierte un proyecto a otro nivel. La sección «Aprender» muestra cómo trasladar tu código al siguiente.

En todos los niveles posteriores a `hello` puedes elegir una base de datos y funcionalidades como:

- autenticación
- tareas en segundo plano
- caché
- migraciones
- herramientas de desarrollo
- Docker

Consulta [Personaliza las funcionalidades](how-to/customise-features.md).

<!-- fastkit:generated levels -->

| Nivel | Descripción | Plantilla | Pregunta por la base de datos | Qué leer primero |
| --- | --- | --- | --- | --- |
| `hello` | Un solo main.py con 3 endpoints y datos en memoria, además de pruebas. | `fastapi-hello` | No | Lee `main.py` de principio a fin: cada comentario enlaza a la página del tutorial de FastAPI que explica ese código. |
| `single-file` | Toda la aplicación en un solo módulo; el proyecto incluye configuración y pruebas. | `fastapi-single-module` (preset `single-module`) | Sí (por defecto: None) | Lee `src/main.py`: la configuración, la aplicación y sus rutas están en un solo módulo. |
| `layered` | Capas separadas: rutas, CRUD, esquemas y configuración central (core). | `fastapi-default` (preset `classic-layered`) | Sí (por defecto: None) | Lee `src/main.py` y después `src/api/routes/items.py`, `src/crud/items.py` y `src/schemas/items.py`. |
| `domain` | Un paquete por dominio, con router, servicio y repositorio. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: None) | Lee `src/app/main.py` y después, en `src/app/domains/items/`, `router.py`, `service.py` y `repository.py`. |
| `production` | Lo mismo que domain, más PostgreSQL, Alembic, JWT, CI y Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: PostgreSQL) | Lee `src/app/main.py` y después `src/app/domains/items/`; README.md describe cada funcionalidad seleccionada. |

<!-- /fastkit:generated -->

## Aprende FastAPI con un solo proyecto {#learn-fastapi}

En todos los niveles, cada concepto de FastAPI se explica donde aparece por primera vez en el código generado, en un comentario breve que termina con el enlace a la página del tutorial oficial.

La sección «Aprender» sigue un único proyecto, `shop`, desde el nivel `hello` hasta el nivel `production`:

1. [Genera tu primera aplicación FastAPI](learn/generate.md)
2. [Entiende el código](learn/understand.md)
3. [Amplía la aplicación](learn/extend.md)
4. [Prueba la aplicación](learn/test.md)
5. [Pasa a una estructura por dominios y a una base de datos](learn/migrate.md)
6. [Despliega en producción](learn/deploy.md)

## Proyectos de ejemplo {#example-projects}

`fastkit init --template <name>` copia un proyecto de ejemplo completo en lugar de usar un nivel. [Empieza con un proyecto de ejemplo](how-to/example-projects.md) describe cada uno.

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

## Mapa de la documentación {#documentation-map}

- [Guías prácticas](how-to/choose-a-level.md): páginas orientadas a tareas, como elegir un nivel, personalizar las funcionalidades, usar `fastkit init` desde scripts, revisar un proyecto y actualizar desde fastkit 1.x.
- [Referencia](reference/cli.md): todos los comandos y sus opciones, los niveles y las funcionalidades, y lo que contiene un proyecto generado.
- [Contribuir](contributing/development-setup.md): configura el repositorio, escribe una plantilla y traduce la documentación.
- La documentación está disponible en English, 한국어, 日本語, 中文, Español, Français y Deutsch: usa el menú de idiomas de la parte superior de la página.

## Por qué FastAPI-fastkit

FastAPI-fastkit pretende ofrecer un kit de inicio rápido y fácil de usar a las personas que empiezan con Python y FastAPI.

Esta idea surgió con el objetivo de ayudar a los recién llegados a FastAPI a aprender desde el principio, en línea con el sentido productivo del paquete FastAPI-cli añadido en la [actualización a la versión 0.111.0 de FastAPI](https://github.com/fastapi/fastapi/releases/tag/0.111.0).

Como alguien que lleva mucho tiempo usando y disfrutando FastAPI, quería desarrollar un proyecto que pudiera contribuir a la [maravillosa motivación](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417) que ha expresado [tiangolo](https://github.com/tiangolo), creador de FastAPI.

FastAPI-fastkit cubre el hueco entre empezar y construir aplicaciones listas para producción aportando:

- **Productividad inmediata** para los recién llegados a quienes la complejidad inicial puede abrumarles
- **Buenas prácticas** integradas en cada plantilla, ayudando a aprender los patrones correctos de FastAPI
- **Bases escalables** que crecen con el usuario, de principiante a experto
- **Plantillas impulsadas por la comunidad** que reflejan patrones de uso reales de FastAPI

## Licencia

Este proyecto se distribuye bajo la licencia MIT. Consulta el archivo [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) para más detalles.
