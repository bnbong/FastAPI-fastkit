# Installation

fastkit est un outil en ligne de commande écrit en Python. Vous l'installez une seule fois ; la commande `fastkit` crée, lance et vérifie ensuite des projets FastAPI n'importe où sur votre machine.

## Prérequis

- **Python 3.12 ou une version plus récente.** Vérifiez-le avec `python3 --version` (sous Windows, `py -3.12 --version`).
- **uv (facultatif).** Si [uv](https://docs.astral.sh/uv/) est installé, fastkit s'en sert pour créer l'environnement virtuel de chaque projet et y installer ses paquets. Sinon, il utilise pip. Vous pouvez aussi choisir pdm ou Poetry (version 2 ou plus récente) avec `fastkit init --package-manager`.

## Installer avec pip

Un environnement virtuel est un dossier qui possède son propre Python et ses propres paquets : les outils que vous y installez ne se mélangent pas avec le reste de votre système.

Créez-en un, activez-le, puis installez-y fastkit :

```console
$ python3 -m venv .venv
$ source .venv/bin/activate  # Windows: .venv\Scripts\activate
$ pip install fastapi-fastkit
```

La commande `fastkit` est disponible tant que cet environnement est actif.

Pour mettre fastkit à niveau plus tard, lancez `pip install -U fastapi-fastkit` dans ce même environnement.

## Installer avec uv

`uv tool install` installe fastkit dans un environnement qui lui est propre et place la commande `fastkit` dans votre `PATH` : vous n'avez donc rien à activer.

```console
$ uv tool install fastapi-fastkit
```

Si uv affiche un avertissement indiquant que son dossier d'outils ne figure pas dans votre `PATH`, lancez `uv tool update-shell` et ouvrez un nouveau terminal.

Pour mettre fastkit à niveau plus tard, lancez `uv tool upgrade fastapi-fastkit`.

## Vérifier l'installation

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0
```

`fastkit --help` liste toutes les commandes et se termine par celles que vous utiliserez en premier :

```console
$ fastkit --help
Usage: fastkit [OPTIONS] COMMAND [ARGS]...

  Create FastAPI projects from templates, then run, extend and check them.
...
  Start here:
    fastkit init                 create a project (guided)
    cd <project>
    fastkit runserver            run it at http://127.0.0.1:8000
    fastkit addroute users       add a route
    fastkit doctor               check it for known problems
```

La [référence de la CLI](../reference/cli.md) décrit chaque commande et chaque option.

## Sans installation

Le [générateur web](web-generator.md) exécute le même générateur de projets dans votre navigateur et vous fournit le projet sous forme de fichier zip. Il vous faut tout de même Python sur votre machine pour lancer le projet.

## Étape suivante

[Générer votre première application FastAPI](../learn/generate.md) crée un projet et le lance.
