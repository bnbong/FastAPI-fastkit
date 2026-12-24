# Partir d'un projet d'exemple

En plus des cinq niveaux, fastkit fournit six projets d'exemple. Chacun illustre un seul sujet dans une API fonctionnelle accompagnée de ses tests.

`fastkit init --template <name>` en copie un tel quel ; vous ne pouvez pas y ajouter de fonctionnalités.

Chaque section ci-dessous indique :

- ce que montre l'exemple
- comment le créer
- quels endpoints il expose
- ce qu'il lui faut pour s'exécuter

Le `README.md` du projet entre dans les détails.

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

Les listes d'endpoints proviennent du `/openapi.json` de chaque projet, démarré avec `uv run uvicorn` juste après `uv sync`.

Chaque exemple répond aussi à `GET /health` avec `{"status":"ok"}`, que les tableaux omettent.

## fastapi-custom-response {#fastapi-custom-response}

Une même enveloppe de réponse pour toutes les réponses JSON, erreurs comprises :

- `timestamp`
- `status`
- `code`
- `path`
- `message`

Des gestionnaires d'exceptions placent `HTTPException`, les erreurs de validation et les exceptions non gérées dans cette même enveloppe. Les articles sont stockés dans un fichier JSON (`src/mocks/mock_items.json`), lu et écrit de manière asynchrone.

Aucune préparation n'est nécessaire en dehors de `uv sync`.

La requête qui suit le tableau montre une erreur 404 dans l'enveloppe.

```console
$ fastkit init --template fastapi-custom-response --project-name items_api
```

| Méthode | Chemin | Résumé |
|---|---|---|
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace item |
| PATCH | `/api/v1/items/{item_id}` | Update item |
| DELETE | `/api/v1/items/{item_id}` | Delete item |

```console
$ curl -s http://127.0.0.1:8000/api/v1/items/999
{"timestamp":"2026-12-03T17:26:02.677Z","status":404,"code":"DATA-002","path":"/api/v1/items/999","message":"Item not found"}
```

<!-- fastkit:generated concepts handling-errors,response-model,async -->

- [Gérer les erreurs](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Modèle de réponse - Type de retour](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Concurrence et async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## fastapi-auth-jwt {#fastapi-auth-jwt}

Des comptes utilisateurs avec jetons d'accès et jetons de rafraîchissement :

- Chaque jeton de rafraîchissement est remplacé par un nouveau à chaque utilisation.
- Les mots de passe sont hachés avec Argon2id.
- Des dépendances protègent les routes selon le rôle et selon les scopes.
- Les utilisateurs sont stockés avec SQLModel.
- Les endpoints de connexion, d'inscription et de rafraîchissement sont soumis à une limitation du débit.

```console
$ fastkit init --template fastapi-auth-jwt --project-name accounts
```

| Méthode | Chemin | Résumé |
|---|---|---|
| GET | `/ready` | Ready |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/auth/refresh` | Refresh |
| POST | `/api/v1/auth/logout` | Logout |
| POST | `/api/v1/auth/logout-all` | Logout All |
| GET | `/api/v1/users/me` | Read Current User |
| PATCH | `/api/v1/users/me` | Update Current User |
| GET | `/api/v1/users/me/scopes` | Read Current User Scopes |
| GET | `/api/v1/users` | List Users |
| GET | `/api/v1/users/{user_id}` | Read User |

Préparation : aucune pour une première exécution. L'application utilise un fichier SQLite local (`DATABASE_URL=sqlite:///./app.db` dans `.env`), et fastkit a écrit `.env` avec une `SECRET_KEY` unique.

Le panneau « Next steps » liste `uv run alembic upgrade head` comme étape à exécuter avant le premier démarrage.

Le README montre comment passer à PostgreSQL avec `DATABASE_URL` et comment créer un premier superutilisateur avec `FIRST_SUPERUSER_EMAIL` et `FIRST_SUPERUSER_PASSWORD`.

<!-- fastkit:generated concepts security-jwt,dependencies,sql-databases -->

- [OAuth2 avec mot de passe (et hachage), Bearer avec des jetons JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Dépendances](https://fastapi.tiangolo.com/tutorial/dependencies/)
- [Bases de données SQL (relationnelles)](https://fastapi.tiangolo.com/tutorial/sql-databases/)

<!-- /fastkit:generated -->

## fastapi-sqlmodel {#fastapi-sqlmodel}

SQLModel sur un moteur asynchrone, des migrations Alembic, une classe de base CRUD générique et des endpoints de liste paginés. Une seule variable `DATABASE_URL` permet de choisir SQLite, PostgreSQL ou MySQL, et les tests restent sur SQLite.

```console
$ fastkit init --template fastapi-sqlmodel --project-name notes
```

| Méthode | Chemin | Résumé |
|---|---|---|
| GET | `/ready` | Ready |
| GET | `/api/v1/items` | List Items |
| POST | `/api/v1/items` | Create Item |
| GET | `/api/v1/items/{item_id}` | Read Item |
| PUT | `/api/v1/items/{item_id}` | Replace Item |
| PATCH | `/api/v1/items/{item_id}` | Update Item |
| DELETE | `/api/v1/items/{item_id}` | Delete Item |

Préparation : SQLite ne demande aucun serveur.

C'est Alembic qui gère le schéma (`CREATE_TABLES_ON_STARTUP=false` dans `.env`) ; créez donc les tables après `uv sync` et avant le premier démarrage :

```console
$ uv run alembic upgrade head
...
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, create items table
INFO  [alembic.runtime.migration] Running upgrade 0001 -> 0002, store items.created_at with a time zone
```

Pour PostgreSQL ou MySQL, suivez la section « Use PostgreSQL or MySQL » du README. Elle explique comment :

1. Démarrer un serveur local avec le `docker-compose.yml` fourni (`docker compose --profile postgres up -d --wait`).
2. Installer le pilote (`uv sync --extra postgresql` ou `--extra mysql`).
3. Définir `DATABASE_URL` dans `.env`.

<!-- fastkit:generated concepts sql-databases,dependencies-with-yield,lifespan -->

- [Bases de données SQL (relationnelles)](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [Utiliser des dépendances avec yield](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/)
- [Événements de cycle de vie](https://fastapi.tiangolo.com/advanced/events/)

<!-- /fastkit:generated -->

## fastapi-mcp {#fastapi-mcp}

Une application FastAPI dont les endpoints d'articles sont aussi des outils MCP (Model Context Protocol) :

- `list_items`
- `get_item`
- `create_item`
- `replace_item`
- `update_item`
- `delete_item`

Les utilisateurs se connectent avec le flux par mot de passe OAuth2. La lecture des articles est publique ; l'écriture exige le jeton du propriétaire.

```console
$ fastkit init --template fastapi-mcp --project-name mcp_api
```

| Méthode | Chemin | Résumé |
|---|---|---|
| GET | `/` | Root |
| POST | `/api/v1/auth/token` | Get an access token |
| GET | `/api/v1/users/me` | Get the current user |
| GET | `/api/v1/users` | List users (superusers only) |
| GET | `/api/v1/items` | List items |
| POST | `/api/v1/items` | Create an item |
| GET | `/api/v1/items/{item_id}` | Get item by ID |
| PUT | `/api/v1/items/{item_id}` | Replace an item |
| PATCH | `/api/v1/items/{item_id}` | Update some fields of an item |
| DELETE | `/api/v1/items/{item_id}` | Delete an item |
| GET | `/api/v1/mcp-server` | Describe the MCP server |

Le serveur MCP est monté sur `/mcp` et n'est jamais accessible sans authentification : sans identifiants, il répond 401.

```console
$ curl -s http://127.0.0.1:8000/api/v1/mcp-server
{"enabled":true,"mount_path":"/mcp","title":"FastAPI MCP Server","description":"FastAPI endpoints exposed as MCP tools","tool_tags":["items"]}
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/mcp
401
```

Préparation : le stockage des utilisateurs reste vide tant que vous n'y branchez pas le vôtre (`get_users_db()` dans `src/auth/users.py`).

Pour des essais en local, `ENABLE_DEMO_USERS=true` dans `.env` active trois comptes de démonstration dont les mots de passe sont publics ; cette activation est refusée en dehors de `development`.

L'endpoint MCP accepte le JWT d'un utilisateur, ou la clé que vous définissez dans `MCP_API_KEY` dans `.env`. La section « MCP Authentication » du README montre les deux méthodes.

<!-- fastkit:generated concepts security-jwt,dependencies -->

- [OAuth2 avec mot de passe (et hachage), Bearer avec des jetons JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Dépendances](https://fastapi.tiangolo.com/tutorial/dependencies/)

<!-- /fastkit:generated -->

## fastapi-llm-agent {#fastapi-llm-agent}

Un agent conversationnel Claude qui diffuse sa réponse en streaming via des server-sent events et exécute une boucle d'appels d'outils avec deux outils fournis (`calculator`, `current_time`). Les conversations sont gardées en mémoire derrière une interface que vous pouvez remplacer.

Les tests remplacent le client Anthropic par une imitation scriptée : ils n'ont donc besoin ni de clé ni de réseau.

```console
$ fastkit init --template fastapi-llm-agent --project-name chat_agent
```

| Méthode | Chemin | Résumé |
|---|---|---|
| POST | `/api/v1/chat` | Chat |
| GET | `/api/v1/conversations/{conversation_id}` | Read Conversation |
| DELETE | `/api/v1/conversations/{conversation_id}` | Delete Conversation |

Préparation : aucune pour les tests et les endpoints. L'application démarre sans clé, et ses 88 tests passent avec `uv run pytest`.

Une vraie conversation nécessite une clé d'API Anthropic :

1. Définissez `ANTHROPIC_API_KEY` dans `.env` (fastkit la laisse vide).
2. Envoyez un message avec `bash scripts/chat.sh "What is 12 * 34?"`.

Pour passer plutôt par une passerelle compatible avec Anthropic, définissez `LLM_BASE_URL` et, si cette passerelle utilise une authentification bearer, `LLM_AUTH_TOKEN`.

<!-- fastkit:generated concepts async,settings -->

- [Concurrence et async / await](https://fastapi.tiangolo.com/async/)
- [Paramètres et variables d'environnement](https://fastapi.tiangolo.com/advanced/settings/)

<!-- /fastkit:generated -->

## fastapi-report-worker {#fastapi-report-worker}

Approuvez un rapport, arrêtez l’API et lancez `uv run python -EBS -m src.worker work`. Redémarrez l’API pour lire le résultat. Le README du projet explique comment configurer `REPORT_DB` et `REPORT_KEY`. Le test utilise un fichier SQLite temporaire.

```console
$ fastkit init --template fastapi-report-worker --project-name closing
```

| Méthode | Chemin | Résumé |
|---|---|---|
| POST | `/api/v1/reports/{key}` | Approve Report |
| GET | `/api/v1/reports/{key}` | Read Report |
