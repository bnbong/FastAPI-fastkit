# Übersetzungsleitfaden

Die Dokumentation erscheint in sieben Sprachen: Englisch (`en`), Koreanisch (`ko`), Japanisch (`ja`), Chinesisch (`zh`), Spanisch (`es`), Französisch (`fr`) und Deutsch (`de`).

Diese Seite erklärt:

- was übersetzt wird;
- was auf Englisch bleibt;
- wie die generierten Tabellen, die Katalogtexte und die Seite des Web-Generators übersetzt werden;
- wie die Tests eine Übersetzung prüfen.

## Englisch ist die Quelle

Jede Seite wird zuerst auf Englisch geschrieben, in `docs/en/`. Jede Sprache hat dieselbe Seite unter demselben Pfad in `docs/<lang>/`, zum Beispiel `docs/en/learn/generate.md` und `docs/ko/learn/generate.md`.

Jede Seite existiert in allen sieben Sprachen; wenn du eine englische Seite hinzufügst oder änderst, folgen die sechs Übersetzungen im selben Pull Request oder im nächsten.

Hat eine Sprache für eine Seite keine Datei, zeigt die Website im Menü dieser Sprache die englische Seite. Betrachte das als Lücke, die gefüllt werden muss, nicht als Normalzustand.

`CHANGELOG.md` bleibt auf Englisch. Jede `docs/<lang>/changelog.md` enthält nur `\{!CHANGELOG.md!}`, was die englische Datei einbindet.

## Was auf Englisch bleibt

- Alles, was die Kommandozeile ausgibt oder abfragt: Abfragen, Meldungen, Tabellen, Hilfetexte und andere Ausgaben. Die Leser vergleichen die Seite mit ihrem Terminal.
- Befehle, Optionen, Dateinamen, Pfade, Code, Konfigurationsschlüssel und Paketnamen, innerhalb und außerhalb von Codeblöcken.
- Codeblöcke. Jeder umzäunte Block bleibt genau wie im Englischen, einschließlich Kommentaren und Beispielausgaben.
- Die generierten `cli`-Blöcke (die `--help`-Texte auf der Seite der CLI-Referenz) und die Titel der Prüfungen in der Tabelle `doctor-checks`. Das Skript erzeugt sie in jeder Sprache auf Englisch.
- Text in Bildern. Bilder sind gemeinsame Dateien in `docs/img/`; jede Sprache verwendet dasselbe Bild, verlinke es also und erstelle nie eine übersetzte Kopie.
- Linkziele und Überschriften-IDs. Manche Überschriften enden mit einer ID wie `{#features}`, weil andere Seiten und Weiterleitungen darauf verlinken. Übersetze den Text der Überschrift und behalte die ID bei. Die Überschriften mit Template-IDs auf der Seite der Beispielprojekte (`## fastapi-auth-jwt {#fastapi-auth-jwt}` und die anderen) bleiben, wie sie sind.

Übersetze den Fließtext drumherum, die Überschriften, die Texte der Hinweisboxen, die Linktexte und den Alternativtext jedes Bildes. Lass relative Links, wie sie sind: Die Pfade sind in jeder Sprache gleich.

## Generierte Blöcke

Manche Tabellen werden aus dem Katalog und dem CLI erzeugt. In der Seite stehen sie zwischen zwei Kommentarzeilen:

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

1. Kopiere die zwei Kommentarzeilen aus der englischen Seite und übersetze oder bearbeite nie, was dazwischen steht.
2. Erzeuge die Blöcke deiner Sprache:

    ```console
    $ python scripts/docs_blocks.py --lang ko
    $ python scripts/docs_blocks.py --check
    ```

Katalogblöcke (`levels`, `features`, `rules`, `package-managers`, `examples`, `concepts`) nehmen ihre Texte aus dem Katalog-Overlay der Sprache der Seite, das weiter unten beschrieben ist.

Die festen Wörter der Tabellen stammen aus der Tabelle `HEADINGS` am Anfang von `scripts/docs_blocks.py`:

- Spaltenüberschriften;
- kurze Sätze wie `{when} needs {require}.`;
- die Satzzeichen und Verbindungswörter von Listen (`separator`, `join_or`, `join_and`), damit eine Sprache wie Japanisch die Leerzeichen um sie herum weglassen kann.

Eine übersetzte Sprache braucht einen Eintrag mit jedem Schlüssel von `en` und denselben `{placeholders}`; eine Sprache ohne Eintrag bekommt die englischen Wörter.

Die `cli`-Blöcke und die Titel der Prüfungen in der Tabelle `doctor-checks` bleiben auf Englisch, weil sie der eigene Text der Kommandozeile sind.

## Katalog-Overlays {#catalog-overlays}

Diese Texte stammen aus dem Katalog:

- Beschreibungen der Stufen;
- Bezeichnungen und Zusammenfassungen der Features;
- Regelmeldungen;
- Konzepttitel;
- die Texte der Liste „Next steps“.

Der englische Text steht in `src/fastapi_fastkit/catalog/catalog.toml`. Jede Sprache hat ein Overlay unter `src/fastapi_fastkit/catalog/i18n/<lang>.toml` mit denselben Schlüsseln:

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다."
```

Die Overlays speisen die generierten Blöcke und die Seite des Web-Generators.

Um jeden zu übersetzenden Schlüssel zu sehen, gibst du das englische Grundgerüst aus:

```console
$ python -m fastapi_fastkit.catalog strings
[levels."hello"]
label = "Hello"
description = "One main.py: 3 endpoints, in-memory data, tests."
...
```

Regeln, die `tests/test_catalog` prüft:

- Ein Overlay übersetzt jeden Text des Grundgerüsts und hat keinen Schlüssel, den der Katalog nicht hat.
- IDs, Paketnamen und URLs werden nie übersetzt, und Code-Spans in Backticks bleiben genau wie im Englischen.
- Platzhalter wie `{services}` bleiben erhalten, mit denselben Namen.
- Ein Text darf nur bei den wenigen Namen, die in `tests/test_catalog/test_overlays.py` aufgeführt sind, mit dem Englischen übereinstimmen (zum Beispiel bei der Bezeichnung `Hello` der Stufe).

## Seite des Web-Generators

`docs/<lang>/start/web-generator.md` ist eine Kopie der englischen Seite, in der du nur Folgendes übersetzt:

- die H1 und den einleitenden Absatz (behalte den Pyodide-Link und den Code-Span `fastkit init ... --no-venv` bei);
- den Text von `<noscript>`, wobei `<code>fastkit init</code>` und das `href` des Links erhalten bleiben und der Linktext übersetzt wird;
- den Text des Absatzes `fkg-static`;
- den Satz und den Linktext des versteckten Absatzes `fkg-static-failed`, wobei `hidden`, die Klasse, `<code>fastkit init</code>` und das `href` erhalten bleiben.

Behalte die Front Matter, die Zeile `<div id="fastkit-generator" class="fkg" data-fkg-schema="1">`, jedes Tag und die Zeile `<script>` Byte für Byte bei, und lass keine Leerzeile innerhalb des `<div>`.

Die eigenen Strings der Seite stehen in `docs/js/web-generator-strings/<lang>.json`: eine flache Datei `{"key": "text"}` in UTF-8 mit LF-Zeilenenden und zwei Leerzeichen Einrückung. Für jede Sprachdatei gelten diese Regeln:

- Sie hat genau die Schlüssel von `en.json` in derselben Reihenfolge.
- Jeder Text behält die `{placeholder}`-Namen des englischen Textes (`{name}`, `{package}`, `{max}`, `{count}`, `{filename}`, `{version}`, `{commit}`).
- Die Texte enthalten kein HTML.

Übersetze nicht:

- `fastkit`, `fastkit init`, `--author`, `--author-email` und `git config`;
- `Pyodide`, `MPL-2.0`, `PyPI` und `PowerShell`;
- `Ctrl+C` / `⌘C`;
- das Beispiel `orjson, httpx>=0.28`;
- `(_)` / `(-)`.

`tests/test_docs/test_web_generator_page.py` prüft die Schlüssel und Platzhalter.

## Menübezeichnungen

Die Menübezeichnungen stammen aus `nav` in `mkdocs.yml`. Jede Sprache führt ihre übersetzten Bezeichnungen unter `nav_translations` auf:

```yaml title="mkdocs.yml"
        - locale: ko
          name: 한국어
          build: true
          nav_translations:
            Home: 홈
            Web Generator: 웹 생성기
            Start: 시작하기
```

Eine Bezeichnung, die nicht aufgeführt ist, bleibt auf Englisch. Eine übersetzte Sprache führt deshalb jede Bezeichnung eines Abschnitts und einer Seite der `nav` auf; `tests/test_docs/test_locale_parity.py` prüft das.

Wenn die englische `nav` eine neue Bezeichnung bekommt, füge sie jeder übersetzten Sprache hinzu. Behalte die Zeilenenden von `mkdocs.yml` bei.

## Maschinelle Übersetzung

`scripts/translate.py` schickt englische Seiten an die OpenAI-API und schreibt das Ergebnis unter demselben Pfad nach `docs/<lang>/`. Eine andere OpenAI-kompatible API funktioniert auch: Übergib ihre Adresse mit `--api-base-url`.

Das Skript braucht die Abhängigkeitsgruppe `translation` (`pdm install -G translation`) und einen API-Schlüssel in `--api-key` oder `TRANSLATION_API_KEY`.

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

Verwende es mit Bedacht:

- Ohne `--files` übersetzt es jede `.md`-Datei unter `docs/en/` und überschreibt die vorhandenen Übersetzungen. Übergib die gemeinten Seiten mit `--files` (Pfade relativ zu `docs/en/`).
- Es übersetzt nie `start/web-generator.md`, für die die Regeln weiter oben gelten, und auch nicht `changelog.md`.
- Codeblöcke, generierte Blöcke und die Front Matter werden nicht an die API geschickt und kommen unverändert zurück, mit den Zeilenenden der Datei. Führe danach `python scripts/docs_blocks.py --lang <lang>` aus, um die generierten Blöcke in deiner Sprache zu erzeugen.
- Wenn eine Seite nicht übersetzt werden kann, zum Beispiel weil in der Antwort eine der Platzhalterzeilen fehlt, die für den Code stehen, schreibt das Skript die anderen Seiten und endet dann mit Exit-Status 1.
- Ohne `--no-pr` erstellt es einen Branch, committet, pusht und eröffnet mit `gh` einen Pull Request und wechselt dann auf `main`. Übergib `--no-pr`, um die Dateien zuerst lokal durchzusehen.
- Eine Person, die die Sprache fließend spricht, prüft jede maschinelle Übersetzung, bevor sie gemergt wird.

`make translate LANG=ko MODEL=gpt-4o-mini` führt dasselbe Skript aus. Der Workflow „Translate Documentation“ auf GitHub führt es aus, erzeugt die generierten Blöcke und eröffnet den Pull Request.

## Eine Sprache übersetzen

Eine Sprache ist entweder ausstehend, mit ihren alten Seiten aus 1.x, oder übersetzt. Die ausstehenden Sprachen sind in `PENDING_LOCALES` in `tests/test_docs/docs_support.py` aufgeführt.

Der Pull Request, der eine Sprache übersetzt:

1. Übersetzt jede Seite von `docs/en/` nach `docs/<lang>/` unter demselben Pfad, einschließlich des Alternativtexts jedes Bildes.
2. Löscht die Seiten in `docs/<lang>/`, zu denen es keine englische Seite gibt. Ihre alten Adressen leiten auf die neuen Seiten weiter.
3. Fügt in `HEADINGS` in `scripts/docs_blocks.py` den Eintrag der Sprache mit jedem Schlüssel von `en` hinzu.
4. Erzeugt die generierten Blöcke mit `python scripts/docs_blocks.py --lang <lang>`.
5. Entfernt die Sprache aus `PENDING_LOCALES`, damit die unten beschriebenen Prüfungen für sie laufen.

## Deine Übersetzung prüfen

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

Für jede Sprache, die nicht ausstehend ist, vergleicht `tests/test_docs/test_locale_parity.py` jede Seite mit der englischen Seite und nennt die Seite und das Problem:

- dieselben Seiten wie in `docs/en/`, nicht mehr und nicht weniger, und eine `changelog.md`, die mit der englischen Datei identisch ist;
- dieselben generierten Blöcke in derselben Reihenfolge, für die Sprache erzeugt, und dieselbe Front Matter;
- dieselben Codeblöcke mit identischem Inhalt;
- dieselben Überschriftenebenen in derselben Reihenfolge, dieselben Überschriften-IDs und dieselben Hinweisboxen und Tabs (`!!!`, `???`, `===`) mit ihren Typen;
- dieselbe Anzahl an Absätzen und Listeneinträgen auf der Seite sowie Tabellen mit denselben Zeilen und derselben Anzahl an Zellen in jeder Zeile;
- dieselben Bilder in derselben Reihenfolge, jedes mit einem Alternativtext, und dieselben Linkziele;
- jeder Link auf ein `#fragment` erreicht eine Überschrift der Seite in dieser Sprache;
- übersetzter Fließtext: Eine Seite, die aus dem englischen Text besteht, fällt durch, ebenso ein Satz aus vier oder mehr Wörtern, der auf Englisch geblieben ist (außerhalb von Tabellen).

Der Strict-Build schlägt bei einem Link auf eine Seite fehl, die weder in deiner Sprache noch auf Englisch existiert.

Öffne die gebauten Seiten deiner Sprache und prüfe:

- die Menübezeichnungen;
- die generierten Tabellen;
- die Seite des Web-Generators.
