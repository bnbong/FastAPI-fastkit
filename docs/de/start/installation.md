# Installation

fastkit ist ein Kommandozeilenwerkzeug, das in Python geschrieben ist. Du installierst es einmal, danach erstellt, startet und prüft der Befehl `fastkit` FastAPI-Projekte an jedem Ort auf deinem Rechner.

## Voraussetzungen

- **Python 3.12 oder neuer.** Prüfe die Version mit `python3 --version` (unter Windows mit `py -3.12 --version`).
- **uv (optional).** Wenn [uv](https://docs.astral.sh/uv/) installiert ist, erstellt fastkit damit die virtuelle Umgebung jedes Projekts und installiert dessen Pakete. Andernfalls verwendet fastkit pip. Mit `fastkit init --package-manager` kannst du auch pdm oder Poetry (ab Version 2) wählen.

## Mit pip installieren

Eine virtuelle Umgebung ist ein Ordner mit eigenem Python und eigenen Paketen. Die Werkzeuge, die du dort installierst, vermischen sich deshalb nicht mit dem Rest deines Systems.

Erstelle eine virtuelle Umgebung, aktiviere sie und installiere fastkit hinein:

```console
$ python3 -m venv .venv
$ source .venv/bin/activate  # Windows: .venv\Scripts\activate
$ pip install fastapi-fastkit
```

Der Befehl `fastkit` steht zur Verfügung, solange diese Umgebung aktiv ist.

Um fastkit später zu aktualisieren, führst du `pip install -U fastapi-fastkit` in derselben Umgebung aus.

## Mit uv installieren

`uv tool install` installiert fastkit in eine eigene Umgebung und legt den Befehl `fastkit` auf deinen `PATH`. Du musst also nichts aktivieren:

```console
$ uv tool install fastapi-fastkit
```

Wenn uv warnt, dass sein Tool-Verzeichnis nicht auf deinem `PATH` liegt, führe `uv tool update-shell` aus und öffne ein neues Terminal.

Um fastkit später zu aktualisieren, führst du `uv tool upgrade fastapi-fastkit` aus.

## Die Installation prüfen

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0
```

`fastkit --help` listet alle Befehle auf und endet mit den Befehlen, die du als Erstes brauchst:

```console
$ fastkit --help
Usage: fastkit [OPTIONS] COMMAND [ARGS]...

  Create FastAPI projects from templates, then run, extend and check them.
...
  Start here:
    fastkit init                 create a project (guided)
    cd <project>
    fastkit runserver            run it at http://127.0.0.1:8000
    fastkit addroute users       add a route
    fastkit doctor               check it for known problems
```

Die [CLI-Referenz](../reference/cli.md) beschreibt jeden Befehl und jede Option.

## Ohne Installation

Der [Web-Generator](web-generator.md) führt denselben Projektgenerator in deinem Browser aus und gibt dir das Projekt als Zip-Datei. Um das Projekt auszuführen, brauchst du trotzdem Python auf deinem Rechner.

## Wie es weitergeht

[Deine erste FastAPI-Anwendung erzeugen](../learn/generate.md) erstellt ein Projekt und startet es.
