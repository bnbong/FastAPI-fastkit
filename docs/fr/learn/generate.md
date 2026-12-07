# Générer votre première application FastAPI

Sur cette page, vous :

- créez une petite application FastAPI avec `fastkit init`
- la démarrez avec `fastkit runserver`
- lui envoyez des requêtes

Vous découvrez au passage :

- l'objet application de FastAPI
- les chemins d'accès
- le serveur uvicorn
- la documentation interactive de l'API que FastAPI construit pour vous

Le niveau `hello` crée un projet nommé `shop` avec un seul fichier `main.py` :

- trois endpoints
- des articles gardés en mémoire
- un test pour chaque endpoint

La suite du parcours « Apprendre » reprend ce projet : gardez donc le nom `shop`.

!!! note "Ce qu'il vous faut"
    Il vous faut fastkit ([Installation](../start/installation.md)) et, pour les commandes de cette page, [uv](https://docs.astral.sh/uv/).

## Créer le projet
![Terminal exécutant fastkit init : le nom de projet shop, le tableau « Levels », le récapitulatif « Project summary » et le panneau « Next steps »](../img/2.0/generate-init-dialogue.svg)

1. Lancez `fastkit init` dans le dossier où le projet doit être créé.
2. La commande demande d'abord le nom du projet. Saisissez `shop`.
3. Elle affiche ensuite un tableau des cinq niveaux. Appuyez sur Entrée à chaque question pour garder la valeur par défaut :
    - le niveau `hello`
    - aucune personnalisation
    - oui pour créer le projet

```console
$ fastkit init

⚡ Create a FastAPI project

Project name: shop
...

Select a level [1]:

Customise package manager and project details? [y/N]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
│ Level           │ hello: One main.py: 3 endpoints, in-memory data, tests.    │
│ Template        │ fastapi-hello                                              │
│ Features        │ None added: the template's own code and tests              │
│ Author          │ (not set)                                                  │
│ Package manager │ uv                                                         │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
╭──────────────────────── Success ────────────────────────╮
│ ✨ Created 7 project files in the new folder 'shop'.    │
╰─────────────────────────────────────────────────────────╯
...
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd shop                                                                 │
│ 2. Start the development server and open http://127.0.0.1:8000/docs.         │
│      fastkit runserver                                                       │
│ 3. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 4. Add a resource by imitation: copy the `Item` models, `create_item`,       │
│    `read_item` and their tests, and rename them for `/users`.                │
│ 5. Read `main.py` from top to bottom: each comment links the FastAPI         │
│    tutorial page that explains it.                                           │
│ 6. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

La ligne « Author » vient de `git config` (ici, aucun nom d'auteur n'était défini dans git). fastkit a créé un environnement virtuel dans `shop/.venv` et y a installé les paquets.

Le panneau « Next steps » est votre liste de tâches. Le fichier `README.md` du projet liste les étapes à suivre après avoir cloné le projet.

Avec `fastkit init --no-venv`, fastkit écrit seulement les fichiers, et `uv sync` lancé dans le dossier du projet crée `.venv` ensuite, comme après avoir cloné le projet depuis git.

## Ce que fastkit a créé

```text
shop/.gitignore
shop/README.md
shop/main.py
shop/pyproject.toml
shop/requirements-dev.txt
shop/requirements.txt
shop/tests/test_main.py
shop/uv.lock
```

`main.py` contient toute l'application, et `tests/test_main.py` la teste.

`pyproject.toml` liste les paquets dont le projet a besoin. Les deux fichiers `requirements` les listent pour pip, et `uv.lock` enregistre les versions exactes installées par uv.

## Lancer l'application

Lancez-la dans le dossier `shop` (`cd shop`) :

```console
$ fastkit runserver
...
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
...
INFO:     Application startup complete.
```

Le serveur tourne jusqu'à ce que vous appuyiez sur Ctrl+C. Il redémarre aussi de lui-même dès que vous enregistrez une modification de `main.py`.

Sans fastkit, `uv run uvicorn main:app --reload` démarre le même serveur.

## Essayer l'application
![Swagger UI sur /docs de l'application shop, avec GET /, POST /items et GET /items/{item_id}, et la section Schemas en dessous](../img/2.0/generate-swagger-ui.png)

1. Ouvrez <http://127.0.0.1:8000/docs> dans votre navigateur. Cette page liste les trois endpoints.
2. Cliquez sur l'un des endpoints.
3. Cliquez sur « Try it out », puis sur « Execute » pour envoyer une vraie requête et voir la réponse.

<http://127.0.0.1:8000/redoc> présente la même API sous forme de page de référence.

Vous pouvez aussi envoyer des requêtes depuis un second terminal :

```console
$ curl -s http://127.0.0.1:8000/
{"message":"Hello, World! Welcome to shop","docs":"/docs"}
$ curl -s "http://127.0.0.1:8000/?name=Ada"
{"message":"Hello, Ada! Welcome to shop","docs":"/docs"}
```

## Ce qui vient de se passer

Le code FastAPI commence par un objet application, l'objet qui connaît chaque endpoint de votre API.

Une fonction munie d'un décorateur comme `@app.get("/")` est un *chemin d'accès* : FastAPI l'appelle pour les requêtes qui utilisent cette méthode HTTP (GET) et ce chemin (`/`), et convertit sa valeur de retour en JSON.

```python title="main.py"
# `app` is the application object that uvicorn serves.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(title="shop")
# ...
@app.get("/")
async def read_root(
    # A str, int or bool argument not in the path is a query parameter: /?name=Ada
    # https://fastapi.tiangolo.com/tutorial/query-params/
    name: Annotated[str, Query(min_length=1, max_length=50)] = "World",
) -> dict[str, str]:
    return {"message": f"Hello, {name}! Welcome to {app.title}", "docs": "/docs"}
```

FastAPI n'écoute pas lui-même les requêtes. C'est uvicorn qui joue le rôle de serveur : il accepte les connexions HTTP et transmet chaque requête à `app` par ASGI, l'interface standard entre les serveurs web Python et les applications.

`fastkit runserver` démarre uvicorn avec `main:app`, ce qui signifie « l'objet `app` du fichier `main.py` ».

À partir des chemins, des annotations de type et des types de retour, FastAPI rédige une description OpenAPI de votre API : un document JSON, servi sur `/openapi.json`, qui liste chaque endpoint, ses paramètres et ses réponses.

Les pages `/docs` et `/redoc` sont construites à partir de ce document. Elles montrent ce que FastAPI peut lire dans le code : les chemins, les paramètres, les modèles et les codes d'état que vous déclarez.

Une réponse produite par une exception levée à l'intérieur d'une fonction, comme la réponse 404 de `read_item`, n'y figure pas tant que vous ne la déclarez pas.

## Documentation FastAPI

<!-- fastkit:generated concepts first-steps -->

- [Démarrer](https://fastapi.tiangolo.com/tutorial/first-steps/)

<!-- /fastkit:generated -->

## Étape suivante

[Comprendre le code](understand.md) parcourt `main.py` de haut en bas et essaie chaque endpoint, y compris avec des requêtes qui échouent.
