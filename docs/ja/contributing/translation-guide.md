# 翻訳ガイド

このドキュメントは、英語(`en`)、韓国語(`ko`)、日本語(`ja`)、中国語(`zh`)、スペイン語(`es`)、フランス語(`fr`)、ドイツ語(`de`)の 7 言語で公開しています。

このページでは、次の内容を説明します。

- 何を翻訳するのか
- 何を英語のまま残すのか
- 生成される表、カタログのテキスト、Web ジェネレーターのページをどのように翻訳するのか
- テストが翻訳をどのようにチェックするのか

## 原文は英語です

すべてのページは、まず `docs/en/` に英語で書きます。各言語には `docs/<lang>/` の下の同じパスに同じページがあります。たとえば、`docs/en/learn/generate.md` に対応するのは `docs/ko/learn/generate.md` です。

すべてのページは 7 言語すべてにそろっている必要があります。英語のページを追加または変更したときは、同じプルリクエストか次のプルリクエストで 6 つの翻訳も更新します。

ある言語にページのファイルがない場合、サイトはその言語のメニューに英語のページを表示します。これを通常の状態とは考えず、埋めるべき欠落として扱ってください。

`CHANGELOG.md` は英語のままにします。各 `docs/<lang>/changelog.md` には、英語のファイルを取り込む `\{!CHANGELOG.md!}` だけを書きます。

## 英語のまま残すもの

- コマンドラインが出力する内容や尋ねる内容はすべて英語のまま残します。プロンプト、メッセージ、表、ヘルプテキストなどの出力がこれに当たります。読者はページと自分のターミナルを見比べるからです。
- コマンド、オプション、ファイル名、パス、コード、設定キー、パッケージ名は、コードブロックの中でも外でも英語のまま残します。
- コードブロックは英語のまま残します。フェンスで囲んだブロックは、コメントや出力例も含めてすべて英語のページとまったく同じにします。
- `cli` 生成ブロック(CLI リファレンスのページにある `--help` のテキスト)と、`doctor-checks` の表にあるチェックのタイトルは英語のまま残します。スクリプトは、どの言語でもこれらを英語でレンダリングします。
- 画像の中のテキストは英語のまま残します。画像は `docs/img/` にある共有ファイルで、すべての言語が同じ画像を使います。画像にはリンクするだけにして、翻訳したコピーは決して作らないでください。
- リンク先と見出しの id は英語のまま残します。一部の見出しの末尾には `{#features}` のような id があります。ほかのページやリダイレクトがこの id にリンクしているためです。見出しのテキストは翻訳し、id はそのまま残してください。サンプルプロジェクトのページにあるテンプレート id の見出し(`## fastapi-auth-jwt {#fastapi-auth-jwt}` など)は変更しません。

これらを囲む本文、見出し、注記ブロック(admonition)のテキスト、リンクのテキスト、すべての画像の代替テキストは翻訳します。相対リンクはそのまま残してください。パスはどの言語でも同じです。

## 生成ブロック

一部の表は、カタログと CLI から生成されます。ページの中では、これらの表は 2 つのコメント行のあいだに置かれています。

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

1. 2 つのコメント行は英語のページからコピーし、そのあいだの内容は決して翻訳も編集もしないでください。
2. 自分の言語のブロックをレンダリングします。

    ```console
    $ python scripts/docs_blocks.py --lang ko
    $ python scripts/docs_blocks.py --check
    ```

カタログのブロック(`levels`、`features`、`rules`、`package-managers`、`examples`、`concepts`)は、ページの言語のカタログのオーバーレイからテキストを取得します。オーバーレイについては後で説明します。

表の決まった文言は、`scripts/docs_blocks.py` の先頭にある `HEADINGS` テーブルから取得します。

- 列見出し
- `{when} needs {require}.` のような短い文
- リストの区切り記号とつなぎ方(`separator`、`join_or`、`join_and`)。日本語のように区切りの前後の空白をなくしたい言語にも対応できるよう、ここに含めています。

翻訳済みの言語には、`en` のすべてのキーと同じ `{placeholders}` を持つエントリーが必要です。エントリーのない言語には英語の文言が使われます。

`cli` ブロックと `doctor-checks` の表にあるチェックのタイトルは、コマンドライン自身のテキストなので英語のまま残ります。

## カタログのオーバーレイ {#catalog-overlays}

次のテキストはカタログから取得します。

- レベルの説明
- 機能のラベルと概要
- ルールのメッセージ
- 概念のタイトル
- Next steps のテキスト

英語のテキストは `src/fastapi_fastkit/catalog/catalog.toml` にあります。各言語には同じキーを持つオーバーレイが `src/fastapi_fastkit/catalog/i18n/<lang>.toml` にあります。

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다."
```

オーバーレイは、生成ブロックと Web ジェネレーターのページにテキストを提供します。

翻訳が必要なキーをすべて確認するには、英語のスケルトンを出力します。

```console
$ python -m fastapi_fastkit.catalog strings
[levels."hello"]
label = "Hello"
description = "One main.py: 3 endpoints, in-memory data, tests."
...
```

`tests/test_catalog` がチェックするルールは次のとおりです。

- オーバーレイはスケルトンのテキストをすべて翻訳し、カタログにないキーを持ちません。
- id、パッケージ名、URL は決して翻訳せず、バッククォートで囲んだコードは英語とまったく同じにします。
- `{services}` のようなプレースホルダーは、同じ名前のまま残します。
- 英語と同じテキストが許されるのは、`tests/test_catalog/test_overlays.py` に列挙されたいくつかの名前(たとえば `Hello` レベルのラベル)だけです。

## Web ジェネレーターのページ

`docs/<lang>/start/web-generator.md` は英語のページのコピーで、翻訳するのは次の部分だけです。

- H1 と導入の段落(Pyodide のリンクと `fastkit init ... --no-venv` のコードはそのまま残します)。
- `<noscript>` のテキスト。`<code>fastkit init</code>` とリンクの `href` はそのまま残し、リンクのテキストを翻訳します。
- `fkg-static` の段落のテキスト。
- 非表示の `fkg-static-failed` の段落にある文とリンクのテキスト。`hidden`、クラス、`<code>fastkit init</code>`、`href` はそのまま残します。

フロントマター、`<div id="fastkit-generator" class="fkg" data-fkg-schema="1">` の行、すべてのタグ、`<script>` の行は 1 バイトも変えずに残し、`<div>` の中には空行を入れないでください。

ページ自身の文字列は `docs/js/web-generator-strings/<lang>.json` にあります。このファイルは UTF-8、改行コード LF、2 スペースのインデントで書かれた、入れ子のない `{"key": "text"}` 形式のファイルです。各言語のファイルは次のルールに従います。

- `en.json` とまったく同じキーを同じ順序で持ちます。
- 各テキストは、英語のテキストにある `{placeholder}` の名前(`{name}`、`{package}`、`{max}`、`{count}`、`{filename}`、`{version}`、`{commit}`)をそのまま使います。
- テキストには HTML を含めません。

次のものは翻訳しないでください。

- `fastkit`、`fastkit init`、`--author`、`--author-email`、`git config`
- `Pyodide`、`MPL-2.0`、`PyPI`、`PowerShell`
- `Ctrl+C` / `⌘C`
- 例として示す `orjson, httpx>=0.28`
- `(_)` / `(-)`

キーとプレースホルダーは `tests/test_docs/test_web_generator_page.py` がチェックします。

## メニューのラベル

メニューのラベルは、`mkdocs.yml` の `nav` から取得します。各言語は、翻訳したラベルを `nav_translations` の下に列挙します。

```yaml title="mkdocs.yml"
        - locale: ko
          name: 한국어
          build: true
          nav_translations:
            Home: 홈
            Web Generator: 웹 생성기
            Start: 시작하기
```

列挙されていないラベルは英語のまま表示されます。そのため、翻訳済みの言語は `nav` にあるセクションとページのラベルをすべて列挙します。これは `tests/test_docs/test_locale_parity.py` がチェックします。

英語の `nav` に新しいラベルが加わったら、翻訳済みのすべての言語に追加してください。`mkdocs.yml` の改行コードは変えずにそのまま保ってください。

## 機械翻訳

`scripts/translate.py` は英語のページを OpenAI API に送り、その結果を `docs/<lang>/` の同じパスに書き込みます。OpenAI 互換のほかの API も使えます。その場合は、API のアドレスを `--api-base-url` で渡します。

このスクリプトには、`translation` 依存関係グループ(`pdm install -G translation`)と、`--api-key` または `TRANSLATION_API_KEY` で渡す API キーが必要です。

```console
$ python scripts/translate.py --help
usage: translate.py [-h] [--target-lang TARGET_LANG] [--api-provider {openai}]
                    [--api-key API_KEY] [--api-base-url API_BASE_URL]
                    [--model MODEL] [--no-pr] [--files FILES [FILES ...]]
                    [--docs-dir DOCS_DIR] [--max-retries MAX_RETRIES]
                    [--retry-delay RETRY_DELAY]
                    [--request-delay REQUEST_DELAY]
...
```

使うときは次の点に注意してください。

- `--files` を指定しないと、`docs/en/` の下にあるすべての `.md` ファイルを翻訳し、既存の翻訳を上書きします。翻訳したいページを `--files` で指定してください(パスは `docs/en/` からの相対パスです)。
- `start/web-generator.md`(このページのルールは前述のとおりです)と `changelog.md` は決して翻訳しません。
- コードブロック、生成ブロック、フロントマターは API に送られず、ファイルの改行コードも保ったまま、変更されずに戻ってきます。翻訳の後で `python scripts/docs_blocks.py --lang <lang>` を実行し、生成ブロックを自分の言語でレンダリングしてください。
- 翻訳できないページがあった場合(たとえば、コードの代わりに置いたプレースホルダーの行が応答から 1 つ消えた場合)、スクリプトはほかのページを書き込んでから終了ステータス 1 で終了します。
- `--no-pr` を指定しないと、スクリプトはブランチを作成し、コミットとプッシュを行い、`gh` でプルリクエストを作成してから `main` に切り替えます。先にファイルをローカルで確認したい場合は `--no-pr` を指定してください。
- 機械翻訳はすべて、マージする前にその言語を流暢に使える人がレビューします。

`make translate LANG=ko MODEL=gpt-4o-mini` でも同じスクリプトを実行できます。GitHub の "Translate Documentation" ワークフローはこのスクリプトを実行し、生成ブロックをレンダリングしてからプルリクエストを作成します。

## 言語を翻訳する

各言語は、古い 1.x のページが残っている翻訳待ちの状態か、翻訳済みの状態のどちらかです。翻訳待ちの言語は、`tests/test_docs/docs_support.py` の `PENDING_LOCALES` に列挙されています。

ある言語を翻訳するプルリクエストでは、次の作業を行います。

1. `docs/en/` のすべてのページを、`docs/<lang>/` の同じパスに翻訳します。すべての画像の代替テキストも翻訳します。
2. `docs/<lang>/` にあるページのうち、英語のページがないものを削除します。それらの古いアドレスは新しいページにリダイレクトされます。
3. `scripts/docs_blocks.py` の `HEADINGS` に、`en` のすべてのキーを持つその言語のエントリーを追加します。
4. `python scripts/docs_blocks.py --lang <lang>` で生成ブロックをレンダリングします。
5. `PENDING_LOCALES` からその言語を削除し、次に説明するチェックがその言語にも実行されるようにします。

## 翻訳をチェックする

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

翻訳待ちでないすべての言語について、`tests/test_docs/test_locale_parity.py` は各ページを英語のページと比較し、問題があればそのページと問題の内容を示します。

- `docs/en/` と同じページがあり、多すぎも少なすぎもしないこと。`changelog.md` は英語のファイルと同一であること。
- 同じ生成ブロックが同じ順序であり、その言語でレンダリングされていること。フロントマターも同じであること。
- 同じコードブロックがあり、内容が同一であること。
- 同じレベルの見出しが同じ順序で並び、見出しの id が同じであること。注記ブロックとタブ(`!!!`、`???`、`===`)も、種類を含めて同じであること。
- ページ内の段落とリスト項目の数が同じであること。表の行が同じで、各行のセルの数も同じであること。
- 同じ画像が同じ順序であり、それぞれに代替テキストがあること。リンク先も同じであること。
- `#fragment` へのリンクがすべて、その言語のページにある見出しに届くこと。
- 本文が翻訳されていること。英語のテキストのままのページは失敗します。英語のまま残った 4 語以上の文も失敗の原因になります(表の中は除きます)。

strict ビルドは、自分の言語にも英語にも存在しないページへのリンクがあると失敗します。

ビルドした自分の言語のページを開き、次の点を確認してください。

- メニューのラベル
- 生成された表
- Web ジェネレーターのページ
