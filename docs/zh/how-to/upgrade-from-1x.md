# 从 fastkit 1.x 升级

fastkit 2.0 改变了创建项目的方式，也改变了模板生成的内容。你已有的项目仍然可以正常使用。

本页列出你需要在命令、脚本和已保存的配置中修改的地方。完整的变更列表请参阅[更新日志](../changelog.md)。

## 已有的项目

升级 fastkit 不会改动它以前生成的项目。基于已删除模板的项目仍然可以使用 `addroute`、`doctor` 和 `runserver`。

请在每个项目中运行 `fastkit doctor`，查看 2.0 模板已修复的问题中哪些仍存在于该项目里，以及其中哪些可以由 fastkit 替你修复。请参阅[检查并修复项目](doctor.md)。

## `startdemo` 改为 `init --template`

`fastkit startdemo` 仍然可以使用，并会打印一行提示。加上 `-y` 时，它只询问项目名称：

```console
$ fastkit startdemo fastapi-default --no-venv -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-default'. startdemo keeps working.
Enter the project name: orders2
...
```

要改用新命令，请使用 `fastkit init --template <name> --project-name <name>`。

`init` 不会询问作者、邮箱和描述。请传入 `--author`、`--author-email` 和 `--description`，或者让 `git config user.name` 和 `user.email` 自动填写前两项。

## 已删除的模板

`fastapi-async-crud`、`fastapi-dockerized`、`fastapi-psql-orm` 和 `fastapi-empty` 已被删除：

```console
$ fastkit init --template fastapi-async-crud --project-name x --no-venv -y
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Template 'fastapi-async-crud' does not exist. Run 'fastkit            │
│ list-templates' to see the available templates.                          │
╰──────────────────────────────────────────────────────────────────────────╯
```

| 已删除 | 替代方案 |
|---|---|
| `fastapi-async-crud`、`fastapi-psql-orm` | `fastkit init --template fastapi-sqlmodel`（异步；SQLite、PostgreSQL 或 MySQL），或者使用某个级别并加上 `--database` |
| `fastapi-dockerized` | `fastkit init --template fastapi-default`，或者使用某个级别并加上 `--feature deployment=Docker` |
| `fastapi-empty` | `fastkit init --level single-file` |

## 不再询问技术栈

`init` 不再询问使用 `minimal`、`standard` 还是 `full` 技术栈。这些技术栈只添加包，不添加代码；而级别和功能会为它们添加的内容生成代码。

最接近的替代方案是：用 `--level single-file` 替代 `minimal`；用某个级别加上 `--database` 和 `--feature migrations=Alembic` 或 `--feature async_tasks=Celery` 替代 `standard` 和 `full`。[选择级别或示例](choose-a-level.md)对各个级别做了比较。

## 通过管道传入回答的脚本

`init` 不再从标准输入读取回答。没有终端时，它不会询问任何问题，并且需要 `--project-name`：

```console
$ printf 'shop\n2\n' | fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

请把这些回答换成选项，或者换成 `--config`（请参阅[通过脚本和配置文件创建项目](scripts-and-config.md)）：

```console
$ fastkit init --project-name api --level layered --database SQLite -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage                                          │
...
```

`--interactive` 仍然可以使用，但不再有任何效果。

fastkit 1.x 保存的配置文件仍然可以加载，但有一个结果发生了变化：`minimal` 预设（或者没有预设）现在会创建 `single-file` 项目（模板 `fastapi-single-module`）。请参阅 [fastkit 1.x 保存的配置](scripts-and-config.md#configurations-saved-by-fastkit-1x)。

## 生成的代码有哪些变化

这些差异涉及你用 fastkit 2.0 生成的项目，以及你从这些项目中移植的代码；用 1.x 生成的项目保持原样。

除 `fastapi-hello` 之外的所有模板、`init` 根据选项生成的代码，以及 `addroute` 写入的代码，都遵循同一套 HTTP 约定：

- 业务路由位于 `API_V1_PREFIX`（默认为 `/api/v1`）之下，`GET /health` 位于根路径，存在数据库或缓存时提供 `GET /ready`；
- 列表端点接受 `limit` 和 `offset`，并返回 `{"items", "total", "limit", "offset"}`；
- 创建资源的端点返回 201 和 `Location` 响应头；删除返回 204，PUT 整体替换资源，PATCH 只更新发送的字段；
- 资源不存在时返回 404 `{"detail": "<Resource> not found"}`；
- 除 `hello` 之外的每个项目都从一个加载 `.env` 的设置模块中读取配置；在 `development` 以外的环境中，如果 `SECRET_KEY` 缺失、仍是示例值或者太短，应用会拒绝启动。

有些变化只涉及某个模板或选项：

- `fastapi-mcp`：删除了 `POST /api/v1/auth/login`（请使用 `POST /api/v1/auth/token`），`/auth/me` 改为 `GET /api/v1/users/me`，`/mcp-routes/*` 由 `GET /api/v1/mcp-server` 取代。
- `fastapi-auth-jwt`：被拒绝的刷新令牌返回 400 `{"error": "invalid_grant"}`，而不是 401。
- `fastapi-llm-agent`：对话 ID 由服务器生成；未知的 `conversation_id` 返回 404。
- WebSocket 选项：连接列表从 `/api/v1/ws/connections` 移到了 `/api/v1/connections`。

[更新日志](../changelog.md)中的“Breaking changes”一节列出了其余的变化，其中的升级说明还指出了 `fastapi-auth-jwt` 和 `fastapi-sqlmodel` 项目需要执行哪些数据库迁移。

## Docker 镜像

用 2.0 的 Dockerfile 构建的镜像会设置 `ENVIRONMENT=production`，并且不包含 `.env`。

请在运行时传入设置，其中包括长度至少为 32 字节的 `SECRET_KEY`，否则应用会拒绝启动。

`production` 项目生成的 `Dockerfile` 中给出了这条命令：

```text
docker run -p 8000:8000 --env-file .env -e ENVIRONMENT=production <image>
```

需要 `-e ENVIRONMENT=production`，是因为生成的 `.env` 中设置了 `ENVIRONMENT=development`。
