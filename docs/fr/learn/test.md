# Tester l'application

Sur cette page, vous :

- lancez les tests du projet `shop` par couches créé dans [Étendre l'application](extend.md)
- lisez comment ils sont construits
- en écrivez un vous-même

Vous apprenez :

- comment le `TestClient` de FastAPI appelle votre application sans serveur
- comment les fixtures pytest préparent chaque test
- comment `app.dependency_overrides` remplace une dépendance par une version de test
- comment vérifier la validation et les réponses d'erreur

Vous voyez aussi quels tests fastkit fournit et comment l'option de test Coverage mesure la part du code que ces tests couvrent.

## Lancer les tests

Chaque niveau de fastkit fournit des tests, et `fastkit addroute` écrit des tests pour chaque ressource qu'il ajoute.

Dans `shop`, lancez-les avec pytest :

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

pytest collecte tous les fichiers `test_*.py` sous `tests/` et exécute chaque fonction dont le nom commence par `test_`. Chaque point représente un test réussi.

Les fichiers de test :

- `test_config.py` vérifie les règles des paramètres (par exemple les contrôles de `SECRET_KEY` en dehors de l'environnement de développement).
- `test_item_store.py` vérifie le stockage des articles dans un fichier.
- `test_items.py` et `test_main.py` vérifient les endpoints HTTP.
- `test_users.py` est le fichier qu'a écrit `fastkit addroute users`.

## Comment le client de test est construit

Un `TestClient` envoie les requêtes directement à l'objet application, sans démarrer uvicorn. Vous appelez `client.get(...)` ou `client.post(..., json=...)` et vous obtenez une réponse avec `status_code`, `headers` et `json()`.

Une fixture pytest est une fonction marquée avec `@pytest.fixture`. Un test qui nomme une fixture parmi ses arguments reçoit la valeur de celle-ci. Lorsque la fixture utilise `yield`, le code placé après `yield` s'exécute une fois le test terminé.

`tests/conftest.py` contient les fixtures partagées par tous les fichiers de test :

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

Les endpoints obtiennent leur stockage des articles par la dépendance `get_item_store` (voir [Étendre l'application](extend.md)). `app.dependency_overrides` est un dictionnaire porté par l'application : ses clés sont des fonctions de dépendance, et ses valeurs les fonctions que FastAPI appelle à leur place.

Ici, chaque requête d'un test utilise un stockage des articles enregistré dans un fichier temporaire, avec deux articles initiaux : les tests ne modifient donc jamais `src/mocks/mock_items.json`. `tmp_path` est une fixture intégrée à pytest, qui fournit un nouveau répertoire temporaire à chaque test.

Après le test, `clear()` retire la surcharge. Le guide FastAPI [Tester des dépendances avec des surcharges](https://fastapi.tiangolo.com/advanced/testing-dependencies/) explique cette technique.

## Lire un test

Un test envoie une requête et vérifie la réponse avec `assert`. Celui-ci, tiré de `tests/test_items.py`, vérifie la réponse 404 pour un identifiant inconnu :

```python title="tests/test_items.py"
def test_get_item_not_found(client: TestClient) -> None:
    response = client.get(f"{ITEMS_URL}/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}
```

`ITEMS_URL` vaut `/api/v1/items` ; `conftest.py` le construit à partir des paramètres.

Les autres tests suivent le même schéma :

- `test_create_item_returns_201_and_location` vérifie le code 201 et que l'en-tête `Location` renvoie vers le nouvel article.
- `test_create_item_validates_input` envoie des corps invalides (un nom vide, un prix négatif, aucun prix) et attend une réponse 422. FastAPI renvoie cette réponse 422 avant l'exécution de l'endpoint, parce que le corps ne correspond pas au modèle `ItemCreate`.

## Écrire un test

La ressource `users` ajoutée par `fastkit addroute` garde ses enregistrements en mémoire, dans un `UserRepository`. Les endpoints l'obtiennent par la dépendance `get_user_repository`, définie dans `src/crud/users.py`, et `src/api/deps.py` enveloppe cette dépendance sous le nom `UserRepositoryDep`.

Créez `tests/test_users_override.py`. Sa fixture fournit aux endpoints un repository qui contient déjà un utilisateur :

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

`app.url_path_for("list_users")` retrouve le chemin de la fonction d'endpoint `list_users` : le test continue donc de fonctionner si le préfixe change.

Le second test lit le corps d'une réponse 422 : `detail` est une liste d'erreurs, et `loc` indique où se trouvait la valeur invalide (le champ `name` du corps de la requête).

Relancez les tests. Avec les deux nouveaux, le total passe à 93 :

```console
$ uv run pytest -q
...
============================== 93 passed in 0.90s ==============================
```

## Mesurer la couverture

La couverture vous indique quelles lignes de votre code les tests ont exécutées.

Chaque niveau après `hello` fournit `pytest-cov`, et `pyproject.toml` définit ce qu'il faut mesurer (`[tool.coverage.run]`, `source = ["src"]`). Dans `shop` :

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

`Miss` compte les lignes qu'aucun test n'a exécutées, et `Missing` les désigne.

La ligne 14 de `src/api/deps.py` est le corps de `get_item_store`, que les tests remplacent toujours par une surcharge.

## Documentation FastAPI

<!-- fastkit:generated concepts testing -->

- [Tester](https://fastapi.tiangolo.com/tutorial/testing/)

<!-- /fastkit:generated -->

## Étape suivante

[Passer à une structure par domaines et à une base de données](migrate.md) fait passer `shop` au niveau `domain`, où les articles sont stockés dans une base de données SQL.
