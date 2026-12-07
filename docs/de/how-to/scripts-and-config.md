# Projekte aus Skripten und Konfigurationsdateien erstellen

`fastkit init` läuft ohne Rückfragen, wenn kein Terminal vorhanden ist, etwa in einem Skript oder einem CI-Job. Außerdem kann es die Entscheidungen für ein Projekt in einer Datei speichern und aus dieser Datei dasselbe Projekt erneut erstellen.

## Ohne Terminal

Ohne Terminal fragt `init` nichts. Es braucht aber einen Projektnamen und startet ohne ihn nicht:

```console
$ fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

Gib `--project-name` und die Optionen an, die du brauchst; für jede andere Entscheidung gilt die Vorgabe. Antworten, die du per Pipe an die Standardeingabe übergibst, liest `init` nicht.

In einem Terminal bewirkt `-y` dasselbe: Es übernimmt die Vorgabe jeder Frage, die die Optionen offenlassen, und erstellt das Projekt ohne Rückfrage.

## Eine Konfiguration speichern

`--save-config PATH` schreibt die Entscheidungen eines Durchlaufs in eine Datei. Das funktioniert bei jedem Aufruf von `init`, nur nicht zusammen mit `--dry-run`:

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT --no-venv --save-config shop.toml
...
╭──────────────────── Success ─────────────────────╮
│ ✨ Saved project configuration to 'shop.toml'    │
╰──────────────────────────────────────────────────╯
...
$ cat shop.toml
async_tasks = "None"
authentication = "JWT"
author = ""
author_email = ""
caching = "None"
custom_packages = []
database = "SQLite"
deployment = []
description = ""
level = "domain"
logging = "None"
migrations = "None"
monitoring = "None"
package_manager = "uv"
project_name = "shop"
testing = "Coverage"
tooling = []
utilities = []
```

Das Dateiformat richtet sich nach der Dateiendung: `.json` und `.toml` funktionieren immer, `.yaml` nur, wenn PyYAML installiert ist. `project_name` ist der einzige Pflichtschlüssel. Eine Datei nennt entweder ein `level` oder ein `template`.

## Ein Projekt aus einer Konfiguration erstellen

`--config PATH` erstellt das Projekt aus der Datei, ohne etwas zu fragen. `--project-name`, `--author`, `--author-email` und `--description` überschreiben die Werte aus der Datei:

```console
$ fastkit init --config shop.toml --project-name shop2 --no-venv
╭─────────────────────── Info ────────────────────────╮
│ ℹ Loaded project configuration from 'shop.toml'     │
╰─────────────────────────────────────────────────────╯

...
│ Project name    │ shop2                                                      │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage                     │
...
```

## Die Projektversion festlegen

Eine Konfiguration kann `version` setzen, also eine Version nach PEP 440 wie `1.2.0` (in YAML in Anführungszeichen). Das erzeugte Projekt beginnt dann mit dieser Version statt mit `0.1.0`.

Die folgende `release.toml` entspricht `shop.toml` mit der zusätzlichen Zeile `version = "1.2.0"`:

```console
$ fastkit init --config release.toml --project-name shop3 --no-venv
...
$ head -4 shop3/pyproject.toml
[project]
name = "shop3"
version = "1.2.0"
description = "[FastAPI-fastkit templated]"
```

Einen ungültigen Wert meldet fastkit (`Config key 'version' must be a PEP 440 version such as 1.0.0, got 'one'`) und schreibt nichts.

## Von fastkit 1.x gespeicherte Konfigurationen {#configurations-saved-by-fastkit-1x}

Dateien, die fastkit 1.x geschrieben hat, funktionieren weiterhin. Das Preset `minimal` (oder gar kein Preset) erstellt ein `fastapi-single-module`-Projekt, und die Hilfsmittel CORS und Pagination, die inzwischen in jedem Projekt enthalten sind, werden akzeptiert.

So sieht das für eine 1.x-Datei `old.json` mit `"architecture_preset": "minimal"` und `"utilities": ["CORS", "Pagination"]` aus:

```console
$ fastkit init --config old.json --no-venv --dry-run
...
│ Template        │ fastapi-single-module                                      │
│ Database        │ None                                                       │
│ Features        │ Utilities: CORS, Pagination                                │
...
```

## Beispiel: ein CI-Job

Der folgende Job ist ein Beispiel und keine Datei, die fastkit mitliefert. Er erstellt ein Projekt aus einer Konfiguration, die im Repository committet ist, und führt die Tests des Projekts aus:

```yaml
name: generate
on: workflow_dispatch
jobs:
  generate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv tool install fastapi-fastkit
      - run: fastkit init --config shop.toml --no-venv
      - run: cd shop && uv sync && uv run pytest
```
