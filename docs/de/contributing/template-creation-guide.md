# Template-Leitfaden

Diese Seite zeigt:

- wie ein mitgeliefertes Template aufgebaut ist;
- wie es im Katalog registriert wird;
- welche Konventionen jedes Template einhält;
- welche Prüfungen für Templates laufen.

Richte zuerst das Repository ein, wie unter [Entwicklungsumgebung einrichten](development-setup.md) beschrieben.

## Aufbau eines Templates

Jedes Template ist ein Ordner unter `src/fastapi_fastkit/fastapi_project_template/`, der nach der Template-ID benannt ist (`fastapi-<purpose>`, zum Beispiel `fastapi-auth-jwt`).

`modules/` im selben Ordner ist kein Template: Dort liegen die Dateien, die `fastkit addroute` schreibt.

Dateien, die auf `-tpl` enden, verlieren dieses Suffix, wenn fastkit das Template kopiert: Aus `src/main.py-tpl` wird `src/main.py`, aus `.env.example-tpl` wird `.env.example`.

Jede Python-Datei muss auf `.py-tpl` enden; die Inspektion schlägt bei einer `.py`-Datei ohne das Suffix `-tpl` fehl.

Beim Erzeugen werden in den kopierten Dateien vier Platzhalter ersetzt:

- `<project_name>`;
- `<author>`;
- `<author_email>`;
- `<description>`.

Ein Template braucht mindestens:

- `README.md-tpl` und eine `main.py-tpl`, die die `FastAPI`-Anwendung erstellt, auf der obersten Ebene des Templates, in `src/` oder in `src/app/`.
- `pyproject.toml-tpl` mit `fastapi` in `[project].dependencies`.
- Einen Ordner `tests/` mit mindestens einem Modul `test_*.py-tpl`.

Die meisten Templates liefern außerdem die folgenden Dateien mit; kopiere sie aus `fastapi-default` und passe sie an:

```text
fastapi-default/
├── .env.example-tpl
├── .gitattributes-tpl
├── .gitignore-tpl
├── README.md-tpl
├── pyproject.toml-tpl
├── requirements-dev.txt-tpl
├── requirements.txt-tpl
├── scripts/
├── src/
│   ├── api/
│   ├── core/
│   ├── crud/
│   ├── main.py-tpl
│   ├── mocks/
│   └── schemas/
└── tests/
```

`template-config.yml-tpl` ist optional und wird nur von der Inspektion gelesen. Zum Beispiel führt `requires_docker: true` die Tests des Templates in seinem Docker-Compose-Stack aus, und `app_module` nennt die Anwendung für den Smoke-Test. Die Datei wird nie in ein erzeugtes Projekt kopiert.

## Das Template im Katalog registrieren

Füge `src/fastapi_fastkit/catalog/catalog.toml` einen Eintrag `[[templates]]` hinzu. Die Reihenfolge der Einträge ist die Reihenfolge von `fastkit list-templates`.

```toml title="src/fastapi_fastkit/catalog/catalog.toml"
[[templates]]
id = "fastapi-auth-jwt"
kind = "example"
description = "FastAPI JWT Authentication"
read_first = "Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`."
addroute = false
```

| Schlüssel | Bedeutung |
| --- | --- |
| `id` | Der Ordnername. Die Einträge und die Ordner müssen genau übereinstimmen. |
| `kind` | `level` (über eine Stufe erreichbar), `example` (mit `fastkit init --template` erreichbar) oder `internal` (mitgeliefert, aber nicht angeboten). Ein neues Beispielprojekt verwendet `example`. |
| `description` | Die erste Überschrift von `README.md-tpl` ohne das `# `. |
| `read_first` | Der Schritt „Zuerst lesen“ in der Liste „Next steps“; Pflicht für `level` und `example`. Jeder Pfad in Backticks muss im Template existieren. |
| `extend` | Optionaler Text für den Schritt „Erweitern“. |
| `concepts` | IDs der `[[concepts]]`-Einträge, deren Kommentare das Template enthält; lass den Schlüssel weg, wenn es keine gibt. |
| `addroute` | `false`, wenn die Liste „Next steps“ `fastkit addroute` nicht vorschlagen darf; der Defaultwert ist `true`. |

Der Katalog-Loader weist unbekannte Schlüssel und unbekannte Konzept-IDs zurück. `tests/test_catalog/test_agreement.py` schlägt fehl, wenn ein Eintrag nicht zu seinem Ordner oder zur Überschrift seiner README passt.

Füge `description`, `read_first` und `extend` außerdem übersetzt in jedes Overlay `src/fastapi_fastkit/catalog/i18n/<lang>.toml` ein; die Overlay-Tests schlagen fehl, bis jede Sprache diese Texte hat (siehe den [Übersetzungsleitfaden](translation-guide.md#catalog-overlays)).

## Konventionen

### HTTP-API

Templates mit fachlichen Routen folgen der API, die unter [Erzeugte Projekte](../reference/generated-projects.md#http-api) beschrieben ist:

- Routen unter `settings.API_V1_PREFIX`;
- `GET /health` auf der Wurzelebene, das `{"status": "ok"}` zurückgibt;
- Listen mit `limit` und `offset`, die `Page[XRead]` zurückgeben;
- 201 mit `Location`;
- 204 beim Löschen;
- `PUT` zum Ersetzen und `PATCH` zum Aktualisieren;
- 404 `{"detail": "<Resource> not found"}`;
- die Schemanamen `XCreate`, `XUpdate` und `XRead`.

Ein Router trägt nur das Präfix seiner Ressource (`APIRouter(prefix="/items", tags=["items"])`).

`core/pagination.py-tpl` und `core/responses.py-tpl` müssen, wo ein Template sie mitliefert, mit den Dateien in `fastapi_project_template/modules/core/` identisch sein; ein Test des Repositorys vergleicht jede Kopie.

### Einstellungen und Secrets

- Ein einziges Einstellungsmodul auf Basis von pydantic-settings liest die Umgebung und `.env`. Übernimm die Prüfungen von `SECRET_KEY` und die Liste öffentlicher Beispielschlüssel aus `fastapi-default/src/core/config.py-tpl`: Mit `ENVIRONMENT=staging` oder `production` verweigert die Anwendung den Start, wenn `SECRET_KEY` fehlt, öffentlich bekannt oder zu kurz (unter 32 Byte) ist.
- Liefere `.env.example-tpl` mit Platzhalterwerten mit, niemals eine `.env-tpl`. fastkit erstellt daraus `.env` mit einem eindeutigen `SECRET_KEY`.
- `.gitignore-tpl` ignoriert `.env` und `.env.*` und nimmt `!.env.example` wieder auf.
- `.gitattributes-tpl` legt LF für Shell-Skripte, Docker-Dateien, `Makefile` und env-Dateien fest.
- CORS-Origins kommen nur aus `BACKEND_CORS_ORIGINS`, und `*` schaltet die Credentials ab.

### Abhängigkeiten und Werkzeuge

- Ziel ist überall Python 3.12: `requires-python = ">=3.12"`, für black `target-version = ["py312"]`, für mypy `python_version = "3.12"` und `python:3.12-slim` als Basis-Image für Docker. Die Inspektion prüft die ersten drei.
- Laufzeitpakete gehören in `[project].dependencies` und `requirements.txt-tpl`; Test- und Lint-Werkzeuge gehören in die Abhängigkeitsgruppe `dev` und in `requirements-dev.txt-tpl`, die mit `-r requirements.txt` beginnt. Ein `Dockerfile-tpl` installiert nur `requirements.txt`. Die Inspektion schlägt fehl, wenn ein Paket aus `[project].dependencies` in `requirements.txt-tpl` fehlt.
- Führe `FastAPI-fastkit` nie als Abhängigkeit des erzeugten Projekts auf.
- Behalte die Tabelle `[tool.fastapi-fastkit]` mit `managed = true` und das Präfix `[FastAPI-fastkit templated]` in `description` bei; den Rest des Blocks füllt fastkit beim Erzeugen aus.
- Lege jede Werkzeugeinstellung in `pyproject.toml-tpl` ab (`[tool.pytest.ini_options]`, `[tool.coverage.*]`, `[tool.black]`, `[tool.isort]`, `[tool.mypy]`, `[tool.ruff]`); kein Template liefert eine `setup.cfg-tpl` oder `pytest.ini-tpl` mit.
- Jedes Template außer `fastapi-hello` liefert denselben `[tool.ruff]`-Block mit, den `fastkit init --feature tooling=ruff` schreibt, und erzeugte Projekte müssen black, isort, `ruff check` und `ruff format --check` bestehen.
- Die Stufen-Templates nach `fastapi-hello` führen außerdem pytest-cov, black, isort, mypy und ruff in ihrer Gruppe `dev` auf und enthalten die Einstellungen für die Testabdeckung, sodass `pytest --cov` in jedem Projekt funktioniert, das aus ihnen erzeugt wird.

### Kommentarzeilen und README-Markierung

- `main.py-tpl` und das Modul, das die Router der Ressourcen sammelt, behalten die Kommentarzeilen `# fastkit:imports` und `# fastkit:routes`: `fastkit init` und `fastkit addroute` fügen dort Code ein.
- `README.md-tpl` enthält genau eine Zeile `<!-- fastkit:next-steps -->`, nach der Einleitung und vor der nächsten Überschrift `##`, mit einer Leerzeile davor und danach. Beim Erzeugen wird sie durch die Liste „Next steps“ ersetzt.

### Konzeptkommentare

Ein Konzeptkommentar erklärt ein Konstrukt von FastAPI an der Stelle, an der es im Template zum ersten Mal vorkommt, in zwei Zeilen direkt über dem Code:

```python title="fastapi-default/src/main.py-tpl"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

- Die erste Zeile ist ein einziger Satz und nennt fastkit nicht; die zweite Zeile enthält nur die URL, und diese muss die URL eines `[[concepts]]`-Eintrags im Katalog sein. Beide Zeilen passen in 88 Spalten.
- Ein Template verlinkt jedes Konzept höchstens einmal. Die IDs der Kommentare eines `level`-Templates müssen genau seiner `concepts`-Liste im Katalog entsprechen; die IDs der Kommentare eines `example`-Templates müssen in seiner Liste stehen.
- Der Block steht direkt über dem Code: nicht innerhalb eines Import-Blocks und nicht zwischen einem Dekorator und seiner Funktion.
- Die Dateien unter `modules/` enthalten keine Konzeptkommentare.

`tests/test_templates/test_concept_comments.py` prüft jede Regel dieses Abschnitts.

## Prüfungen {#checks}

### Ein Template lokal inspizieren

`scripts/inspect-templates.py` erzeugt aus dem Template ein echtes Projekt (ohne virtuelle Umgebung), führt eine Reihe von Prüfungen daran aus und bricht beim ersten Fehlschlag ab:

| Schritt | Was er prüft |
| --- | --- |
| File structure | `tests/`, `README.md-tpl` und `pyproject.toml-tpl` existieren. |
| File extensions | Keine `.py`-Datei ohne `-tpl`. |
| Test suite presence | Mindestens ein `test_*.py-tpl` unter `tests/`. |
| Junk files | Kein `.DS_Store`, `__pycache__`, `.venv`, `.pyc` und Ähnliches. |
| Dependencies | `fastapi` ist deklariert. |
| Configuration consistency | Die Festlegungen auf Python 3.12, kein Paket aus `[project].dependencies`, das in `requirements.txt-tpl` fehlt, keine Abhängigkeit von `FastAPI-fastkit`. |
| FastAPI implementation | Das erzeugte Projekt hat eine `main.py` auf der obersten Ebene, in `src/` oder in `src/app/`, und diese erstellt eine Anwendung `FastAPI(...)`. |
| Placeholder substitution | Im erzeugten Projekt ist kein `<placeholder>` übrig. |
| Compile check | Jede Python-Datei lässt sich kompilieren. |
| Template tests | Erstellt eine virtuelle Umgebung, installiert die Abhängigkeiten und führt `scripts/test.sh` aus, oder `pytest tests/ -v`, wenn es dieses Skript nicht gibt. |
| Type check | `mypy .` im erzeugten Projekt, einschließlich der Tests, mit den mypy-Einstellungen des Templates (nur mit `--mypy`). |
| Smoke test | Startet die Anwendung mit uvicorn; `/docs` muss mit 200 antworten und `/health`, sofern vorhanden, ebenfalls mit 200. |
| Dependency freshness | Warnt vor gepinnten Versionen, die hinter dem neuesten Release auf PyPI zurückliegen (mit `--offline` übersprungen). |

```console
$ python scripts/inspect-templates.py --help
usage: inspect-templates.py [-h] [--templates TEMPLATES] [--output OUTPUT]
                            [--verbose] [--offline] [--no-smoke] [--mypy]

Inspect FastAPI templates locally

options:
  -h, --help            show this help message and exit
  --templates TEMPLATES
                        Specific templates to inspect (comma-separated, leave
                        empty for all)
  --output OUTPUT       Output JSON file for results
  --verbose             Enable verbose output
  --offline             Skip every network lookup (dependency freshness
                        reporting)
  --no-smoke            Skip booting the generated project with uvicorn
  --mypy                Type check the generated project with mypy (slow)
```

Die Template-Tests brauchen uv im `PATH`. Ohne `--output` landen die Ergebnisse in `template_inspection_results.json`.

Ein Lauf für ein einzelnes Template:

```console
$ python scripts/inspect-templates.py --templates fastapi-hello --offline --output results.json
📋 Found 1 templates to inspect: fastapi-hello
============================================================
🔍 Inspecting template: fastapi-hello
...
✅ fastapi-hello: PASSED
----------------------------------------
============================================================
📊 INSPECTION SUMMARY
   Total templates: 1
   ✅ Passed: 1
   ❌ Failed: 0
🎉 All templates passed inspection!
📄 Results saved to: results.json
```

Mit `make`:

- `make inspect-templates` inspiziert jedes Template.
- `make inspect-templates-verbose` fügt `--verbose` hinzu.
- `make inspect-template TEMPLATES="fastapi-default,fastapi-hello"` inspiziert die Templates, die du nennst.

Solange du an einer Änderung arbeitest, überspringt `--offline --no-smoke` das Netzwerk und den langsamsten Schritt.

!!! note "--mypy ist strenger als die Prüfungen der Projekte selbst"
    `--mypy` ist strenger als das, was die erzeugten Projekte selbst ausführen: Deren `scripts/lint.sh` prüft nur `mypy src`, während `--mypy` auch die Typen der Tests prüft. `fastapi-domain-starter` besteht jeden anderen Schritt, scheitert aber an `--mypy`, weil seine Tests keine Typannotationen haben.

### Tests des Repositorys

`pytest` deckt auch die Templates ab. Die Tests in `tests/test_templates/`:

- erzeugen aus jedem Template ein Projekt;
- führen die Linter auf erzeugten Projekten aus;
- vergleichen die Requirements-Dateien mit `pyproject.toml-tpl`;
- prüfen die Konzeptkommentare und die README-Markierung.

Einen neuen Template-Ordner erfassen die meisten dieser Tests von selbst; `tests/test_templates/test_template_requirements_split.py` führt jedes Template namentlich auf, trage deines also dort ein.

### In der CI

- Der Workflow „Template PR Inspection“ führt `scripts/inspect-changed-templates.py --offline` bei jedem Pull Request aus, der eine Datei unter `src/fastapi_fastkit/fastapi_project_template/` ändert, und kommentiert das Ergebnis im Pull Request.
- Der Workflow „Weekly Template Inspection“ inspiziert jedes Template mittwochs um 00:00 UTC, einschließlich der Prüfung auf veraltete Abhängigkeiten, und eröffnet ein Issue, wenn ein Template fehlschlägt. Er lässt sich auch von Hand für ausgewählte Templates starten.
