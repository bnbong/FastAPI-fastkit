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

FastAPI-fastkit crea proyectos [FastAPI](https://github.com/fastapi/fastapi), desde un único `main.py` hasta una estructura de producción con base de datos, autenticación, pruebas y Docker. Después, el mismo comando `fastkit` ejecuta el proyecto, le añade rutas y lo revisa en busca de problemas conocidos.

## Empieza aquí

- **Instala fastkit**: sigue la página [Instalación](start/installation.md) y después ejecuta `fastkit init`.
- **Pruébalo sin instalar nada**: el [generador web](start/web-generator.md) crea un proyecto en tu navegador y te lo entrega como archivo zip.
- **Si FastAPI es nuevo para ti**: la sección «Aprender» empieza con [Genera tu primera aplicación FastAPI](learn/generate.md) y sigue un mismo proyecto desde un solo archivo hasta producción.

![La página del generador web con el nivel layered y SQLite seleccionados: el formulario, la lista de archivos, el comando fastkit init equivalente y el botón «Generate and download»](img/2.0/index-web-generator.png)

## Niveles

`fastkit init` te pide un nivel. Cada nivel añade estructura al anterior, y `hello` es el nivel por defecto.

<!-- fastkit:generated levels -->

| Nivel | Descripción | Plantilla | Pregunta por la base de datos | Qué leer primero |
| --- | --- | --- | --- | --- |
| `hello` | Un solo main.py con 3 endpoints y datos en memoria, además de pruebas. | `fastapi-hello` | No | Lee `main.py` de principio a fin: cada comentario enlaza a la página del tutorial de FastAPI que explica ese código. |
| `single-file` | Toda la aplicación en un solo módulo; el proyecto incluye configuración y pruebas. | `fastapi-single-module` (preset `single-module`) | Sí (por defecto: None) | Lee `src/main.py`: la configuración, la aplicación y sus rutas están en un solo módulo. |
| `layered` | Capas separadas: rutas, CRUD, esquemas y configuración central (core). | `fastapi-default` (preset `classic-layered`) | Sí (por defecto: None) | Lee `src/main.py` y después `src/api/routes/items.py`, `src/crud/items.py` y `src/schemas/items.py`. |
| `domain` | Un paquete por dominio, con router, servicio y repositorio. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: None) | Lee `src/app/main.py` y después, en `src/app/domains/items/`, `router.py`, `service.py` y `repository.py`. |
| `production` | Lo mismo que domain, más PostgreSQL, Alembic, JWT, CI y Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Sí (por defecto: PostgreSQL) | Lee `src/app/main.py` y después `src/app/domains/items/`; README.md describe cada funcionalidad seleccionada. |

<!-- /fastkit:generated -->

## Proyectos de ejemplo

`fastkit init --template <name>` copia un proyecto de ejemplo completo en lugar de usar un nivel. [Empieza con un proyecto de ejemplo](how-to/example-projects.md) describe cada uno.

<!-- fastkit:generated examples -->

| Plantilla | Descripción | Qué leer primero |
| --- | --- | --- |
| `fastapi-custom-response` | API asíncrona de gestión de ítems con un sistema de responses personalizado | Lee `src/main.py` y después `src/helper/responses.py` y `src/api/routes/items.py` para ver el envoltorio de los responses. |
| `fastapi-auth-jwt` | FastAPI con autenticación JWT | Lee `src/app/main.py` y después `src/app/domains/auth/` y `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI con SQLModel | Lee `src/app/main.py` y después `src/app/domains/items/` y `src/app/db/session.py`; el README explica cómo cambiar a PostgreSQL o MySQL. |
| `fastapi-mcp` | Proyecto FastAPI con MCP | Lee `src/main.py` y después `src/mcp_server/router.py` y `src/auth/`. |
| `fastapi-llm-agent` | Proyecto FastAPI con un agente LLM | Lee `src/app/main.py` y después `src/app/api/chat.py` y `src/app/llm/agent.py`. |

<!-- /fastkit:generated -->

## Mapa de la documentación

- [Guías prácticas](how-to/choose-a-level.md): páginas orientadas a tareas, como elegir un nivel, personalizar las funcionalidades, usar `fastkit init` desde scripts, revisar un proyecto y actualizar desde fastkit 1.x.
- [Referencia](reference/cli.md): todos los comandos y sus opciones, los niveles y las funcionalidades, y lo que contiene un proyecto generado.
- [Contribuir](contributing/development-setup.md): configura el repositorio, escribe una plantilla y traduce la documentación.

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
