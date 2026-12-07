# Features anpassen

Auf jeder Stufe nach `hello` kann fastkit dem Projekt Features hinzufügen:

- Authentifizierung
- Hintergrundtasks
- Caching
- Monitoring
- Logging
- Tests
- Migrationen
- Hilfsmittel
- Entwicklerwerkzeuge
- Deployment-Dateien

Jedes Feature bringt seinen Code, seine Einstellungen und seine Tests mit. Du wählst sie im geführten Dialog oder mit `--feature`-Optionen aus.

## Der Anpassungsschritt

Nach der Stufe und der Datenbank fragt `fastkit init` `Customise features?`. Wenn du mit `y` antwortest, stellt es eine Frage pro Feature-Gruppe und fragt danach nach dem Paketmanager und den Projektdetails. Drücke Enter, um die Vorgabe in eckigen Klammern zu übernehmen.

Die folgende Sitzung wählt:

- die Stufe `layered`
- SQLite
- JWT-Authentifizierung
- Alembic-Migrationen
- ruff

`--dry-run` zeigt das Ergebnis an, ohne etwas zu schreiben.

![Terminal mit fastkit init --no-venv --dry-run: die Tabelle „Authentication Options“ mit gewählter Option 1 (JWT) und die Zusammenfassung „Project summary“ mit ihrer Zeile „Features“](../img/2.0/customise-features-dialogue.svg)

```console
$ fastkit init --no-venv --dry-run

⚡ Create a FastAPI project

Project name: shop
...
Select a level [1]: 3
...
Select database [6]: 5

Customise features? [y/N]: y

🔐 Authentication Selection
Choose your authentication strategy

                             Authentication Options
┏━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option ┃ Name          ┃ Description                                         ┃
┡━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1      │ JWT           │ OAuth2 password flow with JWT (recommended for      │
│        │               │ APIs)                                               │
│ 2      │ OAuth2        │ OAuth2 with authlib                                 │
│ 3      │ FastAPI-Users │ Complete user management (JWT; SQL databases only)  │
│ 4      │ Session-based │ Traditional session-based authentication            │
│ 5      │ None          │ No authentication                                   │
└────────┴───────────────┴─────────────────────────────────────────────────────┘

Select authentication method [5]: 1
...
Select migration tool [2]: 1
...
Your choice (or press Enter to skip): 1
...
Create the project in a new folder 'shop'? [Y/n]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
```

Coverage ist die vorgegebene Antwort auf die Frage nach den Tests. Daher gehört Coverage zu jeder Feature-Auswahl, solange du keine andere Testoption wählst.

Auf der Stufe `hello` lautet die Frage stattdessen `Customise package manager and project details?`, weil `hello` keine Features annimmt.

## Dasselbe mit Optionen

Für jede Antwort gibt es eine Option. `--feature AXIS=VALUE` wählt ein Feature aus und kann mehrfach angegeben werden. Bei einer Gruppe, die mehrere Werte annimmt, trennst du die Werte durch Kommas (`--feature tooling=ruff,pre-commit`).

Wenn die Optionen alle Fragen beantworten, bittet `init` nur noch um eine Bestätigung.

Der folgende Befehl trifft dieselbe Auswahl wie die Sitzung oben. Mit `--dry-run` listet er außerdem die Dateien und Pakete auf, die er hinzufügen würde, hier das Paket für die Authentifizierung, und schreibt nichts:

```console
$ fastkit init --level layered --name shop --database SQLite --feature authentication=JWT --feature migrations=Alembic --feature tooling=ruff --dry-run
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
│   ├── auth/
...
Packages that would be installed (via uv):
...
├── pyjwt[crypto]
...
├── sqlalchemy[asyncio]
└── uvicorn[standard]>=0.52.4
╭───────────────────── Info ──────────────────────╮
│ ℹ Dry run complete — no files were written.     │
╰─────────────────────────────────────────────────╯
```

Die Seite [Stufen und Features](../reference/levels-and-features.md#features) listet die Namen der Feature-Gruppen und ihre Werte auf.

`--extra-package` fügt ein eigenes Paket hinzu und kann mehrfach angegeben werden. `--package-manager` wählt pip, uv, pdm oder poetry. Ohne diese Option verwendet fastkit uv, wenn es installiert ist, und sonst pip.

`-y` übernimmt die Vorgabe jeder Frage, die die Optionen offenlassen:

```console
$ fastkit init --level layered --name shop --database None --feature deployment=docker-compose --extra-package httpx --package-manager pdm --dry-run -y
...
│ Features        │ Testing: Coverage; Deployment: Docker, docker-compose      │
│ Extra packages  │ httpx                                                      │
...
│ Package manager │ pdm                                                        │
...
```

## Regeln zwischen Features

Manche Features hängen von anderen ab:

<!-- fastkit:generated rules -->

- Die Auswahl von `FastAPI-Users` unter „Authentifizierung“ erfordert `PostgreSQL`, `MySQL` oder `SQLite` unter „Datenbank“.
- Die Auswahl von `docker-compose` unter „Deployment“ wählt auch `Docker` unter „Deployment“ aus.
- Die Auswahl von `PostgreSQL` oder `MySQL` unter „Datenbank“ fügt `aiosqlite` (für die Entwicklung) hinzu.
- Bei `Redis` unter „Caching“ und `Celery` oder `Dramatiq` unter „Hintergrundtasks“: Redis wird sowohl für das Caching als auch für die Task-Warteschlange verwendet (gemeinsame Abhängigkeit).

<!-- /fastkit:generated -->

fastkit prüft die Regeln, bevor es etwas schreibt. Eine Kombination, die gegen eine Regel verstößt, lehnt fastkit mit Exit-Status 1 ab:

```console
$ fastkit init --level layered --name shop --database MongoDB --feature authentication=FastAPI-Users --dry-run
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Authentication 'FastAPI-Users' needs a SQL database (PostgreSQL,      │
│ MySQL, SQLite), but database 'MongoDB' is selected. Choose one of those  │
│ databases, or the 'JWT' option, which works with every database.         │
╰──────────────────────────────────────────────────────────────────────────╯
```

## Die Features auflisten

`fastkit list-features` gibt für jede Feature-Gruppe eine Tabelle mit den Paketen aus, die jede Option installiert, einschließlich der Extras (`pyjwt[crypto]`). Am Ende nennt der Befehl die Features, die jedes Projekt bereits mitbringt:

![Terminal mit fastkit list-features: das Panel „Feature Catalog“ und die Tabellen für Datenbank und Authentifizierung mit ihren Paketen](../img/2.0/customise-features-list.svg)

```console
$ fastkit list-features
...
         Container deployment files
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option         ┃ Packages                 ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Docker         │ (No additional packages) │
│ docker-compose │ (No additional packages) │
└────────────────┴──────────────────────────┘

Built into every project: CORS, Pagination.
```

Jedes ausgewählte Feature erhält in der erzeugten `README.md` einen Abschnitt, der seine Dateien und Einstellungen nennt und auf die FastAPI-Dokumentation verweist.
