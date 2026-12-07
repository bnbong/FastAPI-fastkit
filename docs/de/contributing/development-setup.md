# Entwicklungsumgebung einrichten

Diese Seite zeigt, wie du:

- das Repository von FastAPI-fastkit einrichtest;
- seine Tests und Prüfungen ausführst;
- seine Coderegeln einhältst;
- die Dokumentation mit dem Web-Generator baust;
- ein Release vorbereitest.

Wie Pull Requests ablaufen, beschreibt `CONTRIBUTING.md` im Repository.

## Voraussetzungen

- Python 3.12 oder neuer (`requires-python = ">=3.12"`).
- git.
- PDM, das die CI-Workflows verwenden, oder uv. pip funktioniert ebenfalls.
- Node.js (die CI verwendet Version 22), nur um den Web-Generator mit der Kommandozeile zu vergleichen.

## Installieren

Klone das Repository und installiere fastkit im Editable-Modus zusammen mit den Entwicklerwerkzeugen:

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ pdm install -G dev -G test-runtime
$ pdm run pre-commit install
```

Mit uv führst du `uv sync --extra dev --group test-runtime` aus.

Mit pip:

1. Erstelle und aktiviere eine virtuelle Umgebung.
2. Führe `make dev-setup` aus. Das Target:
    - aktualisiert pip;
    - installiert fastkit mit `pip install -e ".[dev]"`;
    - installiert die Abhängigkeiten der Dokumentation aus `requirements-docs.txt`;
    - führt `pre-commit install` aus.
3. Führe für die Laufzeittests zusätzlich `pip install --group test-runtime` aus (pip 25.1 oder neuer).

Die Entwicklerwerkzeuge haben in `pyproject.toml` und in beiden Lockdateien dieselben Versionen:

- black 26.10.1;
- isort 9.0.1;
- mypy 2.3.1;
- ruff 0.17.6.

Die pre-commit-Hooks pinnen black, isort und mypy auf dieselben Versionen.

Nach einem Pull bringst du deine Umgebung mit `pdm sync -G dev --clean` (oder `uv sync --extra dev`) auf diesen Stand.

Die Tests, die erzeugte Anwendungen starten, brauchen FastAPI und einige weitere Pakete. Diese stellt die Abhängigkeitsgruppe `test-runtime` bereit; ohne sie werden diese Tests übersprungen.

Die CI installiert die Gruppe mit `pdm install -G dev -G test-runtime`. Lokal kannst du Folgendes verwenden:

- `pdm sync -G dev -G test-runtime --clean`;
- `uv sync --extra dev --group test-runtime`;
- `pip install --group test-runtime` (pip 25.1 oder neuer).

## Die Tests ausführen

`pytest` führt vom Wurzelverzeichnis des Repositorys aus die ganze Testsuite aus (`testpaths = ["tests"]`).

Mit `extended` markierte Tests sind langsamere End-to-End-Tests; lass sie weg, solange du an einer Änderung arbeitest:

```console
$ pdm run pytest -m "not extended"
$ pdm run pytest tests/test_docs -q
```

`make test` führt `pytest` aus, und `make test-coverage` führt es mit Messung der Testabdeckung aus (`--cov-fail-under=80`) und schreibt `htmlcov/` und `coverage.xml`.

Der Workflow „Test and Coverage“ führt die Testsuite unter Ubuntu mit Python 3.12, 3.13 und 3.14 und unter Windows mit Python 3.12 und 3.14 aus. Ein zweiter Job führt sie so aus, dass implizite Textkodierungen zu Fehlern werden, und noch einmal unter einer C-Locale ohne UTF-8.

## Prüfungen

```console
$ make lint
Running isort check...
isort --sp pyproject.toml --check .
Skipped 5 files
Running black check...
black --config pyproject.toml --check .
All done! ✨ 🍰 ✨
253 files would be left unchanged.
Running mypy check...
mypy --config-file pyproject.toml src
Success: no issues found in 98 source files
```

| Befehl | Was er tut |
| --- | --- |
| `make format` | Sortiert die Importe mit isort und formatiert mit black. |
| `make format-check` | Zeigt, was `make format` ändern würde, ohne etwas zu ändern. |
| `make lint` | isort und black im Prüfmodus, danach `mypy src` (strikt). |
| `make dev-check` | `make format-check`, `make lint` und `make test`. |
| `make dev-setup` | Installiert mit pip fastkit samt Entwicklerwerkzeugen, die Abhängigkeiten der Dokumentation und die pre-commit-Hooks. |
| `make help` | Listet alle Targets auf. |

Die pre-commit-Hooks führen dieselben Befehle für isort, black und mypy aus, dazu Prüfungen auf Leerraum, Dateiende, YAML und TOML.

## Coderegeln

- Code unter `src/fastapi_fastkit/` (außerhalb der Templates) liest und schreibt Textdateien über `src/fastapi_fastkit/utils/textio.py`. Dieses Modul setzt UTF-8 und behält die Zeilenenden ausdrücklich bei oder setzt sie ausdrücklich.
- Jeder Aufruf von `subprocess` übergibt `encoding="utf-8", errors="replace"`.
- Unterschiede zwischen Plattformen (Windows-Pfade virtueller Umgebungen, ausführbare Dateien, Kodierung der Konsole, Löschen von Dateien) laufen über `src/fastapi_fastkit/utils/platform.py`.
- Die Tests müssen unter Windows bestehen: kein fest eingetragenes `/tmp`, keine erwarteten Pfade, die mit `/` zusammengesetzt sind, und für Tests mit `chmod` ein Skip, der sie auf POSIX beschränkt. Um einen Windows-Zweig zu testen, patchst du die Prüfung in `src/fastapi_fastkit/utils/platform.py`; patche niemals `os.name`.
- Behalte die Zeilenenden jeder Datei bei.
- Neuer Code kommt mit Tests, die sein Verhalten prüfen.

### Optionen und erzeugter Code

Die Optionen, die `fastkit init` anbietet, ihre Pakete und die Regeln zwischen ihnen stammen aus `src/fastapi_fastkit/catalog/catalog.toml`.

Eine neue Option gehört dort in ihre Feature-Gruppe und in die passende Optionsliste in `src/fastapi_fastkit/core/settings.py`; `tests/test_catalog/test_agreement.py` schlägt fehl, wenn die beiden nicht übereinstimmen.

Die Dateien, die Features zu einem Projekt hinzufügen, sind Jinja2-Templates unter `src/fastapi_fastkit/fragments/`, niemals in Python zusammengesetzte Strings. `src/fastapi_fastkit/fragments/README.md` beschreibt den Aufbau und die Schritte, mit denen du ein Feature hinzufügst. Jedes Fragment endet mit einem Zeilenumbruch.

## Dokumentation

Die Website wird mit MkDocs und Material gebaut. Installiere die Abhängigkeiten der Dokumentation mit `pdm install -G docs` oder `pip install -r requirements-docs.txt` und baue die Website dann so, wie es die CI tut:

```console
$ mkdocs build --strict -d site
```

`make serve-docs` stellt die Website unter `http://127.0.0.1:8000/` bereit, während du die Seiten bearbeitest; `make build-docs` baut ohne `--strict`.

Die englischen Seiten liegen in `docs/en/`; um die anderen Sprachen geht es im [Übersetzungsleitfaden](translation-guide.md).

### Generierte Blöcke

Referenztabellen und Hilfetexte stehen in der Seite zwischen zwei Kommentarzeilen und werden aus dem Katalog und dem CLI erzeugt:

```markdown
<!-- fastkit:generated cli init -->
...
<!-- /fastkit:generated -->
```

Bearbeite niemals den Inhalt eines Blocks.

Nachdem du den Katalog, den Hilfetext eines Befehls oder die doctor-Prüfungen geändert hast, oder nachdem du einen Block hinzugefügt hast (die zwei Kommentarzeilen ohne etwas dazwischen), führst du das Skript aus:

```console
$ python scripts/docs_blocks.py
$ python scripts/docs_blocks.py --check
```

Der erste Befehl schreibt jeden veralteten Block neu; `--check` listet die veralteten Blöcke auf und endet mit Exit-Status 1. `--lang ko` beschränkt beide Befehle auf eine Sprache.

`tests/test_docs` schlägt fehl, solange ein Block veraltet ist.

### Regeln für die Seiten

`tests/test_docs` prüft auch die englischen Seiten:

- Jede Seite unter `docs/en/` steht in der `nav` von `mkdocs.yml`, und jeder Eintrag der `nav` existiert.
- Links auf die FastAPI-Dokumentation verwenden die Adressen der Katalogkonzepte (die generierten `concepts`-Blöcke) oder eine Adresse, die in `tests/test_docs/test_site_structure.py` aufgeführt ist.
- Keine Nummern von Pull Requests oder Issues.
- Ein Absatz Fließtext hat höchstens 50 Wörter; teile einen längeren Absatz oder mache eine Liste daraus.
- In jeder Sprache hat jede Hinweisbox einen Titel in Anführungszeichen (`!!! note "Title"`), und eine Seite hat höchstens vier Hinweisboxen.

Setze in ```` ```console ````-Blöcken `$ ` vor jeden Befehl und beginne nie eine Zeile mit `# `: Der Kopierbutton kopiert eine solche Zeile als Befehl. Schreibe Kommentare stattdessen hinter den Befehl.

### Wenn du eine Seite verschiebst oder löschst

Trage den alten Pfad in `REDIRECTS` in `scripts/mkdocs_hooks/redirects.py` ein, mit der neuen Adresse als Wert. Nach jedem Build schreibt der Hook in jeder Sprache unter der alten Adresse eine Seite, die die Leser zur neuen Adresse weiterleitet.

`tests/test_docs/test_redirects.py` prüft, dass kein alter Pfad mehr als Seite existiert und dass jedes Ziel existiert.

### Seite des Web-Generators

Die Seite `docs/en/start/web-generator.md` führt fastkit mit Pyodide im Browser aus. Sie lädt Dateien, die `scripts/web_generator/build_assets.py` aus dem Wheel von fastkit baut. Baue diese Dateien also, bevor du dir die Seite in der Vorschau ansiehst.

!!! note "Node.js und eine virtuelle Umgebung"
    Für den Vergleich weiter unten brauchst du Node.js (die CI verwendet 22) und eine virtuelle Umgebung, in die du fastkit neu installieren kannst, denn das Wheel ersetzt eine Editable-Installation.

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

Öffne dann `/start/web-generator/` auf dem lokalen Server.

Der erste Build lädt Pyodide nach `.cache/web-generator` herunter und prüft jede Datei gegen die festgelegten Prüfsummen (`--no-cache` umgeht den Cache). `docs/en/assets/fastkit-generator/` und `.cache/web-generator/` werden von git ignoriert und nie committet.

Ohne die Assets zeigt die Seite eine Meldung, dass die Dateien des Generators nicht gebaut sind.

Um zu prüfen, dass die Seite dieselben Projekte erzeugt wie die Kommandozeile, schickst du jeden Fall der Fixture-Datei durch den Generator der Seite in Node und durch den Befehl `fastkit` des installierten Wheels:

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

Mit `--only 01-hello,03-layered` führst du nur einige Fälle aus (verwende die IDs aus der Fixture), und mit `--keep DIR` behältst du beide Ausgaben.

Um ein Zip, das du von der Seite heruntergeladen hast, mit dem daneben angezeigten Befehl zu vergleichen, verwendest du `compare_with_cli.py --zip demo.zip -- init --project-name demo ...`.

Um eine gebaute Website zu prüfen, führst du `mkdocs build --strict -d site` und danach `python scripts/web_generator/check_site.py site` aus.

Die Strings der Seite liegen für jede Sprache in `docs/js/web-generator-strings/<lang>.json`, und die Texte zu Stufen und Features stammen aus den Katalog-Overlays in `src/fastapi_fastkit/catalog/i18n/`. `tests/test_docs` prüft, dass jede Sprache dieselben Schlüssel und Platzhalter hat.

In der CI läuft der Workflow „Web generator“ bei Pushes auf `main` und bei Pull Requests, die mindestens eines der folgenden Elemente ändern:

- `src/`, `docs/`, `README.md` oder `CHANGELOG.md`;
- die Skripte für Dokumentation und Web-Generator;
- `pyproject.toml` oder `mkdocs.yml`.

Der Workflow:

- baut das Wheel und die Assets;
- vergleicht jeden Fall mit der Kommandozeile;
- baut die Dokumentationswebsite im Strict-Modus;
- prüft die Seite in allen sieben Sprachen.

Das Deployment der Dokumentation wiederholt den Build und den Vergleich, bevor es mit `mkdocs gh-deploy --strict` veröffentlicht.

## Pull Requests

Beginne den Titel des Pull Requests mit einem Tag aus `CONTRIBUTING.md`: `[FEAT]`, `[FIX]`, `[DOCS]`, `[STYLE]`, `[TEST]`, `[REFACTOR]` oder `[CHORE]`, zum Beispiel `[FIX] Fix virtual environment activation in Windows`.

Führe vor dem Push `make dev-check` aus.

Ein Pull Request, der ein Template ändert, führt außerdem die Template-Inspektion aus, die im [Template-Leitfaden](template-creation-guide.md#checks) beschrieben ist.

## Releases

1. Setze `__version__` in `src/fastapi_fastkit/__init__.py`; die Paketversion wird von dort gelesen.
2. Trage das Release in `CHANGELOG.md` unter einer Überschrift `## vX.Y.Z` ein. Jeder Eintrag besteht aus ein oder zwei Sätzen, ohne Nummern von Pull Requests und ohne Namen interner Funktionen.
3. Veröffentliche ein GitHub-Release. Der Workflow „Distribute“ schreibt dann den Release-Tag in `src/fastapi_fastkit/__init__.py`, baut das Paket mit PDM und veröffentlicht es auf PyPI.
