# 安装

fastkit 是一个用 Python 编写的命令行工具。只需安装一次，之后就可以在你机器上的任何位置用 `fastkit` 命令创建、运行和检查 FastAPI 项目。

## 环境要求

- **Python 3.12 或更高版本。** 可以用 `python3 --version` 查看版本（在 Windows 上用 `py -3.12 --version`）。
- **uv（可选）。** 如果已安装 [uv](https://docs.astral.sh/uv/)，fastkit 会用它为每个项目创建虚拟环境并安装项目所需的包。否则，fastkit 使用 pip。你也可以通过 `fastkit init --package-manager` 选择 pdm 或 Poetry（2 及以上版本）。

## 用 pip 安装

虚拟环境是一个拥有独立 Python 和包的文件夹，在其中安装的工具不会与系统的其他部分混在一起。

创建一个虚拟环境，激活它，然后把 fastkit 安装进去：

```console
$ python3 -m venv .venv
$ source .venv/bin/activate  # Windows: .venv\Scripts\activate
$ pip install fastapi-fastkit
```

只要这个虚拟环境处于激活状态，就可以使用 `fastkit` 命令。

以后要升级时，在同一个虚拟环境中运行 `pip install -U fastapi-fastkit`。

## 用 uv 安装

`uv tool install` 会把 fastkit 安装到一个独立的环境中，并把 `fastkit` 命令放到你的 `PATH` 上，因此不需要激活任何环境：

```console
$ uv tool install fastapi-fastkit
```

如果 uv 输出警告，提示它的工具目录不在 `PATH` 上，请运行 `uv tool update-shell`，然后打开一个新的终端。

以后要升级时，运行 `uv tool upgrade fastapi-fastkit`。

## 检查安装结果

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0
```

`fastkit --help` 会列出所有命令，并在末尾列出最先会用到的几条命令：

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

[CLI 参考](../reference/cli.md)介绍了每条命令和每个选项。

## 不安装直接使用

[网页生成器](web-generator.md)在浏览器中运行同一个项目生成器，并以 zip 文件的形式提供生成的项目。不过，要运行这个项目，你的机器上仍然需要安装 Python。

## 下一步

[生成你的第一个 FastAPI 应用](../learn/generate.md)会带你创建一个项目并运行它。
