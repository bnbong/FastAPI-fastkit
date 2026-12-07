# Passer à une structure par domaines et à une base de données

Sur cette page, vous faites passer `shop` au niveau `domain`, où les articles sont stockés dans une base de données SQL.

Vous apprenez :

- comment FastAPI travaille avec une base de données SQL asynchrone par l'intermédiaire de SQLAlchemy
- comment une dépendance avec `yield` donne à chaque requête une session de base de données et la libère ensuite
- ce que sont les événements lifespan
- comment un paquet de domaine répartit une ressource entre routeur, service et repository

Vous utilisez aussi :

- l'option `--database` de fastkit
- l'option de migrations Alembic
- les sections « Selected features » du README généré
- `fastkit addroute` dans un projet par domaines

## Un nouveau projet au niveau suivant

fastkit ne convertit pas un projet vers un autre niveau. Vous créez un nouveau projet et vous y déplacez votre propre code.

Faites-le dans un autre dossier que celui du projet `shop` par couches, car le nouveau projet s'appelle lui aussi `shop` :

```console
$ fastkit init --level domain --name shop --database SQLite --feature migrations=Alembic --no-venv -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage; Migrations: Alembic                     │
...
```

SQLite garde toute la base de données dans un seul fichier et n'a besoin d'aucun serveur : elle convient donc au développement.

L'option Alembic ajoute les migrations de base de données. `Testing: Coverage` est la configuration de test avec `pytest-cov` dont dispose chaque niveau après `hello`.

Le fichier `README.md` consacre à chacune une section sous « Selected features » :

- ce qu'elle fait
- les fichiers qu'elle a ajoutés
- les paramètres qu'elle lit

Voici les nouveaux fichiers :

```console
$ cd shop
$ find src alembic -type f -not -name '__init__.py' | sort
alembic/env.py
alembic/script.py.mako
alembic/versions/182fb3ba8f64_initial.py
...
src/app/core/database.py
...
src/app/domains/items/models.py
src/app/domains/items/repository.py
src/app/domains/items/router.py
src/app/domains/items/schemas.py
src/app/domains/items/service.py
src/app/features/readiness.py
src/app/main.py
```

## Un domaine : les articles

Un paquet de domaine regroupe dans un même dossier tout ce qui concerne une ressource. Dans `src/app/domains/items/` :

- `router.py` gère le HTTP
- `service.py` contient les règles
- `repository.py` exécute le SQL
- `models.py` décrit la table
- `schemas.py` décrit le JSON

Le routeur obtient le service par une dépendance, `get_item_service(session: SessionDep)`, qui enveloppe la session de base de données de la requête dans un `ItemRepository`, puis enveloppe ce repository dans un `ItemService`.

Le service lève sa propre erreur lorsqu'un article est introuvable, et le routeur la convertit en 404.

Les handlers sont définis avec `async def` et attendent la base de données avec `await` : pendant qu'une requête attend la base de données, le serveur traite d'autres requêtes.

Le repository est le seul endroit qui contient du SQL :

```python title="src/app/domains/items/repository.py"
    async def add(self, name: str, price: float, in_stock: bool = True) -> Item:
        """Store a new item and commit; the database hands out its id."""
        item = Item(name=name, price=price, in_stock=in_stock)
        self.session.add(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item
```

## La session de base de données

Le moteur de SQLAlchemy maintient un pool de connexions à la base de données. Une session emprunte une connexion le temps d'une unité de travail.

`src/app/core/database.py` crée le moteur et les sessions, et remet une session à chaque requête :

```python title="src/app/core/database.py"
# A dependency with `yield` gives the endpoint a session and closes it afterwards.
# https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/
async def get_db() -> AsyncIterator[AsyncSession]:
    """Yield one session per request and roll it back if the request fails."""
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


#: ``session: SessionDep`` in an endpoint or service dependency signature.
SessionDep = Annotated[AsyncSession, Depends(get_db)]


# A lifespan runs its code after `yield` once, when the application shuts down.
# https://fastapi.tiangolo.com/advanced/events/
@asynccontextmanager
async def engine_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Dispose of the connection pool when the application shuts down."""
    try:
        yield
    finally:
        await engine.dispose()
```

FastAPI exécute une dépendance avec `yield` dans cet ordre :

1. Il exécute la dépendance jusqu'au `yield`.
2. Il transmet la valeur produite à l'endpoint.
3. Il exécute le reste après la réponse.

Ici, ce reste annule le travail que la session n'a pas encore validé lorsqu'une exception remonte, et `async with` ferme toujours la session.

Ce retour arrière n'annule pas une requête entière : chaque méthode du repository valide sa propre modification (`await self.session.commit()`), et ce qui a été validé le reste.

Un lifespan fonctionne de la même manière pour l'application entière : le code placé avant `yield` s'exécute au démarrage, et le code placé après à l'arrêt. `src/app/main.py` ajoute ce lifespan avec `app.include_router(database_lifespan)`.

L'URL de la base de données provient du paramètre `DATABASE_URL`, dont la valeur par défaut est `sqlite+aiosqlite:///./app.db`.

## Créer les tables

Alembic crée et modifie les tables à l'aide de scripts de migration placés dans `alembic/versions/`. Le premier script crée la table `items` :

```console
$ uv sync -q
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl SQLiteImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
```

Quand vous modifierez un modèle plus tard, la section Alembic du README montre comment enregistrer la modification : `alembic revision --autogenerate -m "add orders"`.

!!! warning "Relire les révisions générées automatiquement"
    Une révision générée automatiquement n'est qu'un brouillon : relisez-la et testez-la avant de l'exécuter sur des données réelles, car Alembic interprète mal certaines modifications (une colonne renommée, par exemple, apparaît comme une colonne supprimée suivie d'une nouvelle colonne).

## Les articles survivent à un redémarrage

1. Démarrez le serveur avec `uv run uvicorn src.app.main:app`.
2. Dans un second terminal, créez un article :

    ```console
    $ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Lamp", "price": 25.5}'
    {"id":1,"name":"Lamp","price":25.5,"in_stock":true}
    ```

3. Arrêtez le serveur avec Ctrl+C.
4. Redémarrez-le.
5. Listez les articles. La lampe est toujours là, et `/ready` répond `ok` parce que la base de données répond :

    ```console
    $ curl -s http://127.0.0.1:8000/api/v1/items
    {"items":[{"id":1,"name":"Lamp","price":25.5,"in_stock":true}],"total":1,"limit":20,"offset":0}
    $ curl -s http://127.0.0.1:8000/ready
    {"status":"ok"}
    ```

## Reprendre les utilisateurs

`fastkit addroute` fonctionne aussi dans un projet par domaines et y crée un paquet de domaine :

```console
$ fastkit addroute users .
...
Files to create (7):
  + src/app/domains/users/__init__.py
...
  + tests/test_users.py
Files to modify (1):
  ~ src/app/api/router.py
Note: users keeps its records in memory (src/app/domains/users/repository.py); src/app/domains/items/ shows the SQL-backed version (model, repository, service and router); an Alembic revision in alembic/versions/ creates its table.

Do you want to add route 'users' to the current project? [Y/n]: y
...
```

Pour donner une table à `users`, prenez pour modèle les fichiers du domaine `items` que cite la note.

Le test que vous avez écrit dans [Tester l'application](test.md) se transpose avec de nouveaux imports, car ici les endpoints obtiennent un `UserService` par `get_user_service`.

Modifiez les lignes suivantes. Le reste du fichier ne change pas, et les 91 tests réussissent :

```python title="tests/test_users_override.py"
from src.app.domains.users.repository import UserRepository
from src.app.domains.users.router import get_user_service
from src.app.domains.users.service import UserService
from src.app.main import app
# ...
    app.dependency_overrides[get_user_service] = lambda: UserService(repository)
```

## Passer à PostgreSQL

PostgreSQL est un serveur de base de données : il vous faut donc en faire tourner un, par exemple dans Docker.

Installez ensuite son pilote asynchrone, `asyncpg`, et faites pointer `DATABASE_URL` vers le serveur :

```console
$ docker run -d --name shop-db -e POSTGRES_USER=shop -e POSTGRES_PASSWORD=shop -e POSTGRES_DB=shop -p 5432:5432 postgres:16-alpine
0acce6b1c7b75671fb3d42ef3bd279825c9a256825131db2a0bc70b0206b3ba0
$ uv add asyncpg
...
 + asyncpg==0.32.0
```

Ajoutez la ligne `DATABASE_URL=postgresql+asyncpg://shop:shop@localhost:5432/shop` dans `.env`. L'URL a la forme `postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DATABASE`.

!!! note "Les lignes de SQLite restent sur place"
    `alembic upgrade head` crée les tables dans la nouvelle base, qui est vide. Les lignes du fichier SQLite `app.db` ne sont pas copiées.

Créez les tables, redémarrez le serveur et créez un article :

```console
$ uv run alembic upgrade head
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 182fb3ba8f64, initial revision
$ curl -s -X POST http://127.0.0.1:8000/api/v1/items -H "Content-Type: application/json" -d '{"name": "Desk", "price": 120}'
{"id":1,"name":"Desk","price":120.0,"in_stock":true}
$ docker exec shop-db psql -U shop -c "SELECT * FROM items;"
 id | name | price | in_stock
----+------+-------+----------
  1 | Desk |   120 | t
(1 row)
```

Aucune ligne de code Python n'a changé. Les tests s'exécutent toujours sur une base de données SQLite en mémoire (le fichier `conftest.py` à la racine du projet la configure avant l'import de l'application) : `uv run pytest` n'a donc besoin d'aucun serveur.

Quand vous avez terminé, `docker rm -f -v shop-db` supprime le conteneur et ses données.

## Documentation FastAPI

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [Bases de données SQL (relationnelles)](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [Utiliser des dépendances avec yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Événements de cycle de vie](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## Étape suivante

[Déployer en production](deploy.md) crée `shop` au niveau `production`, avec la connexion des utilisateurs, des logs structurés et des conteneurs.
