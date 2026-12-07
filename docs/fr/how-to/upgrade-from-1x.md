# Mettre à niveau depuis fastkit 1.x

fastkit 2.0 change la façon de créer des projets et ce que génèrent les templates. Les projets que vous avez déjà continuent de fonctionner.

Cette page liste ce qu'il faut modifier dans vos commandes, vos scripts et vos configurations enregistrées. Le [journal des modifications](../changelog.md) contient la liste complète.

## Projets existants

Mettre fastkit à niveau ne modifie pas un projet qu'il a généré auparavant. Les projets issus des templates supprimés continuent de fonctionner avec `addroute`, `doctor` et `runserver`.

Lancez `fastkit doctor` dans chaque projet pour savoir lesquels des problèmes corrigés dans les templates 2.0 il présente encore, et lesquels fastkit peut corriger pour vous. Consultez [Vérifier et corriger un projet](doctor.md).

## `startdemo` devient `init --template`

`fastkit startdemo` fonctionne toujours et affiche une remarque d'une ligne. Avec `-y`, la commande demande seulement le nom du projet :

```console
$ fastkit startdemo fastapi-default --no-venv -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-default'. startdemo keeps working.
Enter the project name: orders2
...
```

Pour faire la transition, utilisez `fastkit init --template <name> --project-name <name>`.

`init` ne demande ni l'auteur, ni l'e-mail, ni la description. Passez `--author`, `--author-email` et `--description`, ou laissez `git config user.name` et `user.email` remplir les deux premiers.

## Templates supprimés

`fastapi-async-crud`, `fastapi-dockerized`, `fastapi-psql-orm` et `fastapi-empty` n'existent plus :

```console
$ fastkit init --template fastapi-async-crud --project-name x --no-venv -y
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Template 'fastapi-async-crud' does not exist. Run 'fastkit            │
│ list-templates' to see the available templates.                          │
╰──────────────────────────────────────────────────────────────────────────╯
```

| Supprimé | À utiliser à la place |
|---|---|
| `fastapi-async-crud`, `fastapi-psql-orm` | `fastkit init --template fastapi-sqlmodel` (asynchrone ; SQLite, PostgreSQL ou MySQL), ou un niveau avec `--database` |
| `fastapi-dockerized` | `fastkit init --template fastapi-default`, ou un niveau avec `--feature deployment=Docker` |
| `fastapi-empty` | `fastkit init --level single-file` |

## La question de la stack a disparu

`init` ne demande plus de choisir une stack `minimal`, `standard` ou `full`. Ces stacks ajoutaient des paquets sans code ; les niveaux et les fonctionnalités génèrent le code de ce qu'ils ajoutent.

Les remplacements les plus proches sont `--level single-file` pour `minimal`, et un niveau avec `--database` et `--feature migrations=Alembic` ou `--feature async_tasks=Celery` pour `standard` et `full`. La page [Choisir un niveau ou un exemple](choose-a-level.md) compare les niveaux.

## Scripts qui envoient les réponses par un pipe

`init` ne lit plus les réponses sur l'entrée standard. Sans terminal, il ne pose aucune question et a besoin de `--project-name` :

```console
$ printf 'shop\n2\n' | fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

Remplacez les réponses par des options, ou par `--config` (consultez [Créer des projets depuis des scripts et des fichiers de configuration](scripts-and-config.md)) :

```console
$ fastkit init --project-name api --level layered --database SQLite -y
...
│ Database        │ SQLite                                                     │
│ Features        │ Testing: Coverage                                          │
...
```

`--interactive` est toujours accepté, mais n'a aucun effet.

Les fichiers de configuration enregistrés par fastkit 1.x se chargent toujours, avec un changement de résultat : un preset `minimal`, ou l'absence de preset, crée désormais un projet `single-file` (template `fastapi-single-module`). Consultez [Configurations enregistrées par fastkit 1.x](scripts-and-config.md#configurations-saved-by-fastkit-1x).

## Ce qui a changé dans le code généré

Ces différences concernent les projets que vous générez avec fastkit 2.0 et le code que vous en reprenez ; un projet généré avec la version 1.x reste tel qu'il était.

Tous les templates sauf `fastapi-hello`, le code que génère `init` pour ses options et le code qu'écrit `addroute` suivent un même contrat HTTP :

- les routes métier sous `API_V1_PREFIX` (par défaut `/api/v1`), `GET /health` à la racine, et `GET /ready` dès qu'il existe une base de données ou un cache ;
- les endpoints de liste acceptent `limit` et `offset` et renvoient `{"items", "total", "limit", "offset"}` ;
- un endpoint qui crée une ressource répond 201 avec un en-tête `Location` ; une suppression répond 204, PUT remplace la ressource et PATCH met à jour les champs envoyés ;
- une ressource introuvable donne une réponse 404 `{"detail": "<Resource> not found"}` ;
- tous les projets sauf `hello` lisent leur configuration depuis un module de paramètres unique qui charge `.env`, et en dehors de `development`, ils refusent de démarrer si la `SECRET_KEY` est absente, trop courte ou reprise de l'exemple.

Certains changements ne concernent qu'un template ou qu'une option :

- `fastapi-mcp` : `POST /api/v1/auth/login` est supprimé (utilisez `POST /api/v1/auth/token`), `/auth/me` devient `GET /api/v1/users/me`, et `/mcp-routes/*` est remplacé par `GET /api/v1/mcp-server`.
- `fastapi-auth-jwt` : un jeton de rafraîchissement refusé donne une réponse 400 `{"error": "invalid_grant"}` au lieu de 401.
- `fastapi-llm-agent` : c'est le serveur qui génère les identifiants de conversation ; un `conversation_id` inconnu donne une réponse 404.
- L'option WebSocket : la liste des connexions passe de `/api/v1/ws/connections` à `/api/v1/connections`.

La section « Breaking changes » du [journal des modifications](../changelog.md) liste le reste, et ses notes de mise à niveau indiquent les migrations de base de données dont les projets `fastapi-auth-jwt` et `fastapi-sqlmodel` ont besoin.

## Images Docker

Les images construites à partir des Dockerfiles de la version 2.0 définissent `ENVIRONMENT=production` et ne contiennent pas `.env`.

Passez les paramètres au moment de l'exécution, y compris une `SECRET_KEY` d'au moins 32 octets ; sinon, l'application refuse de démarrer.

Le `Dockerfile` généré pour un projet `production` montre la commande :

```text
docker run -p 8000:8000 --env-file .env -e ENVIRONMENT=production <image>
```

`-e ENVIRONMENT=production` est nécessaire, car le `.env` généré définit `ENVIRONMENT=development`.
