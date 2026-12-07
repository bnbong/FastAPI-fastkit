# Comprendre le code

Cette page parcourt le fichier `main.py` du projet `shop` créé dans [Générer l'application](generate.md) et envoie à chaque endpoint des requêtes valides et invalides.

Vous apprenez :

- comment FastAPI lit les paramètres de requête, les paramètres de chemin et un corps de requête JSON
- comment il les valide et répond 422 lorsqu'ils sont incorrects
- comment un modèle de réponse et un code d'état façonnent la réponse
- comment `HTTPException` renvoie une erreur
- quand écrire `async def`

## Comment lire main.py

Lisez `main.py` de haut en bas. La première fois que le fichier utilise une notion de FastAPI, un commentaire d'une ou deux lignes l'explique et se termine par le lien vers la page du tutoriel FastAPI qui la traite.

Chaque notion n'est commentée qu'une seule fois : un endpoint plus loin qui fait la même chose n'a donc pas de commentaire.

Pour suivre :

1. Démarrez le serveur dans le dossier du projet avec `fastkit runserver`.
2. Envoyez les requêtes ci-dessous depuis un second terminal.

!!! note "Redémarrer pour obtenir les mêmes identifiants"
    Les articles sont gardés en mémoire : si vous avez déjà créé des articles dans `/docs`, redémarrez d'abord le serveur. Si vous ne le redémarrez pas, vos identifiants différeront de ceux de cette page : utilisez alors l'identifiant renvoyé par votre requête POST.

Vous pouvez aussi envoyer les mêmes requêtes depuis <http://127.0.0.1:8000/docs> avec « Try it out ».

## L'application et les modèles

Un modèle pydantic est une classe dont les attributs déclarent les champs d'un objet JSON et leurs types. FastAPI s'en sert pour lire le corps d'une requête, le vérifier et le convertir en objet Python. `Field(...)` ajoute des limites : ici, un nom de 1 à 100 caractères et un prix supérieur à 0.

```python title="main.py"
app = FastAPI(title="shop")


# An argument typed with a pydantic model (`item: Item`) is the validated JSON body.
# https://fastapi.tiangolo.com/tutorial/body/
class Item(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    price: float = Field(gt=0)
    description: str | None = None


# The return type of an endpoint is its response model: it shapes the output.
# https://fastapi.tiangolo.com/tutorial/response-model/
class StoredItem(Item):
    id: int


items: dict[int, StoredItem] = {}
```

`StoredItem` est un `Item` doté d'un `id` : le client envoie un `Item`, et l'API répond avec un `StoredItem`.

`items` est un simple dictionnaire qui garde les articles en mémoire ; ils disparaissent donc au redémarrage du serveur.

## Paramètres de requête

Un paramètre de requête est une paire `clé=valeur` placée après le `?` d'une URL, comme dans `/?name=Ada`.

Dans FastAPI, un argument d'un type simple comme `str` ou `int` qui ne fait pas partie du chemin est par défaut un paramètre de requête. Un argument dont le type est un modèle pydantic est en revanche lu dans le corps de la requête, comme le montre la section suivante.

`Query(...)` ajoute des limites, et la valeur par défaut (`"World"`) rend le paramètre facultatif.

```python title="main.py"
@app.get("/")
async def read_root(
    # A str, int or bool argument not in the path is a query parameter: /?name=Ada
    # https://fastapi.tiangolo.com/tutorial/query-params/
    name: Annotated[str, Query(min_length=1, max_length=50)] = "World",
) -> dict[str, str]:
    return {"message": f"Hello, {name}! Welcome to {app.title}", "docs": "/docs"}
```

Un nom vide enfreint la limite `min_length=1`. FastAPI rejette la requête avant même que votre fonction s'exécute et répond 422 Unprocessable Entity.

Le corps de la réponse indique où se trouve le problème (`loc` : le paramètre de requête `name`) et ce qui ne va pas (`msg`) :

```console
$ curl -s -i "http://127.0.0.1:8000/?name="
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"string_too_short","loc":["query","name"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

## Corps de la requête et codes d'état

Lorsque le type d'un argument est un modèle pydantic, FastAPI le lit dans le corps JSON de la requête.

Le type de retour, `StoredItem`, est le *modèle de réponse*. FastAPI s'en sert pour :

- vérifier l'objet renvoyé par rapport à ce modèle
- n'envoyer que ses champs
- le documenter sur `/docs`

`status_code=status.HTTP_201_CREATED` remplace le code 200 par défaut par 201 Created, le code habituel lorsqu'une requête crée quelque chose.

```python title="main.py"
# `status_code` sets the status of a successful response: 201 Created.
# https://fastapi.tiangolo.com/tutorial/response-status-code/
@app.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(item: Item) -> StoredItem:
    stored = StoredItem(id=len(items) + 1, **item.model_dump())
    items[stored.id] = stored
    return stored
```

Créez un article :

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Hammer", "price": 9.5}'
HTTP/1.1 201 Created
...
{"name":"Hammer","price":9.5,"description":null,"id":1}
```

Le corps envoyé ne contenait pas `description` : le champ vaut donc `null` (le `None` de Python), sa valeur par défaut dans le modèle.

Un prix négatif enfreint `Field(gt=0)`, et le corps de la réponse 422 désigne le champ `price` du corps de la requête :

```console
$ curl -s -i -X POST http://127.0.0.1:8000/items -H "Content-Type: application/json" -d '{"name": "Saw", "price": -1}'
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"greater_than","loc":["body","price"],"msg":"Input should be greater than 0","input":-1,"ctx":{"gt":0.0}}]}
```

![Swagger UI après l'exécution de POST /items avec le corps {"name": "Hammer", "price": 9.5} : la commande curl et la réponse 201 avec le nouvel article et son id](../img/2.0/understand-post-201.png)

![Swagger UI après l'exécution de POST /items avec un prix de -1 : la réponse 422, dont le détail indique que le prix doit être supérieur à 0](../img/2.0/understand-post-422.png)

## Paramètres de chemin et erreurs

Un paramètre de chemin est une partie du chemin lui-même, écrite `{item_id}` dans le décorateur. FastAPI le passe à l'argument de la fonction qui porte le même nom et le convertit dans le type déclaré, `int`.

Quand aucun article n'a cet identifiant, la fonction lève `HTTPException` : FastAPI arrête là le traitement de la requête et répond avec le code d'état et le `detail` que vous lui avez donnés.

```python title="main.py"
# `{item_id}` in the path arrives as an argument, converted to `int`.
# https://fastapi.tiangolo.com/tutorial/path-params/
@app.get("/items/{item_id}")
async def read_item(item_id: int) -> StoredItem:
    if item_id not in items:
        # HTTPException stops the request and answers with an error status.
        # https://fastapi.tiangolo.com/tutorial/handling-errors/
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Item not found")
    return items[item_id]
```

Lisez ensuite des articles par leur identifiant :

```console
$ curl -s http://127.0.0.1:8000/items/1
{"name":"Hammer","price":9.5,"description":null,"id":1}
$ curl -s -i http://127.0.0.1:8000/items/99
HTTP/1.1 404 Not Found
...
{"detail":"Item not found"}
$ curl -s -i http://127.0.0.1:8000/items/abc
HTTP/1.1 422 Unprocessable Entity
...
{"detail":[{"type":"int_parsing","loc":["path","item_id"],"msg":"Input should be a valid integer, unable to parse string as an integer","input":"abc"}]}
```

`abc` n'est pas un entier : FastAPI répond donc 422 sans appeler `read_item`. Vous n'avez jamais à convertir ni à vérifier `item_id` vous-même.

## async def ou def

Tous les endpoints de `main.py` sont des fonctions `async def`. Dans une fonction `async def`, vous pouvez attendre avec `await` d'autre code asynchrone, comme un pilote de base de données ou un client HTTP asynchrone, et le serveur traite d'autres requêtes pendant que l'une d'elles attend.

Ces endpoints ne font que lire et écrire dans un dictionnaire : ils n'attendent donc jamais.

Utilisez un simple `def` lorsqu'un endpoint appelle une bibliothèque bloquante (une bibliothèque qui ne s'utilise pas avec `await`) : FastAPI l'exécute alors dans un pool de threads, si bien qu'il ne retarde pas les autres requêtes.

## Documentation FastAPI

<!-- fastkit:generated concepts query-parameters,request-body,response-model,status-codes,path-parameters,handling-errors,async -->

- [Paramètres de requête](https://fastapi.tiangolo.com/tutorial/query-params/)
- [Corps de la requête](https://fastapi.tiangolo.com/tutorial/body/)
- [Modèle de réponse - Type de retour](https://fastapi.tiangolo.com/tutorial/response-model/)
- [Code d'état de la réponse](https://fastapi.tiangolo.com/tutorial/response-status-code/)
- [Paramètres de chemin](https://fastapi.tiangolo.com/tutorial/path-params/)
- [Gérer les erreurs](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Concurrence et async / await](https://fastapi.tiangolo.com/async/)

<!-- /fastkit:generated -->

## Étape suivante

[Étendre l'application](extend.md) ajoute une ressource `/users`, d'abord à la main, puis avec un projet `layered` et `fastkit addroute`.
