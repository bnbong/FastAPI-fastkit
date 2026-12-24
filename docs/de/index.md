<p align="center">
    <img align="top" width="70%" src="img/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
</p>
<p align="center">
<em><b>FastAPI-fastkit</b>: schnelles, einfach zu nutzendes Starter-Kit für Neulinge in Python und FastAPI</em>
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

FastAPI-fastkit erstellt [FastAPI](https://github.com/fastapi/fastapi)-Projekte mit lauffähigem Code und Tests. Fünf Stufen führen von einer einzelnen `main.py` mit drei Endpunkten bis zu einem Produktionsaufbau mit Datenbank, Authentifizierung, CI und Docker, und jede Stufe baut auf der vorherigen auf.

Der Code jeder Stufe erklärt sich selbst: Kommentare verlinken zu jedem Konzept die Seite der FastAPI-Dokumentation, die es erklärt, und am Ende jedes Projekts steht eine Liste der nächsten Schritte.

## Wo anfangen {#where-to-start}

- **Im Browser ausprobieren**: Der [Web-Generator](start/web-generator.md) erstellt ein Projekt, ohne dass du etwas installieren musst, und gibt es dir als Zip-Datei.
- **fastkit installieren und ein Projekt erstellen**: Folge den Schritten unter [Installation](start/installation.md) und führe danach `fastkit init` aus.
- **FastAPI Schritt für Schritt lernen**: Der Lernpfad beginnt mit [Deine erste FastAPI-Anwendung erzeugen](learn/generate.md) und begleitet ein einziges Projekt bis in die Produktion.
- **Etwas nachschlagen**: Jede Seite der [Anleitungen](how-to/choose-a-level.md) löst eine einzelne Aufgabe, und die [Referenz](reference/cli.md) beschreibt jeden Befehl, jede Option, jede Stufe und jedes Feature.
- **Von fastkit 1.x aktualisieren**: Die Seite [Von fastkit 1.x aktualisieren](how-to/upgrade-from-1x.md) listet auf, was du in deinen Befehlen und Skripten ändern musst. Projekte, die du bereits hast, funktionieren weiterhin.

## Im Browser {#in-your-browser}

Der [Web-Generator](start/web-generator.md) funktioniert wie Spring Initializr:

1. Wähle eine Stufe, eine Datenbank und Features.
2. Sieh zu, wie sich die Dateiliste ändert.
3. Lade das Projekt als Zip-Datei herunter.

Der Web-Generator führt den fastkit-Generator selbst über [Pyodide](https://pyodide.org/) in deinem Browser aus, daher wird nichts, was du eingibst, irgendwohin gesendet.

Das Zip enthält dieselben Dateien wie der Befehl `fastkit init ... --no-venv`, den die Seite neben dem Formular anzeigt.

![Die Seite des Web-Generators mit ausgewählter Stufe layered und SQLite: das Formular, die Dateiliste, der passende Befehl fastkit init und die Schaltfläche „Generate and download“](img/2.0/index-web-generator.png)

Nach dem Download listet die Seite die nächsten Schritte für dieses Projekt auf und zeigt, was jedes ausgewählte Feature hinzugefügt hat: seine Dateien, seine Einstellungen und einen Link zur Dokumentation.

![Der Web-Generator nach dem Download: shop.zip mit 52 Dateien heruntergeladen, die nummerierten „Next steps“ von cd shop bis fastkit init --level production und der Abschnitt „Selected features“ für die SQLite-Datenbank](img/2.0/web-generator-result.png)

## Im Terminal {#in-your-terminal}

`fastkit init` durchläuft diese Schritte:

1. Der Befehl fragt nach einem Projektnamen und einer Stufe.
2. Er zeigt eine Zusammenfassung.
3. Er erstellt das Projekt.
4. Er installiert die Abhängigkeiten des Projekts.

Wenn du einen Projektnamen eingibst und bei jeder weiteren Frage die Eingabetaste drückst, erhältst du die Stufe `hello`.

Am Ende zeigt der Befehl das Panel „Next steps“, und die `README.md` des Projekts listet die Schritte für ein frisch geklontes Projekt auf.

![Terminal mit fastkit init: der Projektname shop, die Tabelle „Levels“, die Zusammenfassung „Project summary“ und das Panel „Next steps“](img/2.0/generate-init-dialogue.svg)

In Skripten und in der CI übergibst du jede Auswahl als Option, dann wird nichts abgefragt:

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

Im Projekt:

- `fastkit runserver` startet die Anwendung.
- `fastkit addroute` fügt eine Ressource mit ihren Routen, Schemas, ihrer Datenschicht und ihren Tests hinzu (auf jeder Stufe außer `hello`).
- `fastkit doctor` prüft das Projekt auf bekannte Probleme.

fastkit benötigt Python 3.12 oder neuer und funktioniert mit uv, pip, pdm und Poetry.

## Stufen {#levels}

Jede Stufe baut auf der darüberstehenden auf und bringt mehr Struktur mit. fastkit wandelt ein Projekt nicht in eine andere Stufe um. Der Lernpfad zeigt, wie du deinen Code in die nächste Stufe überführst.

Auf jeder Stufe außer `hello` kannst du eine Datenbank und Features wie diese wählen:

- Authentifizierung
- Hintergrundtasks
- Caching
- Migrationen
- Entwicklerwerkzeuge
- Docker

Siehe [Features anpassen](how-to/customise-features.md).

<!-- fastkit:generated levels -->

| Stufe | Beschreibung | Template | Frage nach der Datenbank | Zuerst lesen |
| --- | --- | --- | --- | --- |
| `hello` | Eine einzige main.py mit 3 Endpunkten und Daten im Arbeitsspeicher, dazu Tests. | `fastapi-hello` | Nein | Lies `main.py` von oben nach unten: Jeder Kommentar verlinkt die Seite des FastAPI-Tutorials, die diesen Code erklärt. |
| `single-file` | Die ganze Anwendung samt Einstellungen in einem Modul, dazu Tests. | `fastapi-single-module` (Preset `single-module`) | Ja (Defaultwert: None) | Lies `src/main.py`: Die Einstellungen, die Anwendung und ihre Routen stehen in einem Modul. |
| `layered` | Getrennte Schichten: Routen, CRUD, Schemas, Kernkonfiguration. | `fastapi-default` (Preset `classic-layered`) | Ja (Defaultwert: None) | Lies `src/main.py`, danach `src/api/routes/items.py`, `src/crud/items.py` und `src/schemas/items.py`. |
| `domain` | Ein Paket pro Domäne, mit Router, Service und Repository. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: None) | Lies `src/app/main.py`, danach in `src/app/domains/items/` die Dateien `router.py`, `service.py` und `repository.py`. |
| `production` | Die Stufe „Domänen“ mit PostgreSQL, Alembic, JWT, CI und Docker. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: PostgreSQL) | Lies `src/app/main.py`, danach `src/app/domains/items/`; die README.md beschreibt jedes ausgewählte Feature. |

<!-- /fastkit:generated -->

## FastAPI mit einem einzigen Projekt lernen {#learn-fastapi}

Auf jeder Stufe wird jedes FastAPI-Konzept dort erklärt, wo es im erzeugten Code zum ersten Mal vorkommt, und zwar in einem kurzen Kommentar, der mit dem Link zur passenden Seite des offiziellen FastAPI-Tutorials endet.

Der Lernpfad begleitet ein einziges Projekt namens `shop` von der Stufe `hello` bis zur Stufe `production`:

1. [Deine erste FastAPI-Anwendung erzeugen](learn/generate.md)
2. [Den Code verstehen](learn/understand.md)
3. [Die Anwendung erweitern](learn/extend.md)
4. [Die Anwendung testen](learn/test.md)
5. [Zu einer Domänenstruktur und einer Datenbank wechseln](learn/migrate.md)
6. [In Produktion deployen](learn/deploy.md)

## Beispielprojekte {#example-projects}

`fastkit init --template <name>` kopiert statt einer Stufe ein vollständiges Beispielprojekt. Die Seite [Mit einem Beispielprojekt starten](how-to/example-projects.md) beschreibt jedes einzelne.

<!-- fastkit:generated examples -->

| Template | Beschreibung | Zuerst lesen |
| --- | --- | --- |
| `fastapi-custom-response` | Asynchrone API zur Verwaltung von Items mit einem eigenen Responsesystem | Lies `src/main.py`, danach `src/helper/responses.py` und `src/api/routes/items.py`, um den Aufbau der Response-Hülle zu sehen. |
| `fastapi-auth-jwt` | FastAPI mit JWT-Authentifizierung | Lies `src/app/main.py`, danach `src/app/domains/auth/` und `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI mit SQLModel | Lies `src/app/main.py`, danach `src/app/domains/items/` und `src/app/db/session.py`; die README erklärt, wie du auf PostgreSQL oder MySQL umstellst. |
| `fastapi-mcp` | FastAPI-Projekt mit MCP | Lies `src/main.py`, danach `src/mcp_server/router.py` und `src/auth/`. |
| `fastapi-llm-agent` | FastAPI-Projekt mit einem LLM-Agenten | Lies `src/app/main.py`, danach `src/app/api/chat.py` und `src/app/llm/agent.py`. |
| `fastapi-report-worker` | FastAPI-Worker mit SQLite für Berichte | Lies `src/main.py` und danach `src/worker.py`. |

<!-- /fastkit:generated -->

## Aufbau der Dokumentation {#documentation-map}

- [Anleitungen](how-to/choose-a-level.md): Seiten zu einzelnen Aufgaben, etwa eine Stufe wählen, Features anpassen, `fastkit init` per Skript aufrufen, ein Projekt prüfen und von fastkit 1.x aktualisieren.
- [Referenz](reference/cli.md): alle Befehle und Optionen, die Stufen und Features und der Inhalt eines erzeugten Projekts.
- [Mitwirken](contributing/development-setup.md): das Repository einrichten, ein Template schreiben und die Dokumentation übersetzen.
- Die Dokumentation gibt es auf English, 한국어, 日本語, 中文, Español, Français und Deutsch: Über das Sprachmenü oben auf der Seite wechselst du die Sprache.

## Bedeutung von FastAPI-fastkit

FastAPI-fastkit zielt darauf ab, ein schnelles und einfach zu nutzendes Starter-Kit für Neulinge in Python und FastAPI bereitzustellen.

Diese Idee entstand mit dem Ziel, FastAPI-Einsteigern beim Lernen von Anfang an zu helfen — im Einklang mit der produktiven Bedeutung des FastAPI-cli-Pakets, das mit dem [FastAPI-0.111.0-Update](https://github.com/fastapi/fastapi/releases/tag/0.111.0) eingeführt wurde.

Als jemand, der FastAPI seit langem nutzt und liebt, wollte ich ein Projekt entwickeln, das dazu beiträgt, [die wunderbare Motivation](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417) zu erfüllen, die der FastAPI-Entwickler [tiangolo](https://github.com/tiangolo) zum Ausdruck gebracht hat.

FastAPI-fastkit schlägt eine Brücke zwischen dem Einstieg und dem Bau produktionsreifer Anwendungen, indem es Folgendes bietet:

- **Sofortige Produktivität** für Neueinsteiger, die von der Einrichtung überfordert sein könnten
- **Best Practices** in jeder Vorlage, die Anwendern beim Erlernen korrekter FastAPI-Muster helfen
- **Skalierbare Grundlagen**, die mit den Anwendern wachsen, vom Anfänger zum Experten
- **Community-getriebene Vorlagen**, die reale FastAPI-Nutzungsmuster widerspiegeln

## Lizenz

Dieses Projekt steht unter der MIT-Lizenz. Die Einzelheiten findest du in der Datei [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE).
