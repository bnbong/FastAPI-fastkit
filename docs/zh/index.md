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

FastAPI-fastkit 用于创建带有可运行代码和测试的 [FastAPI](https://github.com/fastapi/fastapi) 项目。五个级别从只有一个 `main.py`、包含 3 个端点的项目开始，一直到带有数据库、认证、CI 和 Docker 的生产级结构，每个级别都建立在前一个级别的基础上。

每个级别的代码都自带讲解：每个概念旁的注释都链接到介绍该概念的 FastAPI 文档页面，每个项目最后都会给出一份后续步骤列表。

## 从哪里开始 {#where-to-start}

- **在浏览器中试用**：[网页生成器](start/web-generator.md)无需安装任何东西即可创建项目，并提供一个 zip 文件供你下载。
- **安装 fastkit 并创建项目**：按照[安装](start/installation.md)中的步骤操作，然后运行 `fastkit init`。
- **循序渐进地学习 FastAPI**：“学习”部分从[生成你的第一个 FastAPI 应用](learn/generate.md)开始，跟随同一个项目一直走到生产环境。
- **查阅资料**：[操作指南](how-to/choose-a-level.md)中的每个页面解决一项任务，[参考](reference/cli.md)介绍了每个命令、选项、级别和功能。
- **从 fastkit 1.x 升级**：[从 fastkit 1.x 升级](how-to/upgrade-from-1x.md)列出了你的命令和脚本中需要修改的地方。你现有的项目仍然可以正常运行。

## 在浏览器中 {#in-your-browser}

[网页生成器](start/web-generator.md)的用法与 Spring Initializr 类似：

1. 选择级别、数据库和功能。
2. 观察文件列表的变化。
3. 把项目下载为 zip 文件。

它通过 [Pyodide](https://pyodide.org/) 在你的浏览器中运行 fastkit 生成器本身，因此你输入的任何内容都不会被发送到别处。

zip 中的文件与页面在表单旁显示的 `fastkit init ... --no-venv` 命令生成的文件相同。

![选择了 layered 级别和 SQLite 的网页生成器页面：表单、文件列表、与所选内容对应的 fastkit init 命令，以及“Generate and download”按钮](img/2.0/index-web-generator.png)

下载完成后，页面会列出这个项目的后续步骤，以及每个已选功能添加的内容：相关的文件、设置和文档链接。

![下载完成后的网页生成器：已下载包含 52 个文件的 shop.zip，从 cd shop 到 fastkit init --level production 按编号列出的“Next steps”，以及 SQLite 数据库的“Selected features”部分](img/2.0/web-generator-result.png)

## 在终端中 {#in-your-terminal}

`fastkit init` 会依次执行以下步骤：

1. 询问项目名称和级别。
2. 显示摘要。
3. 创建项目。
4. 安装项目的依赖。

只需输入项目名称，其余提问都直接按 Enter，即可得到 `hello` 级别。

运行结束时会显示“Next steps”面板，项目的 `README.md` 则列出了在全新检出的项目中要执行的步骤。

![运行 fastkit init 的终端：项目名称 shop、“Levels”表格、“Project summary”和“Next steps”面板](img/2.0/generate-init-dialogue.svg)

在脚本和 CI 中，把每个选择都作为选项传入，就不会出现任何提问：

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

在项目中：

- `fastkit runserver` 用于启动应用。
- `fastkit addroute` 用于添加一个资源及其路由、schema、数据层和测试（除 `hello` 外的任何级别都可以使用该命令）。
- `fastkit doctor` 用于检查项目中是否存在已知问题。

fastkit 需要 Python 3.12 或更高版本，支持 uv、pip、pdm 和 Poetry。

## 级别 {#levels}

每个级别都在上一个级别的基础上增加结构。fastkit 不会把项目转换为另一个级别。“学习”部分会介绍如何把你的代码迁移到下一个级别。

在 `hello` 之后的每个级别，你都可以选择数据库和各种功能，例如：

- 认证
- 后台任务
- 缓存
- 迁移
- 开发工具
- Docker

详见[自定义功能](how-to/customise-features.md)。

<!-- fastkit:generated levels -->

| 级别 | 说明 | 模板 | 询问数据库 | 首先阅读 |
| --- | --- | --- | --- | --- |
| `hello` | 一个 main.py，包含 3 个端点和内存中的数据，另附测试。 | `fastapi-hello` | 否 | 从上到下阅读 `main.py`。每条注释都附有讲解对应代码的 FastAPI 教程页面链接。 |
| `single-file` | 整个应用及其设置放在一个模块中，另附测试。 | `fastapi-single-module`（预设 `single-module`） | 是（默认：None） | 阅读 `src/main.py`：设置、应用和路由都在这一个模块里。 |
| `layered` | 按层拆分：路由、CRUD、schema 和核心配置。 | `fastapi-default`（预设 `classic-layered`） | 是（默认：None） | 先阅读 `src/main.py`，再阅读 `src/api/routes/items.py`、`src/crud/items.py` 和 `src/schemas/items.py`。 |
| `domain` | 每个领域一个包，包含路由器、服务和仓储。 | `fastapi-domain-starter`（预设 `domain-starter`） | 是（默认：None） | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/` 中的 `router.py`、`service.py` 和 `repository.py`。 |
| `production` | 在 domain 级别的基础上增加 PostgreSQL、Alembic、JWT、CI 和 Docker。 | `fastapi-domain-starter`（预设 `domain-starter`） | 是（默认：PostgreSQL） | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/`。README.md 会逐项介绍所选的功能。 |

<!-- /fastkit:generated -->

## 用一个项目学习 FastAPI {#learn-fastapi}

在每个级别生成的代码中，每个 FastAPI 概念在首次出现的地方都有一条简短的注释加以讲解，注释末尾附有对应官方教程页面的链接。

“学习”部分跟随同一个项目 `shop`，从 `hello` 级别一直走到 `production` 级别：

1. [生成你的第一个 FastAPI 应用](learn/generate.md)
2. [理解代码](learn/understand.md)
3. [扩展应用](learn/extend.md)
4. [测试应用](learn/test.md)
5. [迁移到领域结构和数据库](learn/migrate.md)
6. [部署到生产环境](learn/deploy.md)

## 示例项目 {#example-projects}

`fastkit init --template <name>` 复制的是一个完整的示例项目，而不是某个级别。[从示例项目开始](how-to/example-projects.md)逐一介绍了这些示例项目。

<!-- fastkit:generated examples -->

| 模板 | 说明 | 首先阅读 |
| --- | --- | --- |
| `fastapi-custom-response` | 带有自定义响应系统的异步条目管理 API | 先阅读 `src/main.py`，再阅读 `src/helper/responses.py` 和 `src/api/routes/items.py`，了解统一的响应封装格式。 |
| `fastapi-auth-jwt` | 带 JWT 认证的 FastAPI 项目 | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/auth/` 和 `src/app/core/security.py`。 |
| `fastapi-sqlmodel` | 使用 SQLModel 的 FastAPI 项目 | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/` 和 `src/app/db/session.py`。README 说明了如何切换到 PostgreSQL 或 MySQL。 |
| `fastapi-mcp` | 使用 MCP 的 FastAPI 项目 | 先阅读 `src/main.py`，再阅读 `src/mcp_server/router.py` 和 `src/auth/`。 |
| `fastapi-llm-agent` | 使用 LLM 智能体的 FastAPI 项目 | 先阅读 `src/app/main.py`，再阅读 `src/app/api/chat.py` 和 `src/app/llm/agent.py`。 |
| `fastapi-report-worker` | 使用 SQLite 的 FastAPI 报表 worker | 先阅读 `src/main.py`，再阅读 `src/worker.py`。 |

<!-- /fastkit:generated -->

## 文档导览 {#documentation-map}

- [操作指南](how-to/choose-a-level.md)：按任务组织的页面，例如选择级别、自定义功能、在脚本中运行 `fastkit init`、检查项目，以及从 fastkit 1.x 升级。
- [参考](reference/cli.md)：所有命令和选项、各个级别和功能，以及生成的项目包含哪些内容。
- [参与贡献](contributing/development-setup.md)：搭建仓库的开发环境、编写模板，以及翻译文档。
- 文档提供 English、한국어、日本語、中文、Español、Français 和 Deutsch 版本，可以通过页面顶部的语言菜单切换语言。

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
