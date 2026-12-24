# Niveaux et fonctionnalités

Cette page présente tout ce que `fastkit init` peut créer :

- les cinq niveaux ;
- les options de fonctionnalités et les règles qui les lient ;
- les gestionnaires de paquets ;
- les projets d'exemple.

Les tableaux proviennent du catalogue, que lisent aussi la ligne de commande et le générateur web.

[Choisir un niveau](../how-to/choose-a-level.md) et [Personnaliser les fonctionnalités](../how-to/customise-features.md) expliquent comment faire votre choix.

## Niveaux

<!-- fastkit:generated levels -->

| Niveau | Description | Template | Question sur la base de données | À lire en premier |
| --- | --- | --- | --- | --- |
| `hello` | Un seul main.py avec 3 endpoints et des données en mémoire, accompagné de ses tests. | `fastapi-hello` | Non | Lisez `main.py` de haut en bas : chaque commentaire renvoie vers la page du tutoriel FastAPI qui explique ce code. |
| `single-file` | Toute l'application dans un seul module, accompagnée de ses paramètres et de ses tests. | `fastapi-single-module` (preset `single-module`) | Oui (par défaut : None) | Lisez `src/main.py` : les paramètres, l'application et ses routes sont réunis dans un seul module. |
| `layered` | Des couches séparées : routes, CRUD, schémas et configuration centrale. | `fastapi-default` (preset `classic-layered`) | Oui (par défaut : None) | Lisez `src/main.py`, puis `src/api/routes/items.py`, `src/crud/items.py` et `src/schemas/items.py`. |
| `domain` | Un paquet par domaine, avec routeur, service et repository. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : None) | Lisez `src/app/main.py`, puis, dans `src/app/domains/items/`, `router.py`, `service.py` et `repository.py`. |
| `production` | Le niveau « Par domaines », plus PostgreSQL, Alembic, JWT, CI et Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : PostgreSQL) | Lisez `src/app/main.py`, puis `src/app/domains/items/` ; README.md décrit chaque fonctionnalité sélectionnée. |

<!-- /fastkit:generated -->

`hello` copie `fastapi-hello` tel quel et n'accepte aucune option de fonctionnalité. Chacun des autres niveaux désigne un preset, et ce preset désigne le template dont part le projet.

`production` correspond au preset `domain-starter` auquel s'ajoute une sélection fixe :

- PostgreSQL ;
- Alembic ;
- JWT ;
- Coverage ;
- logs structurés ;
- ruff ;
- GitHub Actions ;
- Docker ;
- docker-compose.

Vous pouvez modifier cette sélection à l'étape de personnalisation ou avec `--feature`.

Les fichiers de configuration de fastkit 1.x qui désignent le preset `minimal` se chargent toujours : `minimal` signifie désormais `single-module`.

## Emplacement des fichiers générés

Chaque preset place les modules que génèrent les fonctionnalités à côté du code propre au template :

| Module | `single-module` (`single-file`) | `classic-layered` (`layered`) | `domain-starter` (`domain`, `production`) |
| --- | --- | --- | --- |
| Paramètres | `src/main.py` ; `src/core/config.py` dès qu'un module généré les lit | `src/core/config.py` | `src/app/core/config.py` |
| Base de données | `src/core/database.py` | `src/core/database.py` | `src/app/core/database.py` |
| Authentification | `src/auth/` | `src/auth/` | `src/app/domains/auth/` |
| Sonde de disponibilité (readiness) (avec une base de données ou un cache Redis) | `src/features/readiness.py` | `src/features/readiness.py` | `src/app/features/readiness.py` |
| Pagination | `src/core/pagination.py` lorsque des fonctionnalités sont sélectionnées | `src/core/pagination.py` | `src/app/core/pagination.py` |

Les modules générés lisent leur configuration dans le module de paramètres, qui charge `.env`.

Avec `layered`, `domain` ou `production` et PostgreSQL, MySQL ou SQLite, l'API d'exemple `/items` enregistre ses articles dans cette base de données. Avec MongoDB ou Redis, elle conserve son propre stockage, et fastkit le signale dans une remarque et dans `README.md`.

## Outils de test et de lint

| Niveau | Dépendances de développement | Paramètres des outils |
| --- | --- | --- |
| `hello` | pytest, httpx | `[tool.pytest.ini_options]` dans `pyproject.toml` |
| `single-file` | pytest, pytest-cov, httpx, black, isort, mypy, ruff | `pyproject.toml` : pytest, coverage, black, isort, mypy et ruff |
| `layered`, `domain` | les mêmes | les mêmes, plus `scripts/lint.sh` (black, isort, `mypy src`, `ruff check`) |
| `production` | les mêmes, plus aiosqlite, httpx2 et pytest-asyncio | les mêmes |

`uv run pytest --cov` affiche la couverture à tous les niveaux qui suivent `hello`.

Lorsque vous sélectionnez des fonctionnalités, fastkit écrit aussi à la racine du projet un `conftest.py` qui définit des paramètres réservés aux tests avant que ceux-ci n'importent l'application.

## Comment les fonctionnalités sont intégrées à main.py

Chaque niveau conserve le `main.py` du template. fastkit y ajoute chaque fonctionnalité au niveau de deux lignes de commentaire :

- `# fastkit:imports` : les lignes d'import des modules générés.
- `# fastkit:routes` : une instruction par fonctionnalité. Les routeurs métier, comme les routes d'authentification, sont montés sous `settings.API_V1_PREFIX` (`/api/v1` par défaut) ; le routeur lifespan de la base de données et la sonde `/ready` sont montés à la racine.

La mise en place des middlewares, comme `setup_logging(app)` pour les logs structurés, se fait au-dessus du bloc CORS, si bien que CORS reste le middleware le plus externe.

`fastkit --debug init` affiche une ligne `Wired generated features into src/app/main.py: ...` qui liste ce que fastkit a ajouté.

## Ce que fastkit ne modifie pas

fastkit ne modifie le `main.py` d'un template qu'en ajoutant des lignes d'import et des instructions isolées au niveau des deux lignes de commentaire. Il ne réécrit ni le code du template ni son lifespan : une fonctionnalité qui doit effectuer un travail au démarrage ou à l'arrêt l'apporte dans son propre routeur.

La seule exception est `single-file` : lorsqu'un module généré a besoin des paramètres, fastkit les déplace de `src/main.py` vers `src/core/config.py` et affiche une remarque, car sinon le module importerait `src.main`.

## Fonctionnalités {#features}

<!-- fastkit:generated features -->

### Base de données

Choix de la base de données et de l'ORM. Pour choisir une option, utilisez `--database OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `PostgreSQL` | PostgreSQL avec SQLAlchemy asynchrone (asyncpg) | `asyncpg`, `sqlalchemy[asyncio]` |  | [Bases de données SQL (relationnelles)](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MySQL` | MySQL avec SQLAlchemy asynchrone (aiomysql) | `aiomysql[rsa]`, `sqlalchemy[asyncio]` |  | [Bases de données SQL (relationnelles)](https://fastapi.tiangolo.com/tutorial/sql-databases/) |
| `MongoDB` | MongoDB avec le client asynchrone de PyMongo | `pymongo>=4.13` |  | [Événements de cycle de vie](https://fastapi.tiangolo.com/advanced/events/) |
| `Redis` | Redis comme stockage clé-valeur (client asyncio de redis-py) | `redis[hiredis]` |  | [Événements de cycle de vie](https://fastapi.tiangolo.com/advanced/events/) |
| `SQLite` | Fichier SQLite avec SQLAlchemy asynchrone (aiosqlite), sans serveur | `sqlalchemy[asyncio]`, `aiosqlite` |  | [Bases de données SQL (relationnelles)](https://fastapi.tiangolo.com/tutorial/sql-databases/) |

### Authentification

Authentification et autorisation des utilisateurs. Pour choisir une option, utilisez `--feature authentication=OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `JWT` | Flux OAuth2 par mot de passe avec JWT (recommandé pour les API) | `pyjwt[crypto]`, `pwdlib[argon2]`, `email-validator`, `python-multipart` |  | [OAuth2 avec mot de passe (et hachage), Bearer avec des jetons JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `OAuth2` | OAuth2 avec authlib | `authlib`, `itsdangerous`, `httpx2` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `FastAPI-Users` | Gestion complète des utilisateurs (JWT ; bases de données SQL uniquement) | `fastapi-users[sqlalchemy]>=15.0.5,<16` |  | [OAuth2 avec mot de passe (et hachage), Bearer avec des jetons JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) |
| `Session-based` | Authentification traditionnelle par session | `itsdangerous`, `pwdlib[argon2]`, `email-validator` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |

### Tâches d'arrière-plan

Traitement des tâches d'arrière-plan. Pour choisir une option, utilisez `--feature async_tasks=OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `Celery` | Worker Celery avec Redis comme broker | `celery[redis]`, `redis[hiredis]` |  | [Tâches d'arrière-plan](https://fastapi.tiangolo.com/tutorial/background-tasks/) |
| `Dramatiq` | Worker Dramatiq avec Redis comme broker | `dramatiq[redis]`, `redis[hiredis]` |  | [Tâches d'arrière-plan](https://fastapi.tiangolo.com/tutorial/background-tasks/) |

### Tests

Framework et outils de test. Pour choisir une option, utilisez `--feature testing=OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `Basic` | pytest + httpx pour tester l'API |  | `pytest`, `pytest-asyncio`, `httpx`, `httpx2` | [Tester](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Coverage` | Basic + couverture de code |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2` | [Tester](https://fastapi.tiangolo.com/tutorial/testing/) |
| `Advanced` | Couverture + faker + factory-boy pour les fixtures |  | `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `httpx2`, `faker`, `factory-boy` | [Tester](https://fastapi.tiangolo.com/tutorial/testing/) |

### Mise en cache

Mise en cache des réponses et des données. Pour choisir une option, utilisez `--feature caching=OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `Redis` | Mise en cache des réponses dans Redis (fastapi-cache2) | `redis[hiredis]`, `fastapi-cache2`, `jinja2` |  | [Documentation](https://github.com/long2ice/fastapi-cache) |

### Supervision

Supervision et journalisation de l'application. Pour choisir une option, utilisez `--feature monitoring=OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `Loguru` | Journalisation enrichie avec Loguru | `loguru` |  | [Documentation](https://loguru.readthedocs.io/en/stable/) |
| `OpenTelemetry` | Traçage distribué et métriques | `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi`, `opentelemetry-exporter-otlp-proto-http` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Prometheus` | Instrumentation de métriques Prometheus | `prometheus-client`, `prometheus-fastapi-instrumentator` |  | [Documentation](https://github.com/trallnag/prometheus-fastapi-instrumentator) |

### Utilitaires

Utilitaires et middlewares supplémentaires. Pour choisir une option, utilisez `--feature utilities=OPTION` ; séparez plusieurs options par des virgules.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `CORS` | Inclus dans chaque projet. |  |  | [CORS (Partage des ressources entre origines)](https://fastapi.tiangolo.com/tutorial/cors/) |
| `Rate-Limiting` | Limitation du débit de l'API par client (limits) | `limits>=3.4` |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |
| `Pagination` | Inclus dans chaque projet. |  |  | [Paramètres de requête](https://fastapi.tiangolo.com/tutorial/query-params/) |
| `WebSocket` | Exemple d'endpoint WebSocket (websockets) | `websockets` |  | [WebSockets](https://fastapi.tiangolo.com/advanced/websockets/) |

### Migrations

Migrations du schéma de la base de données. Pour choisir une option, utilisez `--feature migrations=OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `Alembic` | alembic.ini + alembic/env.py asynchrone + scripts/migrate.sh | `alembic` |  | [Documentation](https://alembic.sqlalchemy.org/en/latest/) |

### Outils de développement

Outils de développement et configuration de la CI. Pour choisir une option, utilisez `--feature tooling=OPTION` ; séparez plusieurs options par des virgules.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `ruff` | Configuration ruff + ruff-format dans pyproject.toml (remplace black/isort) |  | `ruff` | [Documentation](https://docs.astral.sh/ruff/) |
| `pre-commit` | .pre-commit-config.yaml |  | `pre-commit` | [Documentation](https://pre-commit.com/) |
| `github-actions` | .github/workflows/test.yml (Python 3.12) |  |  | [Documentation](https://docs.github.com/en/actions) |
| `devcontainer` | .devcontainer/devcontainer.json |  |  | [Documentation](https://containers.dev/) |
| `makefile` | Makefile avec install/test/lint/format/run |  |  | [Documentation](https://www.gnu.org/software/make/manual/make.html) |

### Journalisation

Format des logs de l'application. Pour choisir une option, utilisez `--feature logging=OPTION`.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `structured` | Logs JSON + middleware de corrélation X-Request-ID (bibliothèque standard uniquement) |  |  | [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/) |

### Déploiement

Fichiers de déploiement en conteneur. Pour choisir une option, utilisez `--feature deployment=OPTION` ; séparez plusieurs options par des virgules.

| Option | Résumé | Paquets d'exécution | Paquets de développement | En savoir plus |
| --- | --- | --- | --- | --- |
| `Docker` | Génère un Dockerfile |  |  | [FastAPI dans des conteneurs - Docker](https://fastapi.tiangolo.com/deployment/docker/) |
| `docker-compose` | Génère docker-compose.yml (inclut Docker) |  |  | [FastAPI dans des conteneurs - Docker](https://fastapi.tiangolo.com/deployment/docker/) |

<!-- /fastkit:generated -->

## Règles

<!-- fastkit:generated rules -->

- Choisir `FastAPI-Users` dans « Authentification » nécessite `PostgreSQL`, `MySQL` ou `SQLite` dans « Base de données ».
- Choisir `docker-compose` dans « Déploiement » sélectionne aussi `Docker` dans « Déploiement ».
- Choisir `PostgreSQL` ou `MySQL` dans « Base de données » ajoute `aiosqlite` (pour le développement).
- Avec `Redis` dans « Mise en cache » et `Celery` ou `Dramatiq` dans « Tâches d'arrière-plan » : Redis sera utilisé à la fois pour le cache et pour la file de tâches (dépendance partagée).

<!-- /fastkit:generated -->

## Gestionnaires de paquets

<!-- fastkit:generated package-managers -->

| Gestionnaire de paquets | Fichier de dépendances | Description |
| --- | --- | --- |
| `pip` | `requirements.txt` | Gestionnaire de paquets standard de Python |
| `uv` | `pyproject.toml` | Gestionnaire de paquets Python rapide |
| `pdm` | `pyproject.toml` | Gestion moderne des dépendances Python |
| `poetry` | `pyproject.toml` | Gestion des dépendances et empaquetage Python |

<!-- /fastkit:generated -->

## Projets d'exemple

<!-- fastkit:generated examples -->

| Template | Description | À lire en premier |
| --- | --- | --- |
| `fastapi-custom-response` | API asynchrone de gestion d'articles avec un système de réponses personnalisé | Lisez `src/main.py`, puis `src/helper/responses.py` et `src/api/routes/items.py` pour voir la structure de l'enveloppe de réponse. |
| `fastapi-auth-jwt` | FastAPI avec authentification JWT | Lisez `src/app/main.py`, puis `src/app/domains/auth/` et `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI avec SQLModel | Lisez `src/app/main.py`, puis `src/app/domains/items/` et `src/app/db/session.py` ; le README explique comment passer à PostgreSQL ou à MySQL. |
| `fastapi-mcp` | Projet FastAPI avec MCP | Lisez `src/main.py`, puis `src/mcp_server/router.py` et `src/auth/`. |
| `fastapi-llm-agent` | Projet FastAPI avec un agent LLM | Lisez `src/app/main.py`, puis `src/app/api/chat.py` et `src/app/llm/agent.py`. |
| `fastapi-report-worker` | Worker FastAPI avec SQLite pour les rapports | Lisez `src/main.py`, puis `src/worker.py`. |

<!-- /fastkit:generated -->

## Concepts FastAPI {#fastapi-concepts}

<!-- fastkit:generated concepts -->

- [Démarrer](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [Paramètres de chemin](https://fastapi.tiangolo.com/tutorial/path-params/)
- [Paramètres de requête](https://fastapi.tiangolo.com/tutorial/query-params/)
- [Corps de la requête](https://fastapi.tiangolo.com/tutorial/body/)
- [Modèle de réponse - Type de retour](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Code d'état de la réponse](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [Gérer les erreurs](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Dépendances](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Utiliser des dépendances avec yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Créer des applications plus grandes - Plusieurs fichiers](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Paramètres et variables d'environnement](https://fastapi.tiangolo.com/advanced/settings/)
- [Événements de cycle de vie](https://fastapi.tiangolo.com/advanced/events/)
- [Bases de données SQL (relationnelles)](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [OAuth2 avec mot de passe (et hachage), Bearer avec des jetons JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [CORS (Partage des ressources entre origines)](https://fastapi.tiangolo.com/tutorial/cors/)
- [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/)
- [Tester](https://fastapi.tiangolo.com/tutorial/testing/)
- [Tâches d'arrière-plan](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)
- [FastAPI dans des conteneurs - Docker](https://fastapi.tiangolo.com/deployment/docker/)
- [Concurrence et async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->
