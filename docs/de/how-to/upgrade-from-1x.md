# Von fastkit 1.x aktualisieren

fastkit 2.0 ändert, wie du Projekte erstellst und was die Templates erzeugen. Projekte, die du bereits hast, funktionieren weiter.

Diese Seite listet auf, was du an deinen Befehlen, Skripten und gespeicherten Konfigurationen ändern musst. Das [Änderungsprotokoll](../changelog.md) enthält die vollständige Liste.

## Bestehende Projekte

Wenn du fastkit aktualisierst, ändert das kein Projekt, das fastkit früher erzeugt hat. Projekte aus den entfernten Templates funktionieren weiterhin mit `addroute`, `doctor` und `runserver`.

Führe in jedem Projekt `fastkit doctor` aus, um zu sehen, welche der in den 2.0-Templates behobenen Probleme es noch hat und welche davon fastkit für dich beheben kann. Siehe [Ein Projekt prüfen und Probleme beheben](doctor.md).

## Aus `startdemo` wird `init --template`

`fastkit startdemo` funktioniert weiterhin und gibt einen einzeiligen Hinweis aus. Mit `-y` fragt es nur nach dem Projektnamen:

```console
$ fastkit startdemo fastapi-default --no-venv -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-default'. startdemo keeps working.
Enter the project name: orders2
...
```

Für den Umstieg verwendest du `fastkit init --template <name> --project-name <name>`.

`init` fragt nicht nach Autor, E-Mail-Adresse oder Beschreibung. Übergib `--author`, `--author-email` und `--description`, oder lass `git config user.name` und `user.email` die ersten beiden Angaben ausfüllen.

## Entfernte Templates

`fastapi-async-crud`, `fastapi-dockerized`, `fastapi-psql-orm` und `fastapi-empty` gibt es nicht mehr:

```console
$ fastkit init --template fastapi-async-crud --project-name x --no-venv -y
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Template 'fastapi-async-crud' does not exist. Run 'fastkit            │
│ list-templates' to see the available templates.                          │
╰──────────────────────────────────────────────────────────────────────────╯
```

| Entfernt | Stattdessen verwenden |
|---|---|
| `fastapi-async-crud`, `fastapi-psql-orm` | `fastkit init --template fastapi-sqlmodel` (asynchron; SQLite, PostgreSQL oder MySQL) oder eine Stufe mit `--database` |
| `fastapi-dockerized` | `fastkit init --template fastapi-default` oder eine Stufe mit `--feature deployment=Docker` |
| `fastapi-empty` | `fastkit init --level single-file` |

## Die Frage nach dem Stack entfällt

`init` fragt nicht mehr nach einem Stack `minimal`, `standard` oder `full`. Diese Stacks fügten Pakete ohne Code hinzu; Stufen und Features erzeugen den Code für alles, was sie hinzufügen.

Am nächsten kommen `--level single-file` als Ersatz für `minimal` und eine Stufe mit `--database` und `--feature migrations=Alembic` oder `--feature async_tasks=Celery` als Ersatz für `standard` und `full`. Die Seite [Eine Stufe oder ein Beispiel wählen](choose-a-level.md) vergleicht die Stufen.

## Skripte, die Antworten per Pipe übergeben

`init` liest keine Antworten mehr aus der Standardeingabe. Ohne Terminal fragt es nichts und braucht `--project-name`:

```console
$ printf 'shop\n2\n' | fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

Ersetze die Antworten durch Optionen oder durch `--config` (siehe [Projekte aus Skripten und Konfigurationsdateien erstellen](scripts-and-config.md)):

```console
$ fastkit init --project-name api --level layered --database SQLite -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage                                          │
...
```

`--interactive` wird weiterhin akzeptiert, hat aber keine Wirkung.

Konfigurationsdateien, die fastkit 1.x gespeichert hat, lassen sich weiterhin laden, nur ein Ergebnis ändert sich: Das Preset `minimal` oder gar kein Preset erstellt jetzt ein `single-file`-Projekt (Template `fastapi-single-module`). Siehe [Von fastkit 1.x gespeicherte Konfigurationen](scripts-and-config.md#configurations-saved-by-fastkit-1x).

## Was sich im erzeugten Code geändert hat

Diese Unterschiede betreffen Projekte, die du mit fastkit 2.0 erzeugst, und Code, den du aus ihnen übernimmst; ein mit 1.x erzeugtes Projekt bleibt, wie es war.

Alle Templates außer `fastapi-hello`, der Code, den `init` für seine Optionen erzeugt, und der Code, den `addroute` schreibt, folgen einem gemeinsamen HTTP-Vertrag:

- fachliche Routen liegen unter `API_V1_PREFIX` (Defaultwert: `/api/v1`), `GET /health` liegt an der Wurzel, und `GET /ready` gibt es überall dort, wo eine Datenbank oder ein Cache vorhanden ist;
- Listen-Endpunkte nehmen `limit` und `offset` entgegen und geben `{"items", "total", "limit", "offset"}` zurück;
- ein Endpunkt, der eine Ressource erstellt, antwortet mit 201 und einem `Location`-Header; Löschen antwortet mit 204, PUT ersetzt die Ressource, und PATCH aktualisiert die gesendeten Felder;
- fehlt eine Ressource, lautet die Response 404 `{"detail": "<Resource> not found"}`;
- jedes Projekt außer `hello` liest seine Konfiguration aus einem einzigen Einstellungsmodul, das `.env` lädt, und verweigert außerhalb von `development` den Start, wenn der `SECRET_KEY` fehlt, noch der Beispielwert ist oder zu kurz ist.

Manche Änderungen betreffen nur ein bestimmtes Template oder eine bestimmte Option:

- `fastapi-mcp`: `POST /api/v1/auth/login` entfällt (verwende `POST /api/v1/auth/token`), aus `/auth/me` wird `GET /api/v1/users/me`, und `/mcp-routes/*` wird durch `GET /api/v1/mcp-server` ersetzt.
- `fastapi-auth-jwt`: Wird ein Refresh-Token abgelehnt, lautet die Response 400 `{"error": "invalid_grant"}` statt 401.
- `fastapi-llm-agent`: Der Server erzeugt die IDs der Unterhaltungen; auf eine unbekannte `conversation_id` folgt eine Response mit Status 404.
- Die Option WebSocket: Die Liste der Verbindungen zieht von `/api/v1/ws/connections` nach `/api/v1/connections` um.

Alles Weitere listet der Abschnitt „Breaking changes“ im [Änderungsprotokoll](../changelog.md) auf, und dessen Upgrade-Hinweise nennen die Datenbankmigrationen, die `fastapi-auth-jwt`- und `fastapi-sqlmodel`-Projekte brauchen.

## Docker-Images

Images, die aus den Dockerfiles von 2.0 gebaut werden, setzen `ENVIRONMENT=production` und enthalten keine `.env`.

Übergib die Einstellungen zur Laufzeit, darunter einen `SECRET_KEY` mit mindestens 32 Bytes, sonst verweigert die Anwendung den Start.

Das erzeugte `Dockerfile` eines `production`-Projekts zeigt den Befehl:

```text
docker run -p 8000:8000 --env-file .env -e ENVIRONMENT=production <image>
```

`-e ENVIRONMENT=production` ist nötig, weil die erzeugte `.env` den Wert `ENVIRONMENT=development` setzt.
