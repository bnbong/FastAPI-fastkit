<p align="center">
    <img align="top" width="70%" src="img/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
</p>
<p align="center">
<em><b>FastAPI-fastkit</b>: Python と FastAPI を初めて使う方のための、速くて使いやすいスターターキット</em>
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

FastAPI-fastkit は、動作するコードとテストを備えた [FastAPI](https://github.com/fastapi/fastapi) のプロジェクトを作成します。レベルは 5 つあり、エンドポイント 3 つだけの `main.py` 1 ファイルから、データベース、認証、CI、Docker を備えた本番向けの構成までをつないでいます。各レベルは 1 つ前のレベルを土台にしています。

どのレベルのコードも、読めば内容が分かるように作られています。コメントには各概念を説明する FastAPI のドキュメントのページへのリンクがあり、どのプロジェクトにも最後に次のステップの一覧が付いています。

## どこから始めるか {#where-to-start}

- **ブラウザーで試す**: [Web ジェネレーター](start/web-generator.md)を使うと、何もインストールせずにプロジェクトを作成し、zip ファイルとして受け取れます。
- **fastkit をインストールしてプロジェクトを作成する**: [インストール](start/installation.md)の手順に従ってインストールし、`fastkit init` を実行してください。
- **FastAPI を段階的に学ぶ**: 「学ぶ」コースは[最初の FastAPI アプリを生成する](learn/generate.md)から始まり、1 つのプロジェクトが本番環境に至るまでを順に追っていきます。
- **調べものをする**: [ハウツーガイド](how-to/choose-a-level.md)の各ページはそれぞれ 1 つの作業を扱い、[リファレンス](reference/cli.md)はすべてのコマンド、オプション、レベル、機能を説明しています。
- **fastkit 1.x からアップグレードする**: [fastkit 1.x からアップグレードする](how-to/upgrade-from-1x.md)のページに、コマンドとスクリプトで変更が必要な点をまとめています。既存のプロジェクトは引き続きそのまま動作します。

## ブラウザーで使う {#in-your-browser}

[Web ジェネレーター](start/web-generator.md)は Spring Initializr と同じように使えます。

1. レベル、データベース、機能を選びます。
2. 選択に応じてファイル一覧が変わるのを確かめます。
3. プロジェクトを zip ファイルとしてダウンロードします。

このページは fastkit のジェネレーターそのものを [Pyodide](https://pyodide.org/) でブラウザー上で実行するため、入力した内容がどこかに送信されることはありません。

zip には、ページのフォームの横に表示される `fastkit init ... --no-venv` コマンドを実行した場合と同じファイルが入っています。

![layered レベルと SQLite を選んだ Web ジェネレーターのページ。フォーム、ファイル一覧、選択内容に対応する fastkit init コマンド、"Generate and download" ボタンが表示されています](img/2.0/index-web-generator.png)

ダウンロードが終わると、ページにはこのプロジェクトの次のステップが表示されます。あわせて、選択した機能ごとに、その機能が追加したファイルと設定、ドキュメントへのリンクも表示されます。

![ダウンロード後の Web ジェネレーター。52 ファイルを含む shop.zip をダウンロードしたことを示す表示、cd shop から fastkit init --level production までの番号付きの Next steps、SQLite データベースについての Selected features セクションが表示されています](img/2.0/web-generator-result.png)

## ターミナルで使う {#in-your-terminal}

`fastkit init` は次の手順で進みます。

1. プロジェクト名とレベルを尋ねます。
2. 概要を表示します。
3. プロジェクトを作成します。
4. プロジェクトの依存関係をインストールします。

プロジェクト名を入力し、それ以外のすべての質問で Enter キーを押すと、`hello` レベルのプロジェクトができます。

実行の最後には Next steps パネルが表示され、プロジェクトの `README.md` には、クローンしたばかりのプロジェクトで実行する手順が書かれています。

![fastkit init を実行したターミナル。プロジェクト名 shop、Levels の表、Project summary、Next steps パネルが表示されています](img/2.0/generate-init-dialogue.svg)

スクリプトや CI では、すべての選択をオプションとして渡してください。そうすると質問は一切表示されません。

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

作成したプロジェクトの中では、次のコマンドを使えます。

- `fastkit runserver` はアプリを起動します。
- `fastkit addroute` はリソースを、そのルート、スキーマ、データ層、テストとともに追加します(`hello` 以外のどのレベルでも使えます)。
- `fastkit doctor` はプロジェクトに既知の問題がないかを検査します。

fastkit には Python 3.12 以降が必要で、uv、pip、pdm、Poetry のどれでも使えます。

## レベル {#levels}

各レベルは 1 つ前のレベルに構造を加えたものです。fastkit はプロジェクトを別のレベルに変換しません。コードを次のレベルの構成に移す方法は、「学ぶ」コースで説明しています。

`hello` 以外のすべてのレベルでは、データベースと、次のような機能を選べます。

- 認証
- バックグラウンドタスク
- キャッシュ
- マイグレーション
- 開発ツール
- Docker

詳しくは[機能をカスタマイズする](how-to/customise-features.md)を参照してください。

<!-- fastkit:generated levels -->

| レベル | 説明 | テンプレート | データベースの質問 | 最初に読むファイル |
| --- | --- | --- | --- | --- |
| `hello` | main.py 1 ファイルにエンドポイント 3 つとメモリ上のデータをまとめ、テストも付いています。 | `fastapi-hello` | なし | `main.py` を上から下まで読んでみましょう。各コメントに、その部分を説明する FastAPI チュートリアルのページへのリンクがあります。 |
| `single-file` | アプリ全体を 1 つのモジュールにまとめた構成で、設定とテストも用意しています。 | `fastapi-single-module`(プリセット `single-module`) | あり(既定値: None) | `src/main.py` を読みましょう。設定、アプリ、ルートが 1 つのモジュールにまとまっています。 |
| `layered` | ルート、CRUD、スキーマ、コア設定がレイヤーごとに分かれています。 | `fastapi-default`(プリセット `classic-layered`) | あり(既定値: None) | `src/main.py` を読み、続いて `src/api/routes/items.py`、`src/crud/items.py`、`src/schemas/items.py` を読みましょう。 |
| `domain` | ドメインごとにパッケージを 1 つ置き、その中にルーター、サービス、リポジトリを持たせます。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: None) | `src/app/main.py` を読み、続いて `src/app/domains/items/` の `router.py`、`service.py`、`repository.py` を読みましょう。 |
| `production` | ドメイン型に PostgreSQL、Alembic、JWT、CI、Docker を加えた構成です。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: PostgreSQL) | `src/app/main.py` を読み、続いて `src/app/domains/items/` を読みましょう。README.md には、選択した機能が 1 つずつ説明されています。 |

<!-- /fastkit:generated -->

## 1 つのプロジェクトで FastAPI を学ぶ {#learn-fastapi}

どのレベルでも、FastAPI の各概念は、生成されたコードの中でその概念が最初に登場する箇所で、短いコメントによって説明されます。コメントの最後には、公式チュートリアルの該当ページへのリンクがあります。

「学ぶ」コースでは、`shop` という 1 つのプロジェクトを `hello` レベルから `production` まで追っていきます。

1. [最初の FastAPI アプリを生成する](learn/generate.md)
2. [コードを理解する](learn/understand.md)
3. [アプリを拡張する](learn/extend.md)
4. [アプリをテストする](learn/test.md)
5. [ドメイン構成とデータベースへ移行する](learn/migrate.md)
6. [本番環境にデプロイする](learn/deploy.md)

## サンプルプロジェクト {#example-projects}

`fastkit init --template <name>` は、レベルの代わりに完成したサンプルプロジェクトをコピーします。各サンプルの説明は[サンプルプロジェクトから始める](how-to/example-projects.md)にあります。

<!-- fastkit:generated examples -->

| テンプレート | 説明 | 最初に読むファイル |
| --- | --- | --- |
| `fastapi-custom-response` | カスタムレスポンスの仕組みを備えた、非同期のアイテム管理 API です。 | `src/main.py` を読み、続いて `src/helper/responses.py` と `src/api/routes/items.py` を読むと、レスポンスのエンベロープの構造が分かります。 |
| `fastapi-auth-jwt` | JWT 認証を備えた FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/domains/auth/` と `src/app/core/security.py` を読みましょう。 |
| `fastapi-sqlmodel` | SQLModel を使う FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/domains/items/` と `src/app/db/session.py` を読みましょう。PostgreSQL や MySQL への切り替え方は README に書かれています。 |
| `fastapi-mcp` | MCP を使う FastAPI プロジェクトです。 | `src/main.py` を読み、続いて `src/mcp_server/router.py` と `src/auth/` を読みましょう。 |
| `fastapi-llm-agent` | LLM エージェントを使う FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/api/chat.py` と `src/app/llm/agent.py` を読みましょう。 |
| `fastapi-report-worker` | SQLite を使う FastAPI レポートワーカーです。 | `src/main.py` を読み、続いて `src/worker.py` を読みましょう。 |

<!-- /fastkit:generated -->

## ドキュメントの構成 {#documentation-map}

- [ハウツーガイド](how-to/choose-a-level.md): レベルの選び方、機能のカスタマイズ、スクリプトからの `fastkit init` の実行、プロジェクトの検査、fastkit 1.x からのアップグレードなど、作業ごとのページがあります。
- [リファレンス](reference/cli.md): すべてのコマンドとオプション、レベルと機能、生成されたプロジェクトの中身を説明しています。
- [コントリビューション](contributing/development-setup.md): リポジトリのセットアップ、テンプレートの作成、ドキュメントの翻訳の方法を案内しています。
- このドキュメントは English、한국어、日本語、中文、Español、Français、Deutsch で読めます。言語はページ上部の言語メニューで切り替えてください。

## FastAPI-fastkit が目指すもの

FastAPI-fastkit は、Python と FastAPI を初めて使う方に対して、速くて使いやすいスターターキットを提供することを目標にしています。

このアイデアは、FastAPI 入門者が最初から段階的に学べるように支援したいという思いから生まれました。これは [FastAPI 0.111.0 のバージョンアップ](https://github.com/fastapi/fastapi/releases/tag/0.111.0) で追加された FastAPI-cli パッケージが持つ実践的な意義とも軌を一にしています。

長く FastAPI を愛用してきた者として、FastAPI 開発者 [tiangolo](https://github.com/tiangolo) が表明した [素晴らしい動機](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417) を少しでも実現する手助けになるプロジェクトを作りたいと考えました。

FastAPI-fastkit は次の価値を提供することで、「最初の一歩」と「本番運用に耐えるアプリケーション」の間のギャップを埋めようとしています:

- **即座の生産性** - セットアップの複雑さに圧倒されがちな新規ユーザーに即時の生産性を提供
- **ベストプラクティス** - すべてのテンプレートにベストプラクティスが組み込まれており、利用者が正しい FastAPI のパターンを学べる
- **拡張可能な土台** - 初心者からエキスパートへ成長するに従って、共に拡張していける土台
- **コミュニティ駆動のテンプレート** - 実世界の FastAPI 利用パターンを反映したコミュニティ中心のテンプレート

## ライセンス

このプロジェクトは MIT ライセンスのもとで提供されています。詳細は [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) ファイルを参照してください。
