# インストール

fastkit は Python で書かれたコマンドラインツールです。一度インストールすれば、マシン上のどこからでも `fastkit` コマンドで FastAPI のプロジェクトを作成し、実行し、検査できます。

## 必要な環境

- **Python 3.12 以降。** `python3 --version` で確認できます(Windows では `py -3.12 --version`)。
- **uv(任意)。** [uv](https://docs.astral.sh/uv/) がインストールされている場合、fastkit は uv を使って各プロジェクトの仮想環境を作成し、パッケージをインストールします。インストールされていない場合は pip を使います。`fastkit init --package-manager` で pdm や Poetry(バージョン 2 以降)を選ぶこともできます。

## pip でインストールする

仮想環境とは、専用の Python とパッケージを持つフォルダーです。そこにインストールしたツールは、システムのほかの部分と混ざりません。

仮想環境を作成して有効化し、その中に fastkit をインストールします。

```console
$ python3 -m venv .venv
$ source .venv/bin/activate  # Windows: .venv\Scripts\activate
$ pip install fastapi-fastkit
```

`fastkit` コマンドは、この仮想環境が有効な間だけ使えます。

あとでアップグレードするときは、同じ仮想環境で `pip install -U fastapi-fastkit` を実行してください。

## uv でインストールする

`uv tool install` は fastkit を専用の環境に入れ、`fastkit` コマンドを `PATH` 上に置きます。そのため、何かを有効化する必要はありません。

```console
$ uv tool install fastapi-fastkit
```

ツールのディレクトリが `PATH` に含まれていないという警告を uv が表示した場合は、`uv tool update-shell` を実行してから新しいターミナルを開いてください。

あとでアップグレードするときは、`uv tool upgrade fastapi-fastkit` を実行します。

## インストールを確認する

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0
```

`fastkit --help` はすべてのコマンドを一覧表示し、最後に、はじめに使うコマンドをまとめて示します。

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

各コマンドとオプションの説明は [CLI リファレンス](../reference/cli.md)にあります。

## インストールせずに使う

[Web ジェネレーター](web-generator.md)は、同じプロジェクトジェネレーターをブラウザー上で実行し、プロジェクトを zip ファイルとして渡します。ただし、プロジェクトを実行するには、マシンに Python が必要です。

## 次へ

[最初の FastAPI アプリを生成する](../learn/generate.md)では、プロジェクトを作成して実行します。
