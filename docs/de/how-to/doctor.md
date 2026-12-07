# Ein Projekt prüfen und Probleme beheben

`fastkit doctor` prüft ein erzeugtes Projekt auf Probleme, die neuere fastkit-Templates beheben, etwa:

- eine committete `.env`
- ein noch verwendetes Beispiel-Secret
- Shell-Skripte mit CRLF-Zeilenenden

Auf Wunsch behebt es die Probleme, für die es eine sichere Korrektur gibt, und gibt nie Secret-Werte aus.

Wenn du fastkit aktualisierst, ändert das nie ein bestehendes Projekt; führe deshalb nach dem Aktualisieren `doctor` in deinen Projekten aus.

## Ausführen

Führe `fastkit doctor` im Projektordner aus oder übergib den Ordner als Argument.

Der Befehl gibt eine Tabelle seiner Prüfungen aus; bei einem frisch erstellten Projekt ist jede Prüfung bestanden oder übersprungen:

```console
$ fastkit init --level layered --name shop --no-venv -y
...
$ cd shop
$ fastkit doctor
fastkit doctor
  template fastapi-default, preset classic-layered, generated with fastkit 2.0.0
...
╭────────────── Success ───────────────╮
│ ✨ No problems found.                │
╰──────────────────────────────────────╯
```

Eine Prüfung wird übersprungen, wenn sie nicht zutrifft, zum Beispiel die MCP-Prüfungen außerhalb eines `fastapi-mcp`-Projekts. Die [CLI-Referenz](../reference/cli.md#fastkit-doctor) listet jede Prüfung mit ihrem Schweregrad auf.

## Die Befunde lesen

Das folgende Projekt wurde in ein Git-Repository gelegt, wobei seine `.env` versehentlich mit committet wurde (`git add -f .env`), und `scripts/test.sh` wurde mit CRLF-Zeilenenden gespeichert.

`doctor` meldet jedes Problem mit den betroffenen Dateien und dem Weg zur Behebung; danach folgen die Tabelle der Prüfungen und eine Zusammenfassung:

![Terminal mit fastkit doctor und zwei Befunden: env-tracked unter HIGH, crlf-scripts unter MEDIUM und das Warnungspanel, das fastkit doctor --fix anbietet](../img/2.0/doctor-findings.svg)

```console
$ fastkit doctor
fastkit doctor
  template fastapi-default, preset classic-layered, generated with fastkit 2.0.0

HIGH (1) ───────────────────────────────────────────────────────────────────────

[env-tracked] .env is committed to git
  - .env is in the git index and is pushed with every commit.
  How to fix:
    Run `git rm --cached <file>` for each file listed and commit; the file stays
...

MEDIUM (1) ─────────────────────────────────────────────────────────────────────

[crlf-scripts] Shell scripts or Dockerfiles have CRLF line endings
  - scripts/test.sh has CRLF line endings.
  How to fix:
    Convert the files to LF (the fix does) and add .gitattributes so Git keeps
    them that way. With CRLF, `bash` fails with `$'\r': command not found` and
    containers with `env: 'bash\r': No such file or directory`.
  Fixable with `fastkit doctor --fix`.
...
╭──────────────────────────────── Warning ─────────────────────────────────╮
│ ⚠️ 2 problem(s) found (1 high, 1 medium). 1 can be fixed automatically:  │
│ run `fastkit doctor --fix` to review and apply the changes.              │
╰──────────────────────────────────────────────────────────────────────────╯
```

## Die sicher behebbaren Probleme beheben

`--fix` listet die geplanten Änderungen auf und fragt einmal nach. `--dry-run` (oder `--diff`) listet sie nur auf und schreibt nichts.

Nach der Korrektur prüft `doctor` erneut und listet auf, was übrig bleibt. Probleme, zu denen es nur eine Empfehlung gibt, wie die committete `.env`, werden nie automatisch geändert:

```console
$ fastkit doctor --fix
...
Planned changes ────────────────────────────────────────────────────────────────

modify scripts/test.sh  (convert scripts/test.sh from CRLF to LF line endings)

Apply these 1 file change(s)? [y/N]: y
updated scripts/test.sh
...
╭────────────── Warning ───────────────╮
│ ⚠️ 1 problem(s) found (1 high).      │
╰──────────────────────────────────────╯
```

Führe die Behebungsschritte von Hand aus:

1. Führe `git rm --cached .env` aus.
2. Committe.
3. Rotiere die Secrets.

Danach endet der nächste Aufruf von `fastkit doctor` mit `No problems found.`

## In CI verwenden

Ohne Terminal braucht `--fix` die Option `--yes`, um zu schreiben, oder `--dry-run` für eine Vorschau. Andernfalls ändert es nichts und beendet sich mit Exit-Status 2.

`--format json` gibt für Skripte ein einzelnes JSON-Dokument aus; `fastkit doctor --help` beschreibt dessen Felder. Hier ist der Teil mit der Zusammenfassung für das Projekt mit der committeten `.env`:

```console
$ fastkit doctor --format json
{
  "schema_version": 1,
  "fastkit_version": "2.0.0",
...
  "summary": {
    "problems": 1,
    "fixable": 0,
...
```

Am Exit-Status erkennt ein CI-Job, was passiert ist:

- 0, wenn kein Problem gefunden wurde (oder alle behoben wurden)
- 1, wenn Probleme übrig bleiben
- 2, wenn `doctor` nicht laufen konnte

## Projekte ohne fastkit-Metadaten

`doctor` liest die Tabelle `[tool.fastapi-fastkit]`, die fastkit in `pyproject.toml` schreibt.

In einem Projekt, das vor fastkit 1.4.0 oder gar nicht von fastkit erzeugt wurde, bricht `doctor` mit Exit-Status 2 ab und schlägt `--force` vor. `fastkit doctor --force` prüft ein solches Projekt und überspringt die Prüfungen, die die Metadaten brauchen.
