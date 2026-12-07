# Personnaliser les fonctionnalités

À chaque niveau après `hello`, fastkit peut ajouter des fonctionnalités au projet :

- l'authentification
- les tâches d'arrière-plan
- la mise en cache
- la supervision
- la journalisation
- les tests
- les migrations
- les utilitaires
- les outils de développement
- les fichiers de déploiement

Chaque fonctionnalité arrive avec son code, ses paramètres et ses tests. Vous les choisissez dans le dialogue guidé ou avec des options `--feature`.

## L'étape de personnalisation

Après le niveau et la base de données, `fastkit init` pose la question `Customise features?`. Si vous répondez `y`, il pose une question par groupe de fonctionnalités, puis demande le gestionnaire de paquets et les détails du projet. Appuyez sur Entrée pour garder la valeur par défaut indiquée entre crochets.

La session ci-dessous sélectionne :

- le niveau `layered`
- SQLite
- l'authentification JWT
- les migrations Alembic
- ruff

`--dry-run` affiche le résultat sans rien écrire.

![Terminal exécutant fastkit init --no-venv --dry-run : le tableau « Authentication Options » avec l'option 1 (JWT) choisie, et le récapitulatif « Project summary » avec sa ligne « Features »](../img/2.0/customise-features-dialogue.svg)

```console
$ fastkit init --no-venv --dry-run

⚡ Create a FastAPI project

Project name: shop
...
Select a level [1]: 3
...
Select database [6]: 5

Customise features? [y/N]: y

🔐 Authentication Selection
Choose your authentication strategy

                             Authentication Options
┏━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option ┃ Name          ┃ Description                                         ┃
┡━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1      │ JWT           │ OAuth2 password flow with JWT (recommended for      │
│        │               │ APIs)                                               │
│ 2      │ OAuth2        │ OAuth2 with authlib                                 │
│ 3      │ FastAPI-Users │ Complete user management (JWT; SQL databases only)  │
│ 4      │ Session-based │ Traditional session-based authentication            │
│ 5      │ None          │ No authentication                                   │
└────────┴───────────────┴─────────────────────────────────────────────────────┘

Select authentication method [5]: 1
...
Select migration tool [2]: 1
...
Your choice (or press Enter to skip): 1
...
Create the project in a new folder 'shop'? [Y/n]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
```

Coverage est la réponse par défaut à la question sur les tests : cette option fait donc partie de toute sélection de fonctionnalités, sauf si vous choisissez une autre option de test.

Au niveau `hello`, la question devient `Customise package manager and project details?`, car `hello` n'accepte aucune fonctionnalité.

## La même chose avec des options

Chaque réponse a son option. `--feature AXIS=VALUE` sélectionne une fonctionnalité et peut être répété. Pour un groupe qui accepte plusieurs valeurs, séparez-les par des virgules (`--feature tooling=ruff,pre-commit`).

Quand les options répondent à toutes les questions, `init` demande seulement une confirmation.

La commande suivante fait la même sélection que la session ci-dessus. Avec `--dry-run`, elle liste aussi les fichiers et les paquets qu'elle ajouterait, ici le paquet d'authentification, et n'écrit rien :

```console
$ fastkit init --level layered --name shop --database SQLite --feature authentication=JWT --feature migrations=Alembic --feature tooling=ruff --dry-run
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage; Migrations:        │
│                 │ Alembic; Developer tooling: ruff                           │
...
│   ├── auth/
...
Packages that would be installed (via uv):
...
├── pyjwt[crypto]
...
├── sqlalchemy[asyncio]
└── uvicorn[standard]>=0.52.4
╭───────────────────── Info ──────────────────────╮
│ ℹ Dry run complete — no files were written.     │
╰─────────────────────────────────────────────────╯
```

La page [Niveaux et fonctionnalités](../reference/levels-and-features.md#features) liste les noms des groupes de fonctionnalités et leurs valeurs.

`--extra-package` ajoute un paquet de votre choix et peut être répété. `--package-manager` choisit pip, uv, pdm ou poetry. Sans cette option, fastkit utilise uv s'il est installé, et pip sinon.

`-y` garde la valeur par défaut de chaque question à laquelle les options ne répondent pas :

```console
$ fastkit init --level layered --name shop --database None --feature deployment=docker-compose --extra-package httpx --package-manager pdm --dry-run -y
...
│ Features        │ Testing: Coverage; Deployment: Docker, docker-compose      │
│ Extra packages  │ httpx                                                      │
...
│ Package manager │ pdm                                                        │
...
```

## Règles entre fonctionnalités

Certaines fonctionnalités dépendent d'autres fonctionnalités :

<!-- fastkit:generated rules -->

- Choisir `FastAPI-Users` dans « Authentification » nécessite `PostgreSQL`, `MySQL` ou `SQLite` dans « Base de données ».
- Choisir `docker-compose` dans « Déploiement » sélectionne aussi `Docker` dans « Déploiement ».
- Choisir `PostgreSQL` ou `MySQL` dans « Base de données » ajoute `aiosqlite` (pour le développement).
- Avec `Redis` dans « Mise en cache » et `Celery` ou `Dramatiq` dans « Tâches d'arrière-plan » : Redis sera utilisé à la fois pour le cache et pour la file de tâches (dépendance partagée).

<!-- /fastkit:generated -->

fastkit vérifie ces règles avant d'écrire quoi que ce soit. Une combinaison qui enfreint l'une d'elles est refusée avec le code de sortie 1 :

```console
$ fastkit init --level layered --name shop --database MongoDB --feature authentication=FastAPI-Users --dry-run
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Authentication 'FastAPI-Users' needs a SQL database (PostgreSQL,      │
│ MySQL, SQLite), but database 'MongoDB' is selected. Choose one of those  │
│ databases, or the 'JWT' option, which works with every database.         │
╰──────────────────────────────────────────────────────────────────────────╯
```

## Lister les fonctionnalités

`fastkit list-features` affiche un tableau par groupe de fonctionnalités avec les paquets qu'installe chaque option, extras compris (`pyjwt[crypto]`), et se termine par les fonctionnalités dont tout projet dispose déjà :

![Terminal exécutant fastkit list-features : le panneau « Feature Catalog » et les tableaux des bases de données et de l'authentification avec leurs paquets](../img/2.0/customise-features-list.svg)

```console
$ fastkit list-features
...
         Container deployment files
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Option         ┃ Packages                 ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Docker         │ (No additional packages) │
│ docker-compose │ (No additional packages) │
└────────────────┴──────────────────────────┘

Built into every project: CORS, Pagination.
```

Chaque fonctionnalité sélectionnée a sa propre section dans le `README.md` généré : elle indique ses fichiers et ses paramètres, et renvoie vers la documentation de FastAPI.
