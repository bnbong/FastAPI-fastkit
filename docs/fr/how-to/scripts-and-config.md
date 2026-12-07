# Créer des projets depuis des scripts et des fichiers de configuration

`fastkit init` s'exécute sans poser de questions lorsqu'aucun terminal n'est disponible, par exemple dans un script ou dans un job de CI. Il peut aussi enregistrer les choix d'un projet dans un fichier, puis recréer le même projet à partir de ce fichier.

## Sans terminal

Sans terminal, `init` ne pose aucune question. Il lui faut un nom de projet, et il refuse de s'exécuter sans :

```console
$ fastkit init
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ Missing --project-name: there is no terminal to ask for it. Pass      │
│ --project-name NAME or --config FILE.                                    │
╰──────────────────────────────────────────────────────────────────────────╯
```

Passez `--project-name` et les options dont vous avez besoin ; tous les autres choix prennent leur valeur par défaut. Les réponses envoyées par un pipe sur l'entrée standard ne sont pas lues.

Dans un terminal, `-y` produit le même effet : il garde la valeur par défaut de chaque question à laquelle les options ne répondent pas, et crée le projet sans rien demander.

## Enregistrer une configuration

`--save-config PATH` écrit dans un fichier les choix faits pendant une exécution. Cette option fonctionne avec toute exécution de `init`, sauf avec `--dry-run` :

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT --no-venv --save-config shop.toml
...
╭──────────────────── Success ─────────────────────╮
│ ✨ Saved project configuration to 'shop.toml'    │
╰──────────────────────────────────────────────────╯
...
$ cat shop.toml
async_tasks = "None"
authentication = "JWT"
author = ""
author_email = ""
caching = "None"
custom_packages = []
database = "SQLite"
deployment = []
description = ""
level = "domain"
logging = "None"
migrations = "None"
monitoring = "None"
package_manager = "uv"
project_name = "shop"
testing = "Coverage"
tooling = []
utilities = []
```

Le format du fichier dépend de son extension : `.json` et `.toml` fonctionnent toujours, `.yaml` seulement si PyYAML est installé. `project_name` est la seule clé obligatoire. Un fichier indique soit un `level`, soit un `template`.

## Créer un projet à partir d'une configuration

`--config PATH` crée le projet à partir du fichier sans rien demander. `--project-name`, `--author`, `--author-email` et `--description` remplacent les valeurs du fichier :

```console
$ fastkit init --config shop.toml --project-name shop2 --no-venv
╭─────────────────────── Info ────────────────────────╮
│ ℹ Loaded project configuration from 'shop.toml'     │
╰─────────────────────────────────────────────────────╯

...
│ Project name    │ shop2                                                      │
...
│ Database        │ SQLite                                                     │
│ Features        │ Authentication: JWT; Testing: Coverage                     │
...
```

## Définir la version du projet

Une configuration peut définir `version`, un numéro de version au format PEP 440 comme `1.2.0` (à mettre entre guillemets en YAML). Le projet généré démarre alors à cette version au lieu de `0.1.0`.

Le fichier `release.toml` ci-dessous correspond à `shop.toml` auquel on a ajouté la ligne `version = "1.2.0"` :

```console
$ fastkit init --config release.toml --project-name shop3 --no-venv
...
$ head -4 shop3/pyproject.toml
[project]
name = "shop3"
version = "1.2.0"
description = "[FastAPI-fastkit templated]"
```

Une valeur invalide est signalée (`Config key 'version' must be a PEP 440 version such as 1.0.0, got 'one'`) et rien n'est écrit.

## Configurations enregistrées par fastkit 1.x {#configurations-saved-by-fastkit-1x}

Les fichiers écrits par fastkit 1.x fonctionnent toujours. Un preset `minimal` (ou l'absence de preset) crée un projet `fastapi-single-module`, et les utilitaires CORS et Pagination, désormais inclus dans tous les projets, sont acceptés.

Pour un fichier 1.x `old.json` contenant `"architecture_preset": "minimal"` et `"utilities": ["CORS", "Pagination"]` :

```console
$ fastkit init --config old.json --no-venv --dry-run
...
│ Template        │ fastapi-single-module                                      │
│ Database        │ None                                                       │
│ Features        │ Utilities: CORS, Pagination                                │
...
```

## Exemple : un job de CI

Le job ci-dessous est un exemple, et non un fichier fourni par fastkit. Il crée un projet à partir d'une configuration versionnée dans le dépôt et lance ses tests :

```yaml
name: generate
on: workflow_dispatch
jobs:
  generate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv tool install fastapi-fastkit
      - run: fastkit init --config shop.toml --no-venv
      - run: cd shop && uv sync && uv run pytest
```
