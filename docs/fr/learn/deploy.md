# Déployer en production

Sur cette page, vous :

- créez `shop` au niveau `production`
- l'exécutez dans des conteneurs
- le vérifiez avant de le livrer

Vous apprenez :

- comment FastAPI lit les paramètres selon l'environnement
- comment le flux OAuth2 par mot de passe avec des jetons JWT protège un endpoint
- ce que fait un middleware (ici : un identifiant de requête et des logs structurés)
- comment FastAPI s'exécute dans un conteneur avec les sondes `/health` et `/ready`

Vous découvrez aussi :

- le lot de fonctionnalités `production` de fastkit
- le service `migrate` de son fichier Docker Compose
- `fastkit doctor`

## Créer le projet

Le niveau `production` correspond au niveau `domain` accompagné d'un lot de fonctionnalités. Comme à la page précédente, utilisez un dossier où aucun `shop` n'existe encore :

```console
$ fastkit init --level production --name shop --no-venv -y
...
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff, github-actions; Logging: │
│                 │ structured; Deployment: Docker, docker-compose             │
...
$ cd shop
$ ls -A
.dockerignore		Dockerfile		pyproject.toml
.env			README.md		requirements-dev.txt
.env.example		alembic			requirements.txt
.gitattributes		alembic.ini		scripts
.github			conftest.py		src
.gitignore		docker-compose.yml	tests
```

À côté du domaine `items`, `src/app/domains/` contient un domaine `auth`, et `src/app/logging_config.py` configure les logs. `README.md` décrit chaque fonctionnalité sous « Selected features ».

## Paramètres et secrets

`src/app/core/config.py` lit les paramètres dans les variables d'environnement et dans `.env`. Une variable d'environnement l'emporte sur le même nom défini dans `.env`.

fastkit a écrit `.env` avec une clé unique (`SECRET_KEY=...`), et Git ignore `.env`. Cette clé signe les jetons d'accès présentés plus bas : elle doit donc rester secrète.

Le paramètre `ENVIRONMENT` vaut `development`, `staging` ou `production`, et en dehors de l'environnement de développement, l'application refuse de démarrer avec une clé faible :

```console
$ uv sync -q
$ env ENVIRONMENT=production SECRET_KEY=too-short uv run uvicorn src.app.main:app
...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
  Value error, SECRET_KEY must be at least 32 bytes when ENVIRONMENT=production. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` and set it as SECRET_KEY in the environment or .env. [type=value_error, input_value={'ENVIRONMENT': 'producti...ECRET_KEY': 'too-short'}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

## Exécuter l'application dans des conteneurs

Une image de conteneur contient votre application avec Python et ses paquets : elle s'exécute donc de la même façon partout où Docker tourne. Le `Dockerfile` décrit l'image :

```dockerfile title="Dockerfile"
# The image starts from the official slim Python image and adds the app on top.
# https://fastapi.tiangolo.com/deployment/docker/
FROM python:3.12-slim
# ...
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# ...
CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`docker-compose.yml` démarre trois services :

- `postgres` (la base de données)
- `migrate` (exécute `alembic upgrade head` une fois, puis s'arrête)
- `app`, qui ne démarre qu'une fois la base de données en bonne santé et la migration réussie

Chaque révision de `alembic/versions/` s'exécute alors sur cette base de données : relisez et testez donc une révision générée automatiquement avant qu'elle n'y arrive. Alembic voit par exemple une colonne renommée comme une colonne supprimée suivie d'une nouvelle colonne.

Construisez et démarrez les conteneurs, puis appelez les sondes :

```console
$ docker compose up --build -d
...
 ✔ Container shop-postgres-1    Healthy6.7s
 ✔ Container shop-migrate-1     Exited7.6s
 ✔ Container shop-app-1         Started7.7s
$ curl -s http://127.0.0.1:8000/health
{"status":"ok"}
$ curl -s http://127.0.0.1:8000/ready
{"status":"ok"}
```

`/health` répond tant que le processus tourne. Le `HEALTHCHECK` de l'image l'appelle.

`/ready` vérifie en plus la base de données et répond 503 lorsqu'elle est injoignable : une plateforme qui exécute des conteneurs peut ainsi n'envoyer du trafic qu'à un conteneur prêt.

!!! note "Compose exécute l'application en mode développement"
    Les conteneurs lisent eux aussi `.env`. Ce fichier définit `ENVIRONMENT=development`, qui l'emporte sur le `ENVIRONMENT=production` de l'image : `docker compose up` exécute donc l'application en mode développement. Le README et les commentaires de `docker-compose.yml` le signalent.

Pour le mode production :

1. Ajoutez `ENVIRONMENT=production` sous `environment:` du service `app` (ces entrées l'emportent sur `.env`) :

    ```yaml title="docker-compose.yml"
        environment:
          - DATABASE_URL=postgresql+asyncpg://${POSTGRES_USER:-user}:${POSTGRES_PASSWORD:-password}@postgres:5432/${POSTGRES_DB:-dbname}
          - ENVIRONMENT=production
    ```

2. Recréez le conteneur de l'application :

    ```console
    $ docker compose up -d
    ...
    $ docker compose exec app printenv ENVIRONMENT
    production
    ```

!!! warning "Définir le compte de la base de données avant le premier démarrage"
    L'utilisateur, le mot de passe et le nom de la base de données valent par défaut `user`, `password` et `dbname`. `docker-compose.yml` les lit sous la forme `${POSTGRES_USER:-user}`, `${POSTGRES_PASSWORD:-password}` et `${POSTGRES_DB:-dbname}`, depuis le shell ou depuis `.env`, à la fois pour le service `postgres` et pour la `DATABASE_URL` de `app` et de `migrate`.

    Définissez-les avant le premier `docker compose up` : PostgreSQL ne crée le compte que si son volume est vide.

    Si vous les modifiez plus tard, seules les valeurs envoyées par l'application changent, et celle-ci ne peut plus se connecter. Modifiez alors le compte dans PostgreSQL, ou supprimez le volume avec `docker compose down -v`, ce qui efface les données.

!!! warning "Le mode production n'ajoute pas HTTPS"
    `ENVIRONMENT=production` ne chiffre pas le trafic, et les requêtes ci-dessous envoient un mot de passe et un jeton. Avant d'exposer l'application, placez devant elle un proxy ou une plateforme qui assure la terminaison HTTPS. Consultez [À propos de HTTPS](https://fastapi.tiangolo.com/deployment/https/).

## Protéger un endpoint

Dans le flux OAuth2 par mot de passe, un client envoie une adresse e-mail et un mot de passe à un endpoint de jeton et reçoit un jeton d'accès.

Ce flux convient aux clients propres à l'application, comme sa propre page web ou son application mobile. Les clients de tiers utilisent un autre flux, comme le flux par code d'autorisation.

Un jeton d'accès JWT est une chaîne signée qui désigne l'utilisateur et une date d'expiration. Le client le renvoie dans l'en-tête `Authorization: Bearer <token>`, et le serveur vérifie la signature avec `SECRET_KEY`.

Dans `src/app/domains/auth/dependencies.py`, une dépendance transforme l'en-tête en utilisateur connecté :

```python title="src/app/domains/auth/dependencies.py"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")

TokenDep = Annotated[str, Depends(oauth2_scheme)]
# ...
async def get_current_user(token: TokenDep, users: UserRepositoryDep) -> User:
    """Resolve the bearer token into a live, active account."""
# ...
CurrentUser = Annotated[User, Depends(get_current_user)]
```

`OAuth2PasswordBearer` lit le jeton dans l'en-tête et répond 401 lorsqu'il est absent. Il fournit aussi à Swagger UI, sur `/docs`, son bouton « Authorize ».

`get_current_user` vérifie le jeton et charge le compte, ou répond 401.

Un endpoint qui déclare `current_user: CurrentUser` ne s'exécute que pour un utilisateur connecté, comme c'est le cas de `GET /api/v1/users/me`.

Essayez :

1. Inscrivez-vous.
2. Obtenez un jeton. L'endpoint de jeton lit un formulaire, pas du JSON, et `username` contient l'adresse e-mail.
3. Placez la valeur de `access_token` dans une variable du shell : `TOKEN=...`.
4. Appelez l'endpoint d'abord sans jeton, puis avec le jeton. La dernière requête envoie aussi son propre identifiant de requête.

```console
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/register -H "Content-Type: application/json" -d '{"email": "ada@example.com", "password": "correct-horse-battery"}'
{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
$ curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token -d "username=ada@example.com" -d "password=correct-horse-battery"
{"access_token":"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwidHlwZSI6ImFjY2VzcyIsImlhdCI6MTc5NjMxNzM5NiwiZXhwIjoxNzk2MzE5MTk2fQ.Jkd-gVyg3b9HxgmWbR3-BdraUWRhw826EzDFjlEfifg","token_type":"bearer","expires_in":1800}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me
HTTP/1.1 401 Unauthorized
...
x-request-id: b6354ce0dfad4b76acb25d2f128f2cb2

{"detail":"Not authenticated"}
$ curl -s -i http://127.0.0.1:8000/api/v1/users/me -H "Authorization: Bearer $TOKEN" -H "X-Request-ID: ada-1"
HTTP/1.1 200 OK
...
x-request-id: ada-1

{"id":1,"email":"ada@example.com","full_name":null,"is_active":true}
```

![Swagger UI du projet shop de niveau production, avec la boîte de dialogue « Authorize » d'OAuth2PasswordBearer ouverte, le nom d'utilisateur et le mot de passe remplis, et GET /api/v1/users/me à l'arrière-plan](../img/2.0/deploy-swagger-authorize.png)

## Logs et middleware

Un middleware est du code qui s'exécute autour de chaque requête : avant l'endpoint et après la réponse.

`src/app/logging_config.py` en ajoute un qui attribue un identifiant à chaque requête (le `X-Request-ID` fourni par le client, ou un nouvel identifiant aléatoire) et le renvoie dans l'en-tête `X-Request-ID`, comme dans les réponses ci-dessus :

```python title="src/app/logging_config.py"
# A middleware runs around every request: this one tags it and its logs with an id.
# https://fastapi.tiangolo.com/tutorial/middleware/
class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attach an id to every request and expose it on the response."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        # ...
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
```

Entre les deux, `await call_next(request)` laisse l'endpoint répondre, puis le middleware écrit une ligne d'accès pour la requête.

Le même fichier écrit chaque ligne de log sous la forme d'un objet JSON, que les outils de logs peuvent interroger champ par champ :

```console
$ docker compose logs app
...
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 401", "request_id": "b6354ce0dfad4b76acb25d2f128f2cb2", "method": "GET", "path": "/api/v1/users/me", "status_code": 401, "duration_ms": 0.51, "client": "192.168.176.1"}
shop-app-1  | {"timestamp": "2026-12-03T17:03:16+0000", "level": "INFO", "logger": "app.access", "message": "GET /api/v1/users/me 200", "request_id": "ada-1", "method": "GET", "path": "/api/v1/users/me", "status_code": 200, "duration_ms": 3.51, "client": "192.168.176.1"}
```

Le middleware définit l'identifiant avant `call_next` et l'efface après la ligne d'accès. Les lignes que vos endpoints et vos dépendances écrivent entre-temps portent cet identifiant, tout comme la ligne d'accès. Vous pouvez ainsi retrouver les lignes d'une requête donnée grâce au `X-Request-ID` que signale un client.

La trace d'appels qu'écrit uvicorn pour une exception non gérée arrive après et affiche `"request_id": "-"`. C'est la ligne d'accès de cette requête (code 500) qui porte l'identifiant.

## Intégration continue

`.github/workflows/test.yml` s'exécute à chaque push sur `main` et à chaque pull request sur GitHub. Après avoir installé `requirements-dev.txt`, il lance les commandes ci-dessous.

Avant de pousser, `uv run bash scripts/lint.sh` lance black, isort, mypy et `ruff check`, et `uv run pytest` lance les tests. Le projet généré réussit toutes ces vérifications, ainsi que `ruff format --check .` (101 tests) :

```yaml title=".github/workflows/test.yml"
      - name: Lint
        run: |
          ruff check .
          ruff format --check .

      - name: Run tests
        run: pytest
```

## Avant de livrer

`fastkit doctor` recherche dans un projet généré des problèmes connus, comme un `.env` commité dans Git ou une `SECRET_KEY` d'exemple. Certaines vérifications nécessitent un dépôt Git :

```console
$ git init -q
$ git add .
$ fastkit doctor
...
┃Check                 ┃ Status  ┃ Severity ┃ Details                          ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│env-tracked           │ ok      │ -        │ No .env file is committed to git │
...
╭────────────── Success ───────────────╮
│ ✨ No problems found.                │
╰──────────────────────────────────────╯
```

La commande se termine avec le code de sortie 1 lorsqu'un problème subsiste : un job de CI peut donc l'exécuter lui aussi. [Vérifier et corriger un projet](../how-to/doctor.md) montre comment elle corrige ce qu'elle trouve.

Quand vous avez terminé, `docker compose down -v --rmi local` arrête les conteneurs et supprime ceux-ci, le volume de la base de données et l'image de l'application.

## Documentation FastAPI

<!-- fastkit:generated concepts security-jwt,middleware,deployment-docker -->

- [OAuth2 avec mot de passe (et hachage), Bearer avec des jetons JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [Middleware](https://fastapi.tiangolo.com/tutorial/middleware/)
- [FastAPI dans des conteneurs - Docker](https://fastapi.tiangolo.com/deployment/docker/)

<!-- /fastkit:generated -->

## Étape suivante

Le parcours « Apprendre » s'arrête ici. Les guides pratiques traitent chacun une tâche précise, à commencer par [Choisir un niveau ou un exemple](../how-to/choose-a-level.md), et la [référence de la CLI](../reference/cli.md) liste chaque commande et chaque option.
