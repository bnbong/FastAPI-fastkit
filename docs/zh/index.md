<p align="center">
    <img align="top" width="70%" src="img/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
</p>
<p align="center">
<em><b>FastAPI-fastkit</b>：面向 Python 与 FastAPI 新手的快速、易用启动套件</em>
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

FastAPI-fastkit 用于创建 [FastAPI](https://github.com/fastapi/fastapi) 项目，既可以是只有一个 `main.py` 的项目，也可以是带有数据库、认证、测试和 Docker 的生产级结构。项目创建之后，同一个 `fastkit` 命令还可以运行项目、为项目添加路由，并检查项目中是否存在已知问题。

## 从这里开始

- **安装 fastkit**：按照[安装](start/installation.md)中的步骤操作，然后运行 `fastkit init`。
- **不安装也能试用**：[网页生成器](start/web-generator.md)直接在浏览器中创建项目，并提供一个 zip 文件供你下载。
- **刚接触 FastAPI**：“学习”部分从[生成你的第一个 FastAPI 应用](learn/generate.md)开始，跟随同一个项目从单个文件一路走到生产环境。

![选择了 layered 级别和 SQLite 的网页生成器页面：表单、文件列表、与所选内容对应的 fastkit init 命令，以及“Generate and download”按钮](img/2.0/index-web-generator.png)

## 级别

`fastkit init` 会询问要使用哪个级别。每个级别都在上一个级别的基础上增加结构，默认级别是 `hello`。

<!-- fastkit:generated levels -->

| 级别 | 说明 | 模板 | 询问数据库 | 首先阅读 |
| --- | --- | --- | --- | --- |
| `hello` | 一个 main.py，包含 3 个端点和内存中的数据，另附测试。 | `fastapi-hello` | 否 | 从上到下阅读 `main.py`。每条注释都附有讲解对应代码的 FastAPI 教程页面链接。 |
| `single-file` | 整个应用及其设置放在一个模块中，另附测试。 | `fastapi-single-module`（预设 `single-module`） | 是（默认：None） | 阅读 `src/main.py`：设置、应用和路由都在这一个模块里。 |
| `layered` | 按层拆分：路由、CRUD、schema 和核心配置。 | `fastapi-default`（预设 `classic-layered`） | 是（默认：None） | 先阅读 `src/main.py`，再阅读 `src/api/routes/items.py`、`src/crud/items.py` 和 `src/schemas/items.py`。 |
| `domain` | 每个领域一个包，包含路由器、服务和仓储。 | `fastapi-domain-starter`（预设 `domain-starter`） | 是（默认：None） | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/` 中的 `router.py`、`service.py` 和 `repository.py`。 |
| `production` | 在 domain 级别的基础上增加 PostgreSQL、Alembic、JWT、CI 和 Docker。 | `fastapi-domain-starter`（预设 `domain-starter`） | 是（默认：PostgreSQL） | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/`。README.md 会逐项介绍所选的功能。 |

<!-- /fastkit:generated -->

## 示例项目

`fastkit init --template <name>` 复制的是一个完整的示例项目，而不是某个级别。[从示例项目开始](how-to/example-projects.md)逐一介绍了这些示例项目。

<!-- fastkit:generated examples -->

| 模板 | 说明 | 首先阅读 |
| --- | --- | --- |
| `fastapi-custom-response` | 带有自定义响应系统的异步条目管理 API | 先阅读 `src/main.py`，再阅读 `src/helper/responses.py` 和 `src/api/routes/items.py`，了解统一的响应封装格式。 |
| `fastapi-auth-jwt` | 带 JWT 认证的 FastAPI 项目 | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/auth/` 和 `src/app/core/security.py`。 |
| `fastapi-sqlmodel` | 使用 SQLModel 的 FastAPI 项目 | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/` 和 `src/app/db/session.py`。README 说明了如何切换到 PostgreSQL 或 MySQL。 |
| `fastapi-mcp` | 使用 MCP 的 FastAPI 项目 | 先阅读 `src/main.py`，再阅读 `src/mcp_server/router.py` 和 `src/auth/`。 |
| `fastapi-llm-agent` | 使用 LLM 智能体的 FastAPI 项目 | 先阅读 `src/app/main.py`，再阅读 `src/app/api/chat.py` 和 `src/app/llm/agent.py`。 |

<!-- /fastkit:generated -->

## 文档导览

- [操作指南](how-to/choose-a-level.md)：按任务组织的页面，例如选择级别、自定义功能、在脚本中运行 `fastkit init`、检查项目，以及从 fastkit 1.x 升级。
- [参考](reference/cli.md)：所有命令和选项、各个级别和功能，以及生成的项目包含哪些内容。
- [参与贡献](contributing/development-setup.md)：搭建仓库的开发环境、编写模板，以及翻译文档。

## FastAPI-fastkit 的意义

FastAPI-fastkit 的目标是为 Python 与 FastAPI 的新手提供一个快速、易用的启动套件。

这个想法的初衷,是帮助 FastAPI 新手从一开始就轻松上手 —— 这与 [FastAPI 0.111.0 版本更新](https://github.com/fastapi/fastapi/releases/tag/0.111.0) 中加入的 FastAPI-cli 包对生产环境的意义不谋而合。

作为一名长期使用并热爱 FastAPI 的开发者,我希望开发一个项目,可以帮助实现 FastAPI 开发者 [tiangolo](https://github.com/tiangolo) 所表达的 [那份美好初衷](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417)。

FastAPI-fastkit 通过以下几点,在「快速上手」与「构建生产级应用」之间架起桥梁:

- **新手即可立刻获得生产力**,不再被复杂的配置流程吓退
- **每个模板内置最佳实践**,帮助使用者学习正确的 FastAPI 模式
- **可扩展的基础**,陪伴使用者从新手成长为专家
- **社区驱动的模板**,反映真实世界的 FastAPI 使用模式

## 许可证

本项目采用 MIT 许可证，详细信息请参阅 [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) 文件。
