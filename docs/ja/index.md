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

FastAPI-fastkit は、`main.py` 1 ファイルだけのプロジェクトから、データベース、認証、テスト、Docker を備えた本番向けの構成まで、[FastAPI](https://github.com/fastapi/fastapi) のプロジェクトを作成します。作成したプロジェクトは、同じ `fastkit` コマンドで実行し、ルートを追加し、既知の問題がないか検査できます。

## ここから始める

- **fastkit をインストールする**: [インストール](start/installation.md)の手順に従ってインストールし、`fastkit init` を実行してください。
- **インストールせずに試す**: [Web ジェネレーター](start/web-generator.md)を使うと、ブラウザー上でプロジェクトを作成し、zip ファイルとして受け取れます。
- **FastAPI を初めて使う方**: 「学ぶ」コースは[最初の FastAPI アプリを生成する](learn/generate.md)から始まり、1 つのプロジェクトが単一ファイルから本番環境に至るまでを順に追っていきます。

![layered レベルと SQLite を選んだ Web ジェネレーターのページ。フォーム、ファイル一覧、選択内容に対応する fastkit init コマンド、"Generate and download" ボタンが表示されています](img/2.0/index-web-generator.png)

## レベル

`fastkit init` は最初にレベルを尋ねます。各レベルは 1 つ前のレベルに構造を加えたもので、既定のレベルは `hello` です。

<!-- fastkit:generated levels -->

| レベル | 説明 | テンプレート | データベースの質問 | 最初に読むファイル |
| --- | --- | --- | --- | --- |
| `hello` | main.py 1 ファイルにエンドポイント 3 つとメモリ上のデータをまとめ、テストも付いています。 | `fastapi-hello` | なし | `main.py` を上から下まで読んでみましょう。各コメントに、その部分を説明する FastAPI チュートリアルのページへのリンクがあります。 |
| `single-file` | アプリ全体を 1 つのモジュールにまとめた構成で、設定とテストも用意しています。 | `fastapi-single-module`(プリセット `single-module`) | あり(既定値: None) | `src/main.py` を読みましょう。設定、アプリ、ルートが 1 つのモジュールにまとまっています。 |
| `layered` | ルート、CRUD、スキーマ、コア設定がレイヤーごとに分かれています。 | `fastapi-default`(プリセット `classic-layered`) | あり(既定値: None) | `src/main.py` を読み、続いて `src/api/routes/items.py`、`src/crud/items.py`、`src/schemas/items.py` を読みましょう。 |
| `domain` | ドメインごとにパッケージを 1 つ置き、その中にルーター、サービス、リポジトリを持たせます。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: None) | `src/app/main.py` を読み、続いて `src/app/domains/items/` の `router.py`、`service.py`、`repository.py` を読みましょう。 |
| `production` | ドメイン型に PostgreSQL、Alembic、JWT、CI、Docker を加えた構成です。 | `fastapi-domain-starter`(プリセット `domain-starter`) | あり(既定値: PostgreSQL) | `src/app/main.py` を読み、続いて `src/app/domains/items/` を読みましょう。README.md には、選択した機能が 1 つずつ説明されています。 |

<!-- /fastkit:generated -->

## サンプルプロジェクト

`fastkit init --template <name>` は、レベルの代わりに完成したサンプルプロジェクトをコピーします。各サンプルの説明は[サンプルプロジェクトから始める](how-to/example-projects.md)にあります。

<!-- fastkit:generated examples -->

| テンプレート | 説明 | 最初に読むファイル |
| --- | --- | --- |
| `fastapi-custom-response` | カスタムレスポンスの仕組みを備えた、非同期のアイテム管理 API です。 | `src/main.py` を読み、続いて `src/helper/responses.py` と `src/api/routes/items.py` を読むと、レスポンスのエンベロープの構造が分かります。 |
| `fastapi-auth-jwt` | JWT 認証を備えた FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/domains/auth/` と `src/app/core/security.py` を読みましょう。 |
| `fastapi-sqlmodel` | SQLModel を使う FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/domains/items/` と `src/app/db/session.py` を読みましょう。PostgreSQL や MySQL への切り替え方は README に書かれています。 |
| `fastapi-mcp` | MCP を使う FastAPI プロジェクトです。 | `src/main.py` を読み、続いて `src/mcp_server/router.py` と `src/auth/` を読みましょう。 |
| `fastapi-llm-agent` | LLM エージェントを使う FastAPI プロジェクトです。 | `src/app/main.py` を読み、続いて `src/app/api/chat.py` と `src/app/llm/agent.py` を読みましょう。 |

<!-- /fastkit:generated -->

## ドキュメントの構成

- [ハウツーガイド](how-to/choose-a-level.md): レベルの選び方、機能のカスタマイズ、スクリプトからの `fastkit init` の実行、プロジェクトの検査、fastkit 1.x からのアップグレードなど、作業ごとのページがあります。
- [リファレンス](reference/cli.md): すべてのコマンドとオプション、レベルと機能、生成されたプロジェクトの中身を説明しています。
- [コントリビューション](contributing/development-setup.md): リポジトリのセットアップ、テンプレートの作成、ドキュメントの翻訳の方法を案内しています。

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
