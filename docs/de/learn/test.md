# Die Anwendung testen

Auf dieser Seite:

- führst du die Tests des `shop`-Projekts der Stufe `layered` von der Seite [Die Anwendung erweitern](extend.md) aus
- liest du, wie sie aufgebaut sind
- schreibst du einen eigenen Test

Du lernst:

- wie der `TestClient` von FastAPI deine Anwendung ohne Server aufruft
- wie pytest-Fixtures jeden Test vorbereiten
- wie `app.dependency_overrides` eine Abhängigkeit gegen eine Testversion austauscht
- wie du Validierung und Error-Responses prüfst

Außerdem siehst du, welche Tests fastkit mitliefert und wie die Testoption `Coverage` misst, wie viel deines Codes die Tests abdecken.

## Die Tests ausführen

Jede Stufe von fastkit liefert Tests mit, und `fastkit addroute` schreibt Tests für jede Ressource, die es hinzufügt.

Führe sie in `shop` mit pytest aus:

```console
$ uv run pytest -q
...
tests/test_config.py ......................................              [ 41%]
tests/test_item_store.py .....                                           [ 47%]
tests/test_items.py .........................                            [ 74%]
tests/test_main.py ......                                                [ 81%]
tests/test_users.py .................                                    [100%]

============================= 91 passed in 10.42s ==============================
```

pytest sammelt jede Datei `test_*.py` unter `tests/` ein und führt jede Funktion aus, deren Name mit `test_` beginnt. Jeder Punkt steht für einen bestandenen Test.

Die Testdateien:

- `test_config.py` prüft die Regeln der Einstellungen (zum Beispiel die Prüfungen von `SECRET_KEY` außerhalb der Entwicklung).
- `test_item_store.py` prüft den dateibasierten Item-Store.
- `test_items.py` und `test_main.py` prüfen die HTTP-Endpunkte.
- `test_users.py` ist die Datei, die `fastkit addroute users` geschrieben hat.

## Wie der Testclient aufgebaut ist

Ein `TestClient` sendet Requests direkt an das Anwendungsobjekt, ohne uvicorn zu starten. Du rufst `client.get(...)` oder `client.post(..., json=...)` auf und erhältst eine Response mit `status_code`, `headers` und `json()`.

Eine pytest-Fixture ist eine Funktion, die mit `@pytest.fixture` markiert ist. Ein Test, der eine Fixture als Argument nennt, erhält deren Wert. Verwendet die Fixture `yield`, läuft der Code nach `yield`, sobald der Test beendet ist.

`tests/conftest.py` enthält die Fixtures, die alle Testdateien gemeinsam nutzen:

```python title="tests/conftest.py"
@pytest.fixture
def store(tmp_path: Path) -> ItemStore:
    """Item store on a temporary file, so tests never touch src/mocks."""
    path = tmp_path / "items.json"
    path.write_text(json.dumps(SEED_ITEMS), encoding="utf-8")
    return ItemStore(path)


@pytest.fixture
def client(store: ItemStore) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_item_store] = lambda: store
    # TestClient sends requests straight to the app, without starting a server.
    # https://fastapi.tiangolo.com/tutorial/testing/
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
```

Die Endpunkte erhalten ihren Item-Store aus der Abhängigkeit `get_item_store` (siehe [Die Anwendung erweitern](extend.md)). `app.dependency_overrides` ist ein Dictionary der Anwendung: Seine Schlüssel sind Abhängigkeitsfunktionen, seine Werte die Funktionen, die FastAPI stattdessen aufruft.

Hier erhält jeder Request eines Tests einen Store, der auf einer temporären Datei mit zwei Start-Items beruht, sodass die Tests `src/mocks/mock_items.json` nie verändern. `tmp_path` ist eine in pytest eingebaute Fixture: ein neues temporäres Verzeichnis für jeden Test.

Nach dem Test entfernt `clear()` die Überschreibung. Der FastAPI-Leitfaden [Testen mit Überschreibungen für Abhängigkeiten](https://fastapi.tiangolo.com/advanced/testing-dependencies/) erklärt diese Technik.

## Einen Test lesen

Ein Test sendet einen Request und prüft die Response mit `assert`. Dieser Test aus `tests/test_items.py` prüft die Response mit Status 404 für eine unbekannte ID:

```python title="tests/test_items.py"
def test_get_item_not_found(client: TestClient) -> None:
    response = client.get(f"{ITEMS_URL}/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}
```

`ITEMS_URL` ist `/api/v1/items` und wird in `conftest.py` aus den Einstellungen zusammengesetzt.

Die anderen Tests folgen demselben Muster:

- `test_create_item_returns_201_and_location` prüft, ob der Status 201 ist und der Header `Location` zum neuen Item zurückführt.
- `test_create_item_validates_input` sendet ungültige Requestbodys (einen leeren Namen, einen negativen Preis, keinen Preis) und erwartet 422. FastAPI antwortet mit 422, bevor der Endpunkt läuft, weil der Requestbody nicht zum Modell `ItemCreate` passt.

## Einen Test schreiben

Die Ressource `users`, die `fastkit addroute` hinzugefügt hat, hält ihre Datensätze im Arbeitsspeicher, in einem `UserRepository`. Die Endpunkte erhalten es aus der Abhängigkeit `get_user_repository` in `src/crud/users.py`, und `src/api/deps.py` verpackt diese Abhängigkeit als `UserRepositoryDep`.

Lege `tests/test_users_override.py` an. Die Fixture dieser Datei gibt den Endpunkten ein Repository, das bereits einen Benutzer enthält:

```python title="tests/test_users_override.py"
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from src.crud.users import UserRepository, get_user_repository
from src.main import app

USERS_URL = app.url_path_for("list_users")


@pytest.fixture
def client() -> Iterator[TestClient]:
    repository = UserRepository()
    repository.add({"name": "Ada"})
    app.dependency_overrides[get_user_repository] = lambda: repository
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_lists_the_users_of_the_test_repository(client: TestClient) -> None:
    response = client.get(USERS_URL)

    assert response.status_code == 200
    assert response.json()["items"] == [{"id": 1, "name": "Ada", "description": None}]


def test_rejects_an_empty_name(client: TestClient) -> None:
    response = client.post(USERS_URL, json={"name": ""})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "name"]
```

`app.url_path_for("list_users")` schlägt den Pfad der Endpunktfunktion `list_users` nach, sodass der Test auch dann funktioniert, wenn sich das Präfix ändert.

Der zweite Test liest den Body einer Response mit Status 422: `detail` ist eine Liste von Fehlern, und `loc` gibt an, wo der ungültige Wert stand (im Feld `name` des Requestbodys).

Führe die Tests erneut aus. Mit den beiden neuen sind es insgesamt 93:

```console
$ uv run pytest -q
...
============================== 93 passed in 0.90s ==============================
```

## Die Testabdeckung messen

Die Testabdeckung zeigt dir, welche Zeilen deines Codes die Tests ausgeführt haben.

Jede Stufe nach `hello` liefert `pytest-cov` mit, und `pyproject.toml` legt fest, was gemessen wird (`[tool.coverage.run]`, `source = ["src"]`). In `shop`:

```console
$ uv run pytest --cov
...
Name                         Stmts   Miss  Cover   Missing
----------------------------------------------------------
...
src/api/deps.py                  8      1    88%   14
...
src/main.py                     11      1    91%   24
...
----------------------------------------------------------
TOTAL                          350      4    99%
============================== 93 passed in 1.25s ==============================
```

`Miss` zählt die Zeilen, die kein Test ausgeführt hat, und `Missing` nennt sie.

Zeile 14 von `src/api/deps.py` ist der Rumpf von `get_item_store`, den die Tests immer durch eine Überschreibung ersetzen.

## FastAPI-Dokumentation

<!-- fastkit:generated concepts testing -->

- [Testen](https://fastapi.tiangolo.com/tutorial/testing/)

<!-- /fastkit:generated -->

## Weiter

Auf der Seite [Zu einer Domänenstruktur und einer Datenbank wechseln](migrate.md) bringst du `shop` auf die Stufe `domain`, auf der die Items in einer SQL-Datenbank liegen.
