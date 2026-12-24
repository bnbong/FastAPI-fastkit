<p align="center">
    <img align="top" width="70%" src="img/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
</p>
<p align="center">
<em><b>FastAPI-fastkit</b> : un kit de démarrage rapide et simple à utiliser pour les nouveaux utilisateurs de Python et de FastAPI</em>
</p>
<p align="center">
<a href="https://pypi.org/project/fastapi-fastkit" target="_blank">
    <img src="https://img.shields.io/pypi/v/fastapi-fastkit" alt="PyPI - Version">
</a>
<a href="https://github.com/bnbong/FastAPI-fastkit/releases" target="_blank">
    <img src="https://img.shields.io/github/v/release/bnbong/FastAPI-fastkit" alt="GitHub Release">
</a>
<a href="https://pepy.tech/project/fastapi-fastkit">
    <img src="https://static.pepy.tech/personalized-badge/fastapi-fastkit?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="PyPI Downloads">
</a>
</p>

FastAPI-fastkit crée des projets [FastAPI](https://github.com/fastapi/fastapi) avec du code fonctionnel et des tests. Cinq niveaux mènent d'un simple `main.py` de trois endpoints à une structure de production avec base de données, authentification, CI et Docker, chacun s'appuyant sur le précédent.

Le code de chaque niveau s'explique de lui-même : pour chaque concept, des commentaires renvoient vers la page de la documentation FastAPI qui l'explique, et chaque projet se termine par une liste des étapes suivantes.

## Par où commencer {#where-to-start}

- **Essayer dans votre navigateur** : le [générateur web](start/web-generator.md) crée un projet sans rien installer et vous le fournit sous forme de fichier zip.
- **Installer fastkit et créer un projet** : suivez la page [Installation](start/installation.md), puis lancez `fastkit init`.
- **Apprendre FastAPI pas à pas** : le parcours « Apprendre » commence par [Générer votre première application FastAPI](learn/generate.md) et suit un même projet jusqu'à la production.
- **Chercher une information** : les [Guides pratiques](how-to/choose-a-level.md) traitent chacun une seule tâche, et la [Référence](reference/cli.md) décrit chaque commande, option, niveau et fonctionnalité.
- **Mettre à niveau depuis fastkit 1.x** : la page [Mettre à niveau depuis fastkit 1.x](how-to/upgrade-from-1x.md) liste ce qu'il faut modifier dans vos commandes et vos scripts. Les projets que vous avez déjà continuent de fonctionner.

## Dans votre navigateur {#in-your-browser}

Le [générateur web](start/web-generator.md) fonctionne comme Spring Initializr :

1. Choisissez un niveau, une base de données et des fonctionnalités.
2. Regardez la liste des fichiers évoluer.
3. Téléchargez le projet sous forme de fichier zip.

Il exécute le générateur de fastkit lui-même dans votre navigateur grâce à [Pyodide](https://pyodide.org/), si bien que rien de ce que vous saisissez n'est envoyé nulle part.

Le zip contient les mêmes fichiers que la commande `fastkit init ... --no-venv` que la page affiche à côté du formulaire.

![La page du générateur web avec le niveau layered et SQLite sélectionnés : le formulaire, la liste des fichiers, la commande fastkit init correspondante et le bouton « Generate and download »](img/2.0/index-web-generator.png)

Après le téléchargement, la page affiche les étapes suivantes propres à ce projet et, pour chaque fonctionnalité sélectionnée, ce qu'elle a ajouté : ses fichiers, ses paramètres et un lien vers la documentation.

![Le générateur web après le téléchargement : shop.zip téléchargé avec 52 fichiers, la liste numérotée « Next steps » de cd shop à fastkit init --level production, et la section « Selected features » consacrée à la base de données SQLite](img/2.0/web-generator-result.png)

## Dans votre terminal {#in-your-terminal}

La commande `fastkit init` passe par les étapes suivantes :

1. Elle demande un nom de projet et un niveau.
2. Elle affiche un récapitulatif.
3. Elle crée le projet.
4. Elle installe les dépendances du projet.

Saisissez un nom de projet et appuyez sur Entrée à chacune des autres questions pour obtenir le niveau `hello`.

L'exécution se termine par le panneau « Next steps », et le fichier `README.md` du projet liste les étapes à suivre après avoir cloné le projet.

![Terminal exécutant fastkit init : le nom de projet shop, le tableau « Levels », le récapitulatif « Project summary » et le panneau « Next steps »](img/2.0/generate-init-dialogue.svg)

Dans les scripts et la CI, passez chaque choix sous forme d'option, et aucune question n'est posée :

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

Dans le projet :

- `fastkit runserver` démarre l'application.
- `fastkit addroute` ajoute une ressource avec ses routes, ses schémas, sa couche de données et ses tests (à tous les niveaux sauf `hello`).
- `fastkit doctor` recherche les problèmes connus dans le projet.

fastkit nécessite Python 3.12 ou une version plus récente et fonctionne avec uv, pip, pdm et Poetry.

## Niveaux {#levels}

Chaque niveau ajoute de la structure au précédent. fastkit ne convertit pas un projet vers un autre niveau. Le parcours « Apprendre » montre comment faire passer votre code au niveau suivant.

À chaque niveau après `hello`, vous pouvez choisir une base de données et des fonctionnalités comme :

- l'authentification
- les tâches d'arrière-plan
- la mise en cache
- les migrations
- les outils de développement
- Docker

Consultez [Personnaliser les fonctionnalités](how-to/customise-features.md).

<!-- fastkit:generated levels -->

| Niveau | Description | Template | Question sur la base de données | À lire en premier |
| --- | --- | --- | --- | --- |
| `hello` | Un seul main.py avec 3 endpoints et des données en mémoire, accompagné de ses tests. | `fastapi-hello` | Non | Lisez `main.py` de haut en bas : chaque commentaire renvoie vers la page du tutoriel FastAPI qui explique ce code. |
| `single-file` | Toute l'application dans un seul module, accompagnée de ses paramètres et de ses tests. | `fastapi-single-module` (preset `single-module`) | Oui (par défaut : None) | Lisez `src/main.py` : les paramètres, l'application et ses routes sont réunis dans un seul module. |
| `layered` | Des couches séparées : routes, CRUD, schémas et configuration centrale. | `fastapi-default` (preset `classic-layered`) | Oui (par défaut : None) | Lisez `src/main.py`, puis `src/api/routes/items.py`, `src/crud/items.py` et `src/schemas/items.py`. |
| `domain` | Un paquet par domaine, avec routeur, service et repository. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : None) | Lisez `src/app/main.py`, puis, dans `src/app/domains/items/`, `router.py`, `service.py` et `repository.py`. |
| `production` | Le niveau « Par domaines », plus PostgreSQL, Alembic, JWT, CI et Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : PostgreSQL) | Lisez `src/app/main.py`, puis `src/app/domains/items/` ; README.md décrit chaque fonctionnalité sélectionnée. |

<!-- /fastkit:generated -->

## Apprendre FastAPI avec un seul projet {#learn-fastapi}

À tous les niveaux, chaque concept FastAPI est expliqué là où il apparaît pour la première fois dans le code généré, dans un court commentaire qui se termine par le lien vers la page du tutoriel officiel.

Le parcours « Apprendre » suit un seul projet, `shop`, du niveau `hello` jusqu'au niveau `production` :

1. [Générer votre première application FastAPI](learn/generate.md)
2. [Comprendre le code](learn/understand.md)
3. [Étendre l'application](learn/extend.md)
4. [Tester l'application](learn/test.md)
5. [Passer à une structure par domaines et à une base de données](learn/migrate.md)
6. [Déployer en production](learn/deploy.md)

## Projets d'exemple {#example-projects}

`fastkit init --template <name>` copie un projet d'exemple complet au lieu de partir d'un niveau. La page [Partir d'un projet d'exemple](how-to/example-projects.md) décrit chacun d'eux.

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

## Plan de la documentation {#documentation-map}

- [Guides pratiques](how-to/choose-a-level.md) : des pages consacrées chacune à une tâche, comme choisir un niveau, personnaliser les fonctionnalités, lancer `fastkit init` depuis un script, vérifier un projet ou mettre à niveau depuis fastkit 1.x.
- [Référence](reference/cli.md) : toutes les commandes et options, les niveaux et les fonctionnalités, et le contenu d'un projet généré.
- [Contribuer](contributing/development-setup.md) : préparer le dépôt, écrire un template et traduire la documentation.
- La documentation est disponible en English, 한국어, 日本語, 中文, Español, Français et Deutsch : choisissez votre langue dans le menu en haut de la page.

## Pourquoi FastAPI-fastkit

FastAPI-fastkit vise à fournir un kit de démarrage rapide et facile à utiliser pour les nouveaux utilisateurs de Python et de FastAPI.

Cette idée est née avec l'objectif d'aider les nouveaux venus à FastAPI à apprendre dès le départ, dans la lignée de l'importance pour la production du paquet FastAPI-cli ajouté lors de la [mise à jour FastAPI 0.111.0](https://github.com/fastapi/fastapi/releases/tag/0.111.0).

En tant qu'utilisateur passionné de FastAPI depuis longtemps, je voulais développer un projet capable de répondre à [la magnifique motivation](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417) exprimée par le développeur de FastAPI [tiangolo](https://github.com/tiangolo).

FastAPI-fastkit comble l'écart entre la prise en main et la création d'applications prêtes pour la production en proposant :

- **Productivité immédiate** pour les nouveaux venus qui pourraient être submergés par la complexité de la configuration
- **Bonnes pratiques** intégrées à chaque modèle, aidant les utilisateurs à apprendre les motifs FastAPI corrects
- **Fondations évolutives** qui accompagnent les utilisateurs depuis leurs débuts jusqu'à l'expertise
- **Modèles portés par la communauté** qui reflètent les usages réels de FastAPI

## Licence

Ce projet est distribué sous licence MIT : consultez le fichier [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) pour plus de détails.
