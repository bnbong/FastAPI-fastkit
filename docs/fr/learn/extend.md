# Étendre l'application

Sur cette page, vous ajoutez une ressource `/users` à `shop` : d'abord à la main dans l'unique fichier `main.py`, puis dans un projet `layered` avec `fastkit addroute`.

Vous apprenez :

- comment FastAPI découpe une application en routeurs (`APIRouter` et `include_router`)
- comment les dépendances (`Depends`) fournissent des objets aux endpoints
- comment les paramètres proviennent des variables d'environnement et de `.env`
- à quoi sert le middleware CORS

## Ajouter /users à la main

Le moyen le plus rapide d'ajouter un endpoint est d'en copier un qui fonctionne.

Dans le projet `hello` créé dans [Générer l'application](generate.md), copiez les modèles `Item` et les deux endpoints des articles à la fin de `main.py`, puis renommez-les pour les utilisateurs :

```python title="main.py"
class User(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)


class StoredUser(User):
    id: int


users: dict[int, StoredUser] = {}


@app.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(user: User) -> StoredUser:
    stored = StoredUser(id=len(users) + 1, **user.model_dump())
    users[stored.id] = stored
    return stored


@app.get("/users/{user_id}")
async def read_user(user_id: int) -> StoredUser:
    if user_id not in users:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    return users[user_id]
```

Dans `tests/test_main.py` :

1. Remplacez l'import par `from main import app, items, users`.
2. Ajoutez `users.clear()` après chaque `items.clear()` dans la fixture `empty_store`.
3. Ajoutez deux tests à la fin du fichier :

    ```python title="tests/test_main.py"
    ADA = {"name": "Ada", "email": "ada@example.com"}


    def test_create_user_returns_it_with_a_new_id() -> None:
        response = client.post("/users", json=ADA)
        assert response.status_code == 201
        assert response.json() == {**ADA, "id": 1}


    def test_read_user_that_does_not_exist() -> None:
        response = client.get("/users/42")
        assert response.status_code == 404
        assert response.json() == {"detail": "User not found"}
    ```

4. Lancez les tests :

    ```console
    $ uv run pytest -q
    ............                                                             [100%]
    12 passed in 0.31s
    ```

## Quand un seul fichier ne suffit plus

`fastkit addroute` ajoute une ressource à votre place, mais il lui faut des paquets dans lesquels placer les nouveaux modules. Dans le projet `hello`, la commande refuse d'ajouter la ressource et explique pourquoi :

```console
$ fastkit addroute users .
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ This project keeps its whole application in main.py, so there is no   │
│ package to add route modules to. Add the endpoint to main.py by hand,    │
│ next to the existing ones (copy one endpoint and its test), or create a  │
│ project at a later level with `fastkit init --level layered` (`fastkit   │
│ list-templates` lists the templates).                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

Le niveau `layered` répartit l'application en paquets :

- les routes
- l'accès aux données (`crud`)
- les schémas
- les paramètres centraux

fastkit ne convertit pas un projet vers un autre niveau : créez donc un nouveau projet en dehors du dossier du projet `hello` (aucun dossier `shop` ne doit encore exister à cet endroit). `-y` accepte toutes les valeurs par défaut sans poser de question :

```console
$ fastkit init --level layered --name shop -y
...
$ cd shop
$ find src -name '*.py' -not -name '__init__.py' | sort
src/api/api.py
src/api/deps.py
src/api/routes/items.py
src/core/config.py
src/core/pagination.py
src/core/responses.py
src/crud/items.py
src/main.py
src/schemas/items.py
```

Les articles sont désormais stockés dans le fichier `src/mocks/mock_items.json`, si bien qu'ils survivent à un redémarrage, et chaque endpoint se trouve sous `/api/v1`, comme `/api/v1/items`.

## Routeurs et dépendances

Un `APIRouter` est un groupe de chemins d'accès que vous écrivez dans un module à part, avec `@router.get(...)` au lieu de `@app.get(...)`.

`src/api/routes/items.py` en crée un avec `APIRouter(prefix="/items", tags=["items"])`. Le préfixe et le tag s'appliquent à chacun de ses endpoints.

`include_router` ajoute les endpoints d'un routeur à un autre routeur ou à l'application. `src/api/api.py` rassemble le routeur de chaque ressource :

```python title="src/api/api.py"
# One APIRouter collects the routers of every module; main.py mounts it once.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items.router)
# fastkit:routes
```

`src/main.py` le monte ensuite une seule fois avec `app.include_router(api_router, prefix=settings.API_V1_PREFIX)`.

!!! note "Conserver les commentaires marqueurs"
    Dans les deux fichiers, les commentaires `# fastkit:imports` et `# fastkit:routes` marquent l'endroit où `fastkit addroute` ajoute ses lignes. Conservez-les.

Une dépendance est une fonction que FastAPI appelle avant votre endpoint. L'endpoint reçoit ce qu'elle renvoie.

Vous la déclarez avec `Depends(...)`, et un alias `Annotated` permet à tous les endpoints de la réutiliser :

```python title="src/api/deps.py"
def get_item_store() -> ItemStore:
    """Return the item store (tests override this dependency)."""
    return item_store
# ...
ItemStoreDep = Annotated[ItemStore, Depends(get_item_store)]
```

Chaque endpoint des articles déclare `store: ItemStoreDep`, comme dans `def get_item(item_id: int, store: ItemStoreDep) -> ItemRead`.

Comme aucun endpoint ne crée lui-même le stockage des articles, les tests peuvent remplacer `get_item_store` par un stockage qui leur est propre ([Tester l'application](test.md) montre comment faire).

## Paramètres et CORS

Les paramètres sont des valeurs qui changent d'une machine à l'autre, comme une clé secrète ou les origines autorisées. Une classe `BaseSettings` de pydantic-settings lit chaque champ dans la variable d'environnement du même nom ou dans le fichier `.env`, et utilise sinon la valeur par défaut :

```python title="src/core/config.py"
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
    )
```

fastkit a écrit `.env` avec une `SECRET_KEY` unique. Git ignore `.env`, et `.env.example` liste tous les paramètres pour la personne qui reprendra le projet.

L'un d'eux est `BACKEND_CORS_ORIGINS`. Lorsqu'une page web d'une autre origine (schéma, hôte et port) appelle l'API, le navigateur lit les en-têtes CORS de l'API et décide si la page a le droit de lire la réponse.

Le middleware CORS envoie ces en-têtes pour les origines que vous indiquez, par exemple `BACKEND_CORS_ORIGINS=http://localhost:3000` dans `.env`. `src/main.py` ne l'installe que si la liste n'est pas vide.

!!! warning "CORS n'est pas un mécanisme d'authentification"
    CORS n'est pas un mécanisme d'authentification : il n'empêche pas d'autres clients, comme `curl` ou un autre serveur, d'appeler l'API.

## Ajouter les utilisateurs avec fastkit

`--dry-run` liste ce que `fastkit addroute` écrirait ; `--diff` affiche en plus chaque modification :

```console
$ fastkit addroute users . --dry-run
...
Files to create (4):
  + src/api/routes/users.py
  + src/crud/users.py
  + src/schemas/users.py
  + tests/test_users.py
Files to modify (2):
  ~ src/api/deps.py
  ~ src/api/api.py
...
```

Relancez la commande sans `--dry-run` et confirmez.

Sous `/api/v1/users`, la nouvelle ressource propose les endpoints suivants, avec des tests pour chacun d'eux :

- une liste paginée
- la création (201)
- la lecture
- le remplacement (PUT)
- la mise à jour (PATCH)
- la suppression (204)

Ses schémas commencent par un champ `name` et un champ `description`. Modifiez `src/schemas/users.py` pour y mettre vos propres champs.

`src/api/api.py` reçoit l'import du routeur et la ligne `include_router` sous les deux marqueurs.

`src/api/deps.py` reçoit le nouvel alias de dépendance, que `src/api/routes/users.py` importe :

```python title="src/api/deps.py"
from src.crud.users import UserRepository, get_user_repository
# ...
UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
```

`uv run pytest -q` indique maintenant `91 passed` : les 74 tests fournis avec le projet et 17 nouveaux tests dans `tests/test_users.py`.

Entre `hello` et `layered` se trouve le niveau `single-file` : toute l'application tient dans un seul fichier `src/main.py`, et le projet comprend aussi les paramètres et les tests. À ce niveau, `fastkit addroute` ajoute les paquets `api`, `crud`, `schemas` et `core` autour de `src/main.py` la première fois que vous l'utilisez.

## Documentation FastAPI

<!-- fastkit:generated concepts bigger-applications,dependencies,settings,cors -->

- [Créer des applications plus grandes - Plusieurs fichiers](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Dépendances](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Paramètres et variables d'environnement](https://fastapi.tiangolo.com/advanced/settings/)
- [CORS (Partage des ressources entre origines)](https://fastapi.tiangolo.com/tutorial/cors/)

<!-- /fastkit:generated -->

## Étape suivante

[Tester l'application](test.md) parcourt les tests du projet `layered` et en écrit un nouveau.
