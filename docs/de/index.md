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

FastAPI-fastkit erstellt [FastAPI](https://github.com/fastapi/fastapi)-Projekte, von einer einzelnen `main.py` bis zu einem Produktionsaufbau mit Datenbank, Authentifizierung, Tests und Docker. Mit demselben Befehl `fastkit` startest du das Projekt anschließend, fügst ihm Routen hinzu und prüfst es auf bekannte Probleme.

## Hier anfangen

- **fastkit installieren**: Folge den Schritten unter [Installation](start/installation.md) und führe danach `fastkit init` aus.
- **Ohne Installation ausprobieren**: Der [Web-Generator](start/web-generator.md) erstellt ein Projekt in deinem Browser und gibt es dir als Zip-Datei.
- **Neu bei FastAPI**: Der Lernpfad beginnt mit [Deine erste FastAPI-Anwendung erzeugen](learn/generate.md) und begleitet ein einziges Projekt von einer einzelnen Datei bis in die Produktion.

![Die Seite des Web-Generators mit ausgewählter Stufe layered und SQLite: das Formular, die Dateiliste, der passende Befehl fastkit init und die Schaltfläche „Generate and download“](img/2.0/index-web-generator.png)

## Stufen

`fastkit init` fragt nach einer Stufe. Jede Stufe baut auf der darüberstehenden auf und bringt mehr Struktur mit; `hello` ist die Vorgabe.

<!-- fastkit:generated levels -->

| Stufe | Beschreibung | Template | Frage nach der Datenbank | Zuerst lesen |
| --- | --- | --- | --- | --- |
| `hello` | Eine einzige main.py mit 3 Endpunkten und Daten im Arbeitsspeicher, dazu Tests. | `fastapi-hello` | Nein | Lies `main.py` von oben nach unten: Jeder Kommentar verlinkt die Seite des FastAPI-Tutorials, die diesen Code erklärt. |
| `single-file` | Die ganze Anwendung samt Einstellungen in einem Modul, dazu Tests. | `fastapi-single-module` (Preset `single-module`) | Ja (Defaultwert: None) | Lies `src/main.py`: Die Einstellungen, die Anwendung und ihre Routen stehen in einem Modul. |
| `layered` | Getrennte Schichten: Routen, CRUD, Schemas, Kernkonfiguration. | `fastapi-default` (Preset `classic-layered`) | Ja (Defaultwert: None) | Lies `src/main.py`, danach `src/api/routes/items.py`, `src/crud/items.py` und `src/schemas/items.py`. |
| `domain` | Ein Paket pro Domäne, mit Router, Service und Repository. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: None) | Lies `src/app/main.py`, danach in `src/app/domains/items/` die Dateien `router.py`, `service.py` und `repository.py`. |
| `production` | Die Stufe „Domänen“ mit PostgreSQL, Alembic, JWT, CI und Docker. | `fastapi-domain-starter` (Preset `domain-starter`) | Ja (Defaultwert: PostgreSQL) | Lies `src/app/main.py`, danach `src/app/domains/items/`; die README.md beschreibt jedes ausgewählte Feature. |

<!-- /fastkit:generated -->

## Beispielprojekte

`fastkit init --template <name>` kopiert statt einer Stufe ein vollständiges Beispielprojekt. Die Seite [Mit einem Beispielprojekt starten](how-to/example-projects.md) beschreibt jedes einzelne.

<!-- fastkit:generated examples -->

| Template | Beschreibung | Zuerst lesen |
| --- | --- | --- |
| `fastapi-custom-response` | Asynchrone API zur Verwaltung von Items mit einem eigenen Responsesystem | Lies `src/main.py`, danach `src/helper/responses.py` und `src/api/routes/items.py`, um den Aufbau der Response-Hülle zu sehen. |
| `fastapi-auth-jwt` | FastAPI mit JWT-Authentifizierung | Lies `src/app/main.py`, danach `src/app/domains/auth/` und `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI mit SQLModel | Lies `src/app/main.py`, danach `src/app/domains/items/` und `src/app/db/session.py`; die README erklärt, wie du auf PostgreSQL oder MySQL umstellst. |
| `fastapi-mcp` | FastAPI-Projekt mit MCP | Lies `src/main.py`, danach `src/mcp_server/router.py` und `src/auth/`. |
| `fastapi-llm-agent` | FastAPI-Projekt mit einem LLM-Agenten | Lies `src/app/main.py`, danach `src/app/api/chat.py` und `src/app/llm/agent.py`. |

<!-- /fastkit:generated -->

## Aufbau der Dokumentation

- [Anleitungen](how-to/choose-a-level.md): Seiten zu einzelnen Aufgaben, etwa eine Stufe wählen, Features anpassen, `fastkit init` per Skript aufrufen, ein Projekt prüfen und von fastkit 1.x aktualisieren.
- [Referenz](reference/cli.md): alle Befehle und Optionen, die Stufen und Features und der Inhalt eines erzeugten Projekts.
- [Mitwirken](contributing/development-setup.md): das Repository einrichten, ein Template schreiben und die Dokumentation übersetzen.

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
