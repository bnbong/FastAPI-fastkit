# Projets générés

Cette page décrit ce que partagent tous les projets que crée `fastkit init` :

- l'API HTTP qu'ils servent ;
- leurs paramètres ;
- leurs fichiers de dépendances ;
- le bloc de métadonnées que lisent les autres commandes `fastkit` ;
- les commentaires que fastkit laisse dans le code.

La page [Niveaux et fonctionnalités](levels-and-features.md) indique où chaque niveau place ses fichiers.

## API HTTP {#http-api}

Les niveaux `layered`, `domain` et `production` servent la même API d'exemple, et chaque ressource qu'ajoute `fastkit addroute` suit les mêmes règles. Voici les routes d'un projet `domain` :

| Méthode et chemin | Succès | Erreurs |
| --- | --- | --- |
| `GET /health` | 200 `{"status": "ok"}` | |
| `GET /api/v1/items?limit=&offset=` | 200, une page d'articles | 422 |
| `POST /api/v1/items` | 201 avec un en-tête `Location` | 422 |
| `GET /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PUT /api/v1/items/{item_id}` | 200 | 404, 422 |
| `PATCH /api/v1/items/{item_id}` | 200 | 404, 422 |
| `DELETE /api/v1/items/{item_id}` | 204, corps vide | 404, 422 |

Les règles qui sous-tendent ce tableau :

- Les routes métier se trouvent sous le préfixe défini par le paramètre `API_V1_PREFIX`, `/api/v1` par défaut. Les chemins ne se terminent pas par une barre oblique.
- `GET /health` se trouve à la racine et répond sans authentification et sans accéder à une base de données.
- Avec une base de données ou un cache Redis, `GET /ready` est ajouté à la racine. Il répond 200 `{"status": "ok"}`, ou 503 `{"status": "unavailable"}` lorsqu'une vérification échoue ou dure plus de 2 secondes.
- Les endpoints de liste acceptent `limit` (de 1 à 100, 20 par défaut) et `offset` (0 ou plus) et renvoient `{"items": [...], "total": 0, "limit": 20, "offset": 0}`. Une valeur hors limites entraîne une réponse 422 ; elle n'est pas ramenée dans l'intervalle autorisé.
- `POST` répond 201 avec un en-tête `Location` qui contient l'URL complète du nouvel article.
- `PUT` remplace l'article et accepte le même corps que `POST`. `PATCH` modifie uniquement les champs que vous envoyez.
- `DELETE` répond 204 avec un corps vide.
- Lorsque l'article n'existe pas, la réponse est un 404 avec `{"detail": "Item not found"}`. Chaque réponse 401 porte un en-tête `WWW-Authenticate`.
- Les corps des requêtes et des réponses utilisent les schémas `ItemCreate` (`POST`, `PUT`), `ItemUpdate` (`PATCH`) et `ItemRead` (réponses). La réponse de liste est de type `Page[ItemRead]`.

Les champs d'un article varient selon le niveau. Les articles de `layered` ont les champs `name`, `description`, `price` et `category` ; ceux de `domain` et de `production` ont `name`, `price` et `in_stock`.

`production` ajoute :

- `POST /api/v1/auth/register` ;
- `POST /api/v1/auth/token` (données de formulaire) ;
- `GET /api/v1/users/me` ;
- `GET /api/v1/users/{user_id}`.

Deux niveaux sont plus petits. `hello` sert `GET /`, `POST /items` (201, sans en-tête `Location`) et `GET /items/{item_id}` (404 si l'article n'existe pas) depuis un seul `main.py`, sans préfixe et sans `/health`. `single-file` sert `GET /` et `GET /health` jusqu'à ce que vous ajoutiez des routes.

## Paramètres

Chaque niveau, sauf `hello`, possède un seul module de paramètres, construit avec pydantic-settings :

- `src/main.py` ou `src/core/config.py` avec `single-file` ;
- `src/core/config.py` avec `layered` ;
- `src/app/core/config.py` avec `domain` et `production`.

Ce module lit d'abord les variables d'environnement, puis `.env`.

- `.env.example` est la copie que vous pouvez partager, avec des valeurs fictives et un commentaire pour chaque paramètre.
- `.env` est créé par fastkit à partir de `.env.example`, avec une `SECRET_KEY` unique. `.gitignore` exclut `.env` et `.env.*` de git, mais y laisse entrer `.env.example`.
- `ENVIRONMENT` vaut `development`, `staging` ou `production` (`development` par défaut).
- Avec `ENVIRONMENT=staging` ou `production`, l'application refuse de démarrer lorsque `SECRET_KEY` n'est pas définie explicitement, contient une valeur d'exemple publique comme `changethis` ou fait moins de 32 octets. En `development`, une valeur d'exemple affiche seulement un avertissement.
- `BACKEND_CORS_ORIGINS` liste les origines de navigateur autorisées à appeler l'API, séparées par des virgules ou sous forme de liste JSON. Sans origine, le middleware CORS n'est pas installé ; avec `*`, les informations d'identification (credentials) sont désactivées.

Voici ce refus avec une clé trop courte, dans un projet `domain` :

```console
$ ENVIRONMENT=production SECRET_KEY=short uv run python -c "import src.app.core.config"
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti..., 'SECRET_KEY': 'short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## Fichiers de dépendances

Chaque projet déclare ses dépendances sous deux formes, si bien qu'il fonctionne avec tous les gestionnaires de paquets :

- `pyproject.toml` : `[project].dependencies` contient les paquets d'exécution, et le groupe de dépendances `dev` (`[dependency-groups]`) contient les outils de test et de lint. Avec `layered`, `domain` et `production`, ces mêmes outils figurent aussi sous `[project.optional-dependencies] dev`.
- `requirements.txt` contient uniquement les paquets d'exécution ; c'est ce fichier qu'installe un `Dockerfile`. `requirements-dev.txt` commence par `-r requirements.txt` et ajoute les outils.

`uv sync`, `pdm install` et `poetry install` lisent `pyproject.toml` ; avec pip, vous lancez `pip install -r requirements-dev.txt`. Le `README.md` du projet donne les commandes du gestionnaire de paquets que vous avez choisi.

## Paramètres des tests et des outils

Tous les paramètres des outils se trouvent dans `pyproject.toml` ; il n'y a ni `pytest.ini` ni `setup.cfg`. `[tool.pytest.ini_options]` configure pytest à tous les niveaux.

À partir de `single-file` :

- grâce à `[tool.coverage.run]` et `[tool.coverage.report]`, `pytest --cov` mesure le code de `src/` et liste les lignes que les tests n'ont jamais exécutées ;
- `[tool.black]`, `[tool.isort]`, `[tool.mypy]` et `[tool.ruff]` configurent les outils de lint.

Dans un projet `layered` :

```console
$ uv run pytest --cov -q
...
TOTAL                          232      4    98%
============================== 74 passed in 1.13s ==============================
```

Avec une base de données SQL, `[tool.coverage.run]` définit aussi `concurrency = ["greenlet", "thread"]`, afin que la couverture compte les lignes exécutées après une requête de base de données attendue avec `await`.

## Le bloc `[tool.fastapi-fastkit]` {#the-fastapi-fastkit-block}

`pyproject.toml` se termine par un bloc qui enregistre la manière dont le projet a été créé. Celui-ci provient d'un projet `production` :

```toml title="pyproject.toml"
[tool.fastapi-fastkit]
managed = true
version = "2.0.0"
template = "fastapi-domain-starter"
preset = "domain-starter"
package_manager = "uv"
app_module = "src.app.main:app"
features = ["database:PostgreSQL", "authentication:JWT", "testing:Coverage", "migrations:Alembic", "logging:structured", "tooling:ruff", "tooling:github-actions", "deployment:Docker", "deployment:docker-compose"]
```

| Clé | Signification |
| --- | --- |
| `managed` | Indique que le dossier est un projet fastkit. `fastkit addroute`, `fastkit doctor` et `fastkit deleteproject` vérifient sa présence. |
| `version` | La version de fastkit qui a créé le projet. |
| `template` | Le template dont le projet est parti. |
| `preset` | Le preset du niveau ; absent avec `hello`. |
| `package_manager` | Le gestionnaire de paquets pour lequel le projet a été configuré ; `fastkit runserver` l'utilise dans les commandes qu'il affiche lorsque `.venv` est absent. |
| `app_module` | L'application que sert `fastkit runserver` (`main:app` avec `hello`, `src.main:app` avec `single-file` et `layered`). |
| `features` | Les options sélectionnées, sous la forme `axis:option` ; vide si aucune fonctionnalité n'a été sélectionnée. |

La `description` de la section `[project]` commence elle aussi par `[FastAPI-fastkit templated]`.

Conservez le bloc de métadonnées lorsque vous modifiez `pyproject.toml` : sans lui, `fastkit doctor` a besoin de `--force` et ignore les vérifications qui s'en servent.

## La liste « Next steps » dans README.md

Chaque `README.md` généré contient les étapes « Next steps » que `fastkit init` affiche à la fin, rédigées pour un projet que l'on vient de cloner :

- pas de `cd` ;
- une étape qui crée l'environnement ;
- uvicorn pour démarrer le serveur.

Ces étapes « Next steps » se trouvent entre deux lignes de commentaire :

```markdown
<!-- fastkit:next-steps:start -->
## Next steps
...
<!-- fastkit:next-steps:end -->
```

Lorsque vous sélectionnez des fonctionnalités, le bloc contient aussi une section « Selected features » avec un titre par option (par exemple `### Database: PostgreSQL`) :

- ce que l'option ajoute ;
- ses fichiers ;
- ses paramètres ;
- un lien vers la documentation.

Le texte situé en dehors des deux lignes de commentaire vous appartient ; lorsque fastkit réécrit le README, il remplace uniquement ce qui se trouve entre elles.

## Commentaires de concept

Dans un projet créé à partir d'un niveau, le code du template et le code qu'ajoutent les fonctionnalités expliquent chaque construction FastAPI à l'endroit où elle apparaît pour la première fois, avec un commentaire de deux lignes : une phrase, puis l'adresse de la page de la documentation FastAPI qui la traite.

```python title="src/main.py"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

Les templates d'exemple ne contiennent pas ces commentaires ; le guide pratique consacré aux projets d'exemple liste les concepts que chacun d'eux illustre.

Un projet contient au plus un commentaire par concept, et les adresses proviennent de la liste [Concepts FastAPI](levels-and-features.md#fastapi-concepts). Le code qu'écrit `fastkit addroute` ne contient aucun commentaire de concept.

## Lignes de commentaire dans main.py

Les templates marquent deux emplacements dans `main.py`, ainsi que dans le module de routeur qui regroupe les routeurs des ressources (`src/api/api.py` avec `layered`, `src/app/api/router.py` avec `domain` et `production`) :

```python title="src/app/api/router.py"
from src.app.domains.items import router as items_router

# fastkit:imports

# One APIRouter collects every domain's router; main.py mounts it under the prefix.
# https://fastapi.tiangolo.com/tutorial/bigger-applications/
api_router = APIRouter()
api_router.include_router(items_router.router)
# fastkit:routes
```

`fastkit init` ajoute à ces lignes les imports et les enregistrements de routeurs des fonctionnalités sélectionnées, et `fastkit addroute` y ajoute ceux d'une nouvelle ressource.

Laissez ces deux lignes en place lorsque vous modifiez ces fichiers.

Dans un projet `single-file`, `src/main.py` contient aussi `# fastkit:settings-start` et `# fastkit:settings-end` autour des paramètres, que fastkit déplace vers `src/core/config.py` lorsqu'un module généré en a besoin.
