# Choisir un niveau ou un exemple

`fastkit init` crée un projet à l'un des cinq niveaux proposés, d'un simple `main.py` jusqu'à une structure de production. `fastkit init --template` copie plutôt l'un des cinq projets d'exemple. Cette page vous aide à faire votre choix.

## Choisir selon votre besoin

| Vous voulez | Commande |
|---|---|
| Apprendre FastAPI à partir d'un seul fichier | `fastkit init` (niveau `hello`, celui par défaut) |
| Écrire un petit service ou un prototype avec des paramètres | `fastkit init --level single-file` |
| Découper le code par couches : routes, CRUD, schémas | `fastkit init --level layered` |
| Faire grandir une API par domaine métier | `fastkit init --level domain` |
| Déployer avec une base de données, des comptes utilisateurs, la CI et Docker | `fastkit init --level production` |
| Voir une même enveloppe de réponse pour toutes les réponses, erreurs comprises | `fastkit init --template fastapi-custom-response` |
| Partir de vrais comptes utilisateurs, avec jetons d'accès et de rafraîchissement | `fastkit init --template fastapi-auth-jwt` |
| Développer avec SQLModel et Alembic | `fastkit init --template fastapi-sqlmodel` |
| Exposer votre API à des clients d'IA sous forme d'outils MCP | `fastkit init --template fastapi-mcp` |
| Diffuser en streaming la réponse d'un chat Claude, avec une boucle d'appels d'outils | `fastkit init --template fastapi-llm-agent` |

Les niveaux en détail :

<!-- fastkit:generated levels -->

| Niveau | Description | Template | Question sur la base de données | À lire en premier |
| --- | --- | --- | --- | --- |
| `hello` | Un seul main.py avec 3 endpoints et des données en mémoire, accompagné de ses tests. | `fastapi-hello` | Non | Lisez `main.py` de haut en bas : chaque commentaire renvoie vers la page du tutoriel FastAPI qui explique ce code. |
| `single-file` | Toute l'application dans un seul module, accompagnée de ses paramètres et de ses tests. | `fastapi-single-module` (preset `single-module`) | Oui (par défaut : None) | Lisez `src/main.py` : les paramètres, l'application et ses routes sont réunis dans un seul module. |
| `layered` | Des couches séparées : routes, CRUD, schémas et configuration centrale. | `fastapi-default` (preset `classic-layered`) | Oui (par défaut : None) | Lisez `src/main.py`, puis `src/api/routes/items.py`, `src/crud/items.py` et `src/schemas/items.py`. |
| `domain` | Un paquet par domaine, avec routeur, service et repository. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : None) | Lisez `src/app/main.py`, puis, dans `src/app/domains/items/`, `router.py`, `service.py` et `repository.py`. |
| `production` | Le niveau « Par domaines », plus PostgreSQL, Alembic, JWT, CI et Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : PostgreSQL) | Lisez `src/app/main.py`, puis `src/app/domains/items/` ; README.md décrit chaque fonctionnalité sélectionnée. |

<!-- /fastkit:generated -->

La page [Partir d'un projet d'exemple](example-projects.md) décrit les cinq exemples.

## Niveaux ou `--template`

Un niveau, c'est un template de départ auquel s'ajoutent les choix que vous faites : une base de données à chaque niveau après `hello`, et les fonctionnalités de l'étape de personnalisation ([Personnaliser les fonctionnalités](customise-features.md)). fastkit écrit dans le projet le code correspondant à chacun de ces choix.

`--template` copie un template tel quel. Cette option n'accepte aucune option de base de données ni de fonctionnalité :

```console
$ fastkit init --template fastapi-default --level layered --project-name orders
╭────────────────── Error ───────────────────╮
│ ❌ Use --template or --level, not both.    │
╰────────────────────────────────────────────╯
$ fastkit init --template fastapi-default --feature authentication=JWT --project-name orders
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ --template copies the template as it is; --feature applies to levels. │
╰──────────────────────────────────────────────────────────────────────────╯
```

`fastkit list-templates` liste tous les templates, du plus simple au plus élaboré. Les quatre premiers sont les templates sur lesquels reposent les niveaux.

## Ce qu'ajoute chaque niveau

Ces listes proviennent de projets créés avec `fastkit init --level <level> --no-venv -y`, sans aucune autre option.

- **`hello`** : `main.py`, `tests/test_main.py`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `README.md` et `.gitignore`. Il n'y a ni module de paramètres ni secret.
- **`single-file`** : l'application passe dans `src/main.py`, qui contient aussi les paramètres. Ce niveau ajoute `.env` (avec une `SECRET_KEY` unique) et `.env.example`, `.gitattributes`, ainsi que `tests/conftest.py` et `tests/test_config.py`. À partir de ce niveau, `pyproject.toml` contient les paramètres de pytest et de la couverture de code, et les dépendances de développement comprennent pytest-cov et ruff.
- **`layered`** : un paquet par couche sous `src/` : `api/` (`api.py`, `deps.py`, `routes/items.py`), `core/` (`config.py`, `pagination.py`, `responses.py`), `crud/items.py` et `schemas/items.py`. Les articles sont stockés dans `src/mocks/mock_items.json`. Ce niveau ajoute `scripts/` (`format.sh`, `lint.sh`, `run-server.sh`, `test.sh`) ainsi que des tests pour l'API des articles et pour son stockage.
- **`domain`** : le code passe dans `src/app/`. Chaque domaine métier est un paquet sous `src/app/domains/` ; le domaine d'exemple `items/` contient `router.py`, `service.py`, `repository.py`, `schemas.py` et `models.py`. `src/app/api/health.py` sert `/health`, et `src/app/db/memory.py` garde les articles en mémoire.
- **`production`** : la structure de `domain` avec PostgreSQL (`src/app/core/database.py`), Alembic (`alembic.ini`, `alembic/`, `scripts/migrate.sh`), des comptes utilisateurs avec JWT (`src/app/domains/auth/`), une sonde de disponibilité (readiness) (`src/app/features/readiness.py`), des logs structurés (`src/app/logging_config.py`), un `Dockerfile`, `docker-compose.yml`, `.dockerignore` et `.github/workflows/test.yml`.

La page [Projets générés](../reference/generated-projects.md) décrit ce que les projets des niveaux après `hello` ont en commun.

## Monter de niveau plus tard

fastkit ne convertit pas un projet vers un autre niveau. Quand vous voulez plus de structure, créez un nouveau projet au niveau suivant et déplacez-y votre code.

Le panneau « Next steps » de chaque niveau indique la commande à utiliser, par exemple dans un projet `hello` :

```console
...
│ 7. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
...
```

La page [Passer à une structure par domaines et à une base de données](../learn/migrate.md) détaille pas à pas un tel changement.
