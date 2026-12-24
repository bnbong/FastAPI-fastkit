# 级别和功能

本页列出 `fastkit init` 能够创建的内容：

- 五个级别；
- 各个功能选项及其相互之间的规则；
- 包管理器；
- 示例项目。

这些表格来自 catalog，命令行和网页生成器读取的也是同一份 catalog。

[选择级别](../how-to/choose-a-level.md)和[自定义功能](../how-to/customise-features.md)介绍了如何选择它们。

## 级别

<!-- fastkit:generated levels -->

| 级别 | 说明 | 模板 | 询问数据库 | 首先阅读 |
| --- | --- | --- | --- | --- |
| `hello` | 一个 main.py，包含 3 个端点和内存中的数据，另附测试。 | `fastapi-hello` | 否 | 从上到下阅读 `main.py`。每条注释都附有讲解对应代码的 FastAPI 教程页面链接。 |
| `single-file` | 整个应用及其设置放在一个模块中，另附测试。 | `fastapi-single-module`（预设 `single-module`） | 是（默认：None） | 阅读 `src/main.py`：设置、应用和路由都在这一个模块里。 |
| `layered` | 按层拆分：路由、CRUD、schema 和核心配置。 | `fastapi-default`（预设 `classic-layered`） | 是（默认：None） | 先阅读 `src/main.py`，再阅读 `src/api/routes/items.py`、`src/crud/items.py` 和 `src/schemas/items.py`。 |
| `domain` | 每个领域一个包，包含路由器、服务和仓储。 | `fastapi-domain-starter`（预设 `domain-starter`） | 是（默认：None） | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/` 中的 `router.py`、`service.py` 和 `repository.py`。 |
| `production` | 在 domain 级别的基础上增加 PostgreSQL、Alembic、JWT、CI 和 Docker。 | `fastapi-domain-starter`（预设 `domain-starter`） | 是（默认：PostgreSQL） | 先阅读 `src/app/main.py`，再阅读 `src/app/domains/items/`。README.md 会逐项介绍所选的功能。 |

<!-- /fastkit:generated -->

`hello` 原样复制 `fastapi-hello`，不接受任何功能选项。其他每个级别都对应一个预设，再由预设决定项目以哪个模板为起点。

`production` 是在 `domain-starter` 预设之上加了一组固定的选择：

- PostgreSQL；
- Alembic；
- JWT；
- Coverage；
- 结构化日志；
- ruff；
- GitHub Actions；
- Docker；
- docker-compose。

你可以在自定义步骤中或通过 `--feature` 更改这组选择。

fastkit 1.x 中指定 `minimal` 预设的配置文件仍然可以加载：`minimal` 现在表示 `single-module`。

## 生成的文件放在哪里

每个预设都会把功能生成的模块放在模板自身代码的旁边：

| 模块 | `single-module`（`single-file`） | `classic-layered`（`layered`） | `domain-starter`（`domain`、`production`） |
| --- | --- | --- | --- |
| 设置 | `src/main.py`；一旦有生成的模块读取设置，则改为 `src/core/config.py` | `src/core/config.py` | `src/app/core/config.py` |
| 数据库 | `src/core/database.py` | `src/core/database.py` | `src/app/core/database.py` |
| 认证 | `src/auth/` | `src/auth/` | `src/app/domains/auth/` |
| 就绪探针（使用数据库或 Redis 缓存时） | `src/features/readiness.py` | `src/features/readiness.py` | `src/app/features/readiness.py` |
| 分页 | 选择了功能时为 `src/core/pagination.py` | `src/core/pagination.py` | `src/app/core/pagination.py` |

生成的模块从设置模块读取配置，设置模块会加载 `.env`。

在 `layered`、`domain` 或 `production` 级别下选择 PostgreSQL、MySQL 或 SQLite 时，示例 `/items` API 会把条目存储在该数据库中。选择 MongoDB 或 Redis 时，它仍使用自己的存储，fastkit 会在提示信息和 `README.md` 中说明这一点。

## 测试和 lint 工具

| 级别 | 开发依赖 | 工具设置 |
| --- | --- | --- |
| `hello` | pytest、httpx | `pyproject.toml` 中的 `[tool.pytest.ini_options]` |
| `single-file` | pytest、pytest-cov、httpx、black、isort、mypy、ruff | `pyproject.toml`：pytest、coverage、black、isort、mypy 和 ruff |
| `layered`、`domain` | 同上 | 同上，另加 `scripts/lint.sh`（black、isort、`mypy src`、`ruff check`） |
| `production` | 同上，另加 aiosqlite、httpx2 和 pytest-asyncio | 同上 |

在 `hello` 之后的每个级别，`uv run pytest --cov` 都会报告覆盖率。

选择了功能时，fastkit 还会在项目根目录写入一个 `conftest.py`，它会在测试导入应用之前设定仅供测试使用的设置。

## 功能如何接入 main.py

每个级别都保留模板的 `main.py`。fastkit 会在其中的两个注释行处接入各个功能：

- `# fastkit:imports`：生成的模块的导入语句。
- `# fastkit:routes`：每个功能一条语句。业务路由器（例如认证路由）挂载在 `settings.API_V1_PREFIX`（默认为 `/api/v1`）之下；数据库的 lifespan 路由器和 `/ready` 探针挂载在根路径。

中间件的设置代码（例如结构化日志使用的 `setup_logging(app)`）放在 CORS 代码块之上，因此 CORS 始终是最外层的中间件。

`fastkit --debug init` 会打印一行 `Wired generated features into src/app/main.py: ...`，列出 fastkit 添加的内容。

## fastkit 不会改动的内容

fastkit 对模板 `main.py` 的修改仅限于在这两个注释行处添加导入语句和单条语句。它不会重写模板代码，也不会改动模板的 lifespan：需要在启动或关闭时执行操作的功能，会把这些操作放在自己的路由器中。

唯一的例外是 `single-file`：当生成的模块需要用到设置时，fastkit 会把设置从 `src/main.py` 移到 `src/core/config.py` 并打印一条提示，否则该模块就必须导入 `src.main`。

## 功能 {#features}

<!-- fastkit:generated features -->

### 数据库

选择数据库和 ORM。选项通过 `--database OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `PostgreSQL` | 通过异步 SQLAlchemy（asyncpg）使用 PostgreSQL。 | `asyncpg`、`sqlalchemy[asyncio]` |  | [SQL 数据库](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MySQL` | 通过异步 SQLAlchemy（aiomysql）使用 MySQL。 | `aiomysql[rsa]`、`sqlalchemy[asyncio]` |  | [SQL 数据库](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MongoDB` | 通过 PyMongo 的异步客户端使用 MongoDB。 | `pymongo>=4.13` |  | [生命周期事件](https://fastapi.tiangolo.com/advanced/events/) |
| `Redis` | 将 Redis 用作键值存储（redis-py 的 asyncio 客户端）。 | `redis[hiredis]` |  | [生命周期事件](https://fastapi.tiangolo.com/advanced/events/) |
| `SQLite` | 通过异步 SQLAlchemy（aiosqlite）使用 SQLite 文件，无需服务器。 | `sqlalchemy[asyncio]`、`aiosqlite` |  | [SQL 数据库](https://fastapi.tiangolo.com/tutorial/sql-databases/) |

### 认证

选择用户认证和授权方式。选项通过 `--feature authentication=OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `JWT` | 使用 JWT 的 OAuth2 密码流程（推荐用于 API）。 | `pyjwt[crypto]`、`pwdlib[argon2]`、`email-validator`、`python-multipart` |  | [使用密码和 JWT 令牌的 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `OAuth2` | 使用 authlib 的 OAuth2。 | `authlib`、`itsdangerous`、`httpx2` |  | [中间件](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `FastAPI-Users` | 完整的用户管理功能（JWT，仅支持 SQL 数据库）。 | `fastapi-users[sqlalchemy]>=15.0.5,<16` |  | [使用密码和 JWT 令牌的 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `Session-based` | 传统的基于会话的认证。 | `itsdangerous`、`pwdlib[argon2]`、`email-validator` |  | [中间件](https://fastapi.tiangolo.com/tutorial/middleware/) |

### 后台任务

选择后台任务的处理方式。选项通过 `--feature async_tasks=OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `Celery` | 以 Redis 为消息代理的 Celery worker。 | `celery[redis]`、`redis[hiredis]` |  | [后台任务](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| `Dramatiq` | 以 Redis 为消息代理的 Dramatiq worker。 | `dramatiq[redis]`、`redis[hiredis]` |  | [后台任务](https://fastapi.tiangolo.com/tutorial/background-tasks/) |

### 测试

选择测试框架和工具。选项通过 `--feature testing=OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `Basic` | 用于 API 测试的 pytest 和 httpx。 |  | `pytest`、`pytest-asyncio`、`httpx`、`httpx2` | [测试](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Coverage` | 在 Basic 的基础上增加代码覆盖率。 |  | `pytest`、`pytest-asyncio`、`pytest-cov`、`httpx`、`httpx2` | [测试](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Advanced` | 在 Coverage 的基础上增加用于 fixture 的 faker 和 factory-boy。 |  | `pytest`、`pytest-asyncio`、`pytest-cov`、`httpx`、`httpx2`、`faker`、`factory-boy` | [测试](https://fastapi.tiangolo.com/tutorial/testing/) |

### 缓存

选择响应和数据缓存。选项通过 `--feature caching=OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `Redis` | 在 Redis 上缓存响应（fastapi-cache2）。 | `redis[hiredis]`、`fastapi-cache2`、`jinja2` |  | [文档](https://github.com/long2ice/fastapi-cache) |

### 监控

选择应用监控和日志。选项通过 `--feature monitoring=OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `Loguru` | 使用 Loguru 增强日志。 | `loguru` |  | [文档](https://loguru.readthedocs.io/en/stable/) |
| `OpenTelemetry` | 分布式追踪和指标。 | `opentelemetry-api`、`opentelemetry-sdk`、`opentelemetry-instrumentation-fastapi`、`opentelemetry-exporter-otlp-proto-http` |  | [中间件](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Prometheus` | Prometheus 指标采集。 | `prometheus-client`、`prometheus-fastapi-instrumentator` |  | [文档](https://github.com/trallnag/prometheus-fastapi-instrumentator) |

### 实用工具

选择额外的实用工具和中间件。选项通过 `--feature utilities=OPTION` 指定；多个选项之间用逗号分隔。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `CORS` | 所有项目都已内置。 |  |  | [CORS](https://fastapi.tiangolo.com/tutorial/cors/) |
| `Rate-Limiting` | 按客户端限制 API 请求频率（limits）。 | `limits>=3.4` |  | [中间件](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Pagination` | 所有项目都已内置。 |  |  | [查询参数](https://fastapi.tiangolo.com/tutorial/query-params/) |
| `WebSocket` | WebSocket 端点示例（websockets）。 | `websockets` |  | [WebSocket](https://fastapi.tiangolo.com/advanced/websockets/) |

### 迁移

选择数据库 schema 迁移。选项通过 `--feature migrations=OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `Alembic` | 生成 alembic.ini、异步的 alembic/env.py 和 scripts/migrate.sh。 | `alembic` |  | [文档](https://alembic.sqlalchemy.org/en/latest/) |

### 开发工具

选择开发工具和 CI 配置。选项通过 `--feature tooling=OPTION` 指定；多个选项之间用逗号分隔。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `ruff` | 在 pyproject.toml 中加入 ruff 和 ruff-format 配置（取代 black 和 isort）。 |  | `ruff` | [文档](https://docs.astral.sh/ruff/) |
| `pre-commit` | 生成 .pre-commit-config.yaml。 |  | `pre-commit` | [文档](https://pre-commit.com/) |
| `github-actions` | 生成 .github/workflows/test.yml（Python 3.12）。 |  |  | [文档](https://docs.github.com/en/actions) |
| `devcontainer` | 生成 .devcontainer/devcontainer.json。 |  |  | [文档](https://containers.dev/) |
| `makefile` | 包含 install/test/lint/format/run 的 Makefile。 |  |  | [文档](https://www.gnu.org/software/make/manual/make.html) |

### 日志

选择应用的日志格式。选项通过 `--feature logging=OPTION` 指定。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `structured` | JSON 日志和 X-Request-ID 关联中间件（仅使用标准库）。 |  |  | [中间件](https://fastapi.tiangolo.com/tutorial/middleware/) |

### 部署

选择容器部署文件。选项通过 `--feature deployment=OPTION` 指定；多个选项之间用逗号分隔。

| 选项 | 简介 | 运行时依赖包 | 开发依赖包 | 了解更多 |
| --- | --- | --- | --- | --- |
| `Docker` | 生成 Dockerfile。 |  |  | [容器中的 FastAPI（Docker）](https://fastapi.tiangolo.com/deployment/docker/) |
| `docker-compose` | 生成 docker-compose.yml（包含 Docker）。 |  |  | [容器中的 FastAPI（Docker）](https://fastapi.tiangolo.com/deployment/docker/) |

<!-- /fastkit:generated -->

## 规则

<!-- fastkit:generated rules -->

- 选择“认证 `FastAPI-Users`”时，必须同时选择“数据库 `PostgreSQL`、`MySQL` 或 `SQLite`”。
- 选择“部署 `docker-compose`”时，也会自动选择“部署 `Docker`”。
- 选择“数据库 `PostgreSQL` 或 `MySQL`”时，会添加 `aiosqlite`（开发依赖）。
- 选择“缓存 `Redis`”和“后台任务 `Celery` 或 `Dramatiq`”时，缓存和任务队列都将使用 Redis（共享依赖）。

<!-- /fastkit:generated -->

## 包管理器

<!-- fastkit:generated package-managers -->

| 包管理器 | 依赖文件 | 说明 |
| --- | --- | --- |
| `pip` | `requirements.txt` | Python 标准包管理器 |
| `uv` | `pyproject.toml` | 快速的 Python 包管理器 |
| `pdm` | `pyproject.toml` | 现代的 Python 依赖管理工具 |
| `poetry` | `pyproject.toml` | Python 依赖管理与打包工具 |

<!-- /fastkit:generated -->

## 示例项目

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

## FastAPI 概念 {#fastapi-concepts}

<!-- fastkit:generated concepts -->

- [第一步](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [路径参数](https://fastapi.tiangolo.com/tutorial/path-params/)
- [查询参数](https://fastapi.tiangolo.com/tutorial/query-params/)
- [请求体](https://fastapi.tiangolo.com/tutorial/body/)
- [响应模型](https://fastapi.tiangolo.com/tutorial/response-model/)
- [响应状态码](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [处理错误](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [依赖项](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [使用 yield 的依赖项](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [多文件的大型应用](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [设置和环境变量](https://fastapi.tiangolo.com/advanced/settings/)
- [生命周期事件](https://fastapi.tiangolo.com/advanced/events/)
- [SQL 数据库](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [使用密码和 JWT 令牌的 OAuth2](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- [中间件](https://fastapi.tiangolo.com/tutorial/middleware/)
- [测试](https://fastapi.tiangolo.com/tutorial/testing/)
- [后台任务](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [WebSocket](https://fastapi.tiangolo.com/advanced/websockets/)
- [容器中的 FastAPI（Docker）](https://fastapi.tiangolo.com/deployment/docker/)
- [并发与 async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->
