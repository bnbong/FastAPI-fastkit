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

FastAPI-fastkit crée des projets [FastAPI](https://github.com/fastapi/fastapi), d'un simple `main.py` jusqu'à une structure de production avec base de données, authentification, tests et Docker. La même commande `fastkit` permet ensuite de lancer le projet, d'y ajouter des routes et d'y rechercher des problèmes connus.

## Par où commencer

- **Installer fastkit** : suivez la page [Installation](start/installation.md), puis lancez `fastkit init`.
- **Essayer sans rien installer** : le [générateur web](start/web-generator.md) crée un projet dans votre navigateur et vous le fournit sous forme de fichier zip.
- **Vous découvrez FastAPI** : le parcours « Apprendre » commence par [Générer votre première application FastAPI](learn/generate.md) et suit un même projet, d'un fichier unique jusqu'à la production.

![La page du générateur web avec le niveau layered et SQLite sélectionnés : le formulaire, la liste des fichiers, la commande fastkit init correspondante et le bouton « Generate and download »](img/2.0/index-web-generator.png)

## Niveaux

`fastkit init` vous demande de choisir un niveau. Chaque niveau ajoute de la structure au précédent, et `hello` est le niveau par défaut.

<!-- fastkit:generated levels -->

| Niveau | Description | Template | Question sur la base de données | À lire en premier |
| --- | --- | --- | --- | --- |
| `hello` | Un seul main.py avec 3 endpoints et des données en mémoire, accompagné de ses tests. | `fastapi-hello` | Non | Lisez `main.py` de haut en bas : chaque commentaire renvoie vers la page du tutoriel FastAPI qui explique ce code. |
| `single-file` | Toute l'application dans un seul module, accompagnée de ses paramètres et de ses tests. | `fastapi-single-module` (preset `single-module`) | Oui (par défaut : None) | Lisez `src/main.py` : les paramètres, l'application et ses routes sont réunis dans un seul module. |
| `layered` | Des couches séparées : routes, CRUD, schémas et configuration centrale. | `fastapi-default` (preset `classic-layered`) | Oui (par défaut : None) | Lisez `src/main.py`, puis `src/api/routes/items.py`, `src/crud/items.py` et `src/schemas/items.py`. |
| `domain` | Un paquet par domaine, avec routeur, service et repository. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : None) | Lisez `src/app/main.py`, puis, dans `src/app/domains/items/`, `router.py`, `service.py` et `repository.py`. |
| `production` | Le niveau « Par domaines », plus PostgreSQL, Alembic, JWT, CI et Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Oui (par défaut : PostgreSQL) | Lisez `src/app/main.py`, puis `src/app/domains/items/` ; README.md décrit chaque fonctionnalité sélectionnée. |

<!-- /fastkit:generated -->

## Projets d'exemple

`fastkit init --template <name>` copie un projet d'exemple complet au lieu de partir d'un niveau. La page [Partir d'un projet d'exemple](how-to/example-projects.md) décrit chacun d'eux.

<!-- fastkit:generated examples -->

| Template | Description | À lire en premier |
| --- | --- | --- |
| `fastapi-custom-response` | API asynchrone de gestion d'articles avec un système de réponses personnalisé | Lisez `src/main.py`, puis `src/helper/responses.py` et `src/api/routes/items.py` pour voir la structure de l'enveloppe de réponse. |
| `fastapi-auth-jwt` | FastAPI avec authentification JWT | Lisez `src/app/main.py`, puis `src/app/domains/auth/` et `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI avec SQLModel | Lisez `src/app/main.py`, puis `src/app/domains/items/` et `src/app/db/session.py` ; le README explique comment passer à PostgreSQL ou à MySQL. |
| `fastapi-mcp` | Projet FastAPI avec MCP | Lisez `src/main.py`, puis `src/mcp_server/router.py` et `src/auth/`. |
| `fastapi-llm-agent` | Projet FastAPI avec un agent LLM | Lisez `src/app/main.py`, puis `src/app/api/chat.py` et `src/app/llm/agent.py`. |

<!-- /fastkit:generated -->

## Plan de la documentation

- [Guides pratiques](how-to/choose-a-level.md) : des pages consacrées chacune à une tâche, comme choisir un niveau, personnaliser les fonctionnalités, lancer `fastkit init` depuis un script, vérifier un projet ou mettre à niveau depuis fastkit 1.x.
- [Référence](reference/cli.md) : toutes les commandes et options, les niveaux et les fonctionnalités, et le contenu d'un projet généré.
- [Contribuer](contributing/development-setup.md) : préparer le dépôt, écrire un template et traduire la documentation.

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
