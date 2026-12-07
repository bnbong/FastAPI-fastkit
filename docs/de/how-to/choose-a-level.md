# Eine Stufe oder ein Beispiel wählen

`fastkit init` erstellt ein Projekt auf einer von fünf Stufen, von einer einzelnen `main.py` bis zu einem Produktionsaufbau. `fastkit init --template` kopiert stattdessen eines von fünf Beispielprojekten. Diese Seite hilft dir bei der Wahl.

## Nach Bedarf wählen

| Du möchtest | Befehl |
|---|---|
| FastAPI anhand einer einzigen Datei lernen | `fastkit init` (Stufe `hello`, die Vorgabe) |
| Einen kleinen Dienst oder einen Prototyp mit Einstellungen schreiben | `fastkit init --level single-file` |
| Den Code nach Schichten aufteilen: Routen, CRUD, Schemas | `fastkit init --level layered` |
| Eine API Fachbereich für Fachbereich ausbauen | `fastkit init --level domain` |
| Mit Datenbank, Benutzerkonten, CI und Docker deployen | `fastkit init --level production` |
| Eine einheitliche Response-Hülle für jede Response sehen, auch für Fehler | `fastkit init --template fastapi-custom-response` |
| Mit echten Benutzerkonten beginnen: Access- und Refresh-Tokens | `fastkit init --template fastapi-auth-jwt` |
| Auf SQLModel und Alembic aufbauen | `fastkit init --template fastapi-sqlmodel` |
| Deine API für KI-Clients als MCP-Tools bereitstellen | `fastkit init --template fastapi-mcp` |
| Eine Chat-Antwort von Claude mit einer Tool-Call-Schleife streamen | `fastkit init --template fastapi-llm-agent` |

Die Stufen im Detail:

<!-- fastkit:generated levels -->

| Stufe | Beschreibung | Template | Frage nach der Datenbank | Zuerst lesen |
| --- | --- | --- | --- | --- |
| `hello` | Eine einzige main.py mit 3 Endpunkten und Daten im Arbeitsspeicher, dazu Tests. | `fastapi-hello` | Nein | Lies `main.py` von oben nach unten: Jeder Kommentar verlinkt die Seite des FastAPI-Tutorials, die diesen Code erklärt. |
| `single-file` | Die ganze Anwendung samt Einstellungen in einem Modul, dazu Tests. | `fastapi-single-module` (Preset `single-module`) | Ja (Defaultwert: None) | Lies `src/main.py`: Die Einstellungen, die Anwendung und ihre Routen stehen in einem Modul. |
| `layered` | Getrennte Schichten: Routen, CRUD, Schemas, Kernkonfiguration. | `fastapi-default` (Preset `classic-layered`) | Ja (Defaultwert: None) | Lies `src/main.py`, danach `src/api/routes/items.py`, `src/crud/items.py` und `src/schemas/items.py`. |
| `domain` | Ein Paket pro Domäne, mit Router, Service und Repository. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: None) | Lies `src/app/main.py`, danach in `src/app/domains/items/` die Dateien `router.py`, `service.py` und `repository.py`. |
| `production` | Die Stufe „Domänen“ mit PostgreSQL, Alembic, JWT, CI und Docker. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: PostgreSQL) | Lies `src/app/main.py`, danach `src/app/domains/items/`; die README.md beschreibt jedes ausgewählte Feature. |

<!-- /fastkit:generated -->

Die Seite [Mit einem Beispielprojekt starten](example-projects.md) beschreibt die fünf Beispiele.

## Stufen oder `--template`

Eine Stufe besteht aus einem Ausgangs-Template und den Entscheidungen, die du darauf aufbauend triffst: einer Datenbank auf jeder Stufe nach `hello` und den Features des Anpassungsschritts ([Features anpassen](customise-features.md)). Für jede dieser Entscheidungen schreibt fastkit den passenden Code in das Projekt.

`--template` kopiert ein Template unverändert und nimmt keine Datenbank- oder Feature-Optionen an:

```console
$ fastkit init --template fastapi-default --level layered --project-name orders
╭────────────────── Error ───────────────────╮
│ ❌ Use --template or --level, not both.    │
╰────────────────────────────────────────────╯
$ fastkit init --template fastapi-default --feature authentication=JWT --project-name orders
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ --template copies the template as it is; --feature applies to levels. │
╰──────────────────────────────────────────────────────────────────────────╯
```

`fastkit list-templates` listet alle Templates auf, vom einfachsten bis zum umfangreichsten. Die ersten vier sind die Templates, auf denen die Stufen beruhen.

## Was jede Stufe hinzufügt

Diese Listen stammen aus Projekten, die mit `fastkit init --level <level> --no-venv -y` und ohne weitere Option erstellt wurden.

- **`hello`**: `main.py`, `tests/test_main.py`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `README.md` und `.gitignore`. Es gibt weder ein Einstellungsmodul noch ein Secret.
- **`single-file`**: Die Anwendung zieht nach `src/main.py` um, das auch die Einstellungen enthält. Hinzu kommen `.env` (mit einem eindeutigen `SECRET_KEY`) und `.env.example`, `.gitattributes` sowie `tests/conftest.py` und `tests/test_config.py`. Ab dieser Stufe enthält `pyproject.toml` die Einstellungen für pytest und die Testabdeckung, und zu den Entwicklungsabhängigkeiten gehören pytest-cov und ruff.
- **`layered`**: ein Paket pro Schicht unter `src/`: `api/` (`api.py`, `deps.py`, `routes/items.py`), `core/` (`config.py`, `pagination.py`, `responses.py`), `crud/items.py` und `schemas/items.py`. Die Items liegen in `src/mocks/mock_items.json`. Hinzu kommen `scripts/` (`format.sh`, `lint.sh`, `run-server.sh`, `test.sh`) sowie Tests für die Items-API und ihren Speicher.
- **`domain`**: Der Code zieht nach `src/app/` um. Jeder Fachbereich ist ein Paket unter `src/app/domains/`; das Beispiel `items/` enthält `router.py`, `service.py`, `repository.py`, `schemas.py` und `models.py`. `src/app/api/health.py` stellt `/health` bereit, und `src/app/db/memory.py` hält die Items im Arbeitsspeicher.
- **`production`**: der Aufbau von `domain` mit PostgreSQL (`src/app/core/database.py`), Alembic (`alembic.ini`, `alembic/`, `scripts/migrate.sh`), JWT-Benutzerkonten (`src/app/domains/auth/`), einer Readiness-Probe (`src/app/features/readiness.py`), strukturierten Logs (`src/app/logging_config.py`), einem `Dockerfile`, `docker-compose.yml`, `.dockerignore` und `.github/workflows/test.yml`.

Die Seite [Erzeugte Projekte](../reference/generated-projects.md) beschreibt, was die Projekte aller Stufen nach `hello` gemeinsam haben.

## Später eine Stufe aufsteigen

fastkit wandelt ein Projekt nicht in eine andere Stufe um. Wenn du mehr Struktur möchtest, erstelle ein neues Projekt auf der nächsten Stufe und übertrage deinen Code dorthin.

Das Panel „Next steps“ jeder Stufe nennt den passenden Befehl, zum Beispiel in einem `hello`-Projekt:

```console
...
│ 7. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
...
```

Die Seite [Zu einer Domänenstruktur und einer Datenbank wechseln](../learn/migrate.md) zeigt einen solchen Umstieg Schritt für Schritt.
