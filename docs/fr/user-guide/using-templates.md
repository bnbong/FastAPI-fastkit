# Utiliser les modèles

FastAPI-fastkit propose des modèles de projet prêts à l'emploi pour vous aider à démarrer rapidement avec différentes piles techniques.

## Modèles disponibles

Consultez les modèles disponibles avec la commande `list-templates` :

<div class="termy">

```console
$ fastkit list-templates
                              Available Templates
┌───────────────────────────┬──────────────────────────────────────────────────┐
│fastapi-hello              │ Smallest FastAPI app: three endpoints, one model,│
│                           │ their tests                                      │
│fastapi-empty              │ Minimal FastAPI Template                         │
│fastapi-single-module      │ FastAPI Single Module Template                   │
│fastapi-default            │ Simple FastAPI Project                           │
│fastapi-domain-starter     │ FastAPI Domain Starter                           │
│fastapi-custom-response    │ Async Item Management API with Custom Response   │
│                           │ System                                           │
│fastapi-auth-jwt           │ FastAPI JWT Authentication                       │
│fastapi-sqlmodel           │ FastAPI SQLModel                                 │
│fastapi-mcp                │ FastAPI MCP Project                              │
│fastapi-llm-agent          │ FastAPI LLM Agent                                │
└───────────────────────────┴──────────────────────────────────────────────────┘
```

</div>

## Descriptions des modèles

### 1. `fastapi-hello`

**La plus petite application FastAPI**

- Un `main.py` avec trois endpoints : `GET /` (paramètre de requête facultatif `name`), `POST /items` (stocke l'élément en mémoire et renvoie 201), `GET /items/{item_id}` (404 s'il n'existe pas)
- Un modèle pydantic, un fichier de tests, aucun module de settings
- Le premier modèle à générer quand on découvre FastAPI

### 2. `fastapi-default`

**Projet FastAPI simple**

- Configuration FastAPI basique avec les fonctionnalités essentielles
- Gestion d'items avec des données factices
- Idéal pour apprendre et pour les API simples
- Inclut les opérations CRUD de base

**Idéal pour :**

- Débutants en FastAPI
- API web simples
- Apprentissage et prototypage

### 3. `fastapi-custom-response`

**API asynchrone de gestion d'items avec système de réponse personnalisé**

- Modèles de réponse personnalisés et formatage
- Gestion avancée des erreurs
- Prise en charge de la pagination
- Codes d'état HTTP et réponses personnalisés

**Idéal pour :**

- API nécessitant des formats de réponse spécifiques
- Besoins avancés en gestion d'erreurs
- Logique métier personnalisée dans les réponses

### 4. `fastapi-empty`

**Projet FastAPI minimal**

- Configuration FastAPI minimale
- Aucune fonctionnalité ajoutée à l'avance
- Page blanche pour du développement personnalisé

**Idéal pour :**

- Démarrer de zéro
- Dépendances minimales
- Exigences d'architecture personnalisée

## Créer un projet à partir d'un modèle

Utilisez la commande `startdemo` pour créer un projet à partir d'un modèle :

<div class="termy">

```console
$ fastkit startdemo
Enter the project name: my-blog-api
Enter the author name: John Doe
Enter the author email: john@example.com
Enter the project description: Blog API

Available Templates:
           fastapi-default
┌─────────────┬──────────────────────┐
│ Description │ Simple FastAPI       │
│             │ Project              │
│ Stack       │ FastAPI, Uvicorn     │
│ Database    │ Mock Data            │
│ Features    │ Basic CRUD           │
└─────────────┴──────────────────────┘

Select template (fastapi-hello, fastapi-default, fastapi-custom-response, fastapi-empty): fastapi-default

           Project Information
┌──────────────┬─────────────────────┐
│ Project Name │ my-blog-api         │
│ Author       │ John Doe            │
│ Author Email │ john@example.com    │
│ Description  │ Blog API            │
└──────────────┴─────────────────────┘

       Template Dependencies
┌──────────────┬───────────────────┐
│ Dependency 1 │ fastapi           │
│ Dependency 2 │ uvicorn           │
│ Dependency 3 │ pydantic          │
│ Dependency 4 │ pydantic-settings │
│ Dependency 5 │ python-dotenv     │
└──────────────┴───────────────────┘

Available Package Managers:
                   Package Managers
┌────────┬────────────────────────────────────────────┐
│ PIP    │ Standard Python package manager            │
│ UV     │ Fast Python package manager                │
│ PDM    │ Modern Python dependency management        │
│ POETRY │ Python dependency management and packaging │
└────────┴────────────────────────────────────────────┘

Select package manager (pip, uv, pdm, poetry) [uv]: uv
Do you want to proceed with project creation? [y/N]: y

✨ FastAPI project 'my-blog-api' from 'fastapi-default' has been created successfully!
```

</div>

## Comparaison des fonctionnalités des modèles

| Fonctionnalité | Hello | Default | Custom Response | Empty |
| --------- | --------- | --------- | --------- | --------- |
| **FastAPI de base** | ✅ | ✅ | ✅ | ✅ |
| **Données factices** | ❌ | ✅ | ✅ | ❌ |
| **Support asynchrone** | Basique | Basique | ✅ | ❌ |
| **Réponses personnalisées** | ❌ | ❌ | ✅ | ❌ |
| **Docker** | ❌ | ❌ | ❌ | ❌ |
| **Base de données** | Aucune | Factice | Factice | Aucune |
| **ORM** | ❌ | ❌ | ❌ | ❌ |
| **Migrations** | ❌ | ❌ | ❌ | ❌ |
| **Tests** | ✅ | ✅ | ✅ | ❌ |
| **Idéal pour** | Premier pas | Apprentissage | API personnalisées | Personnalisé |

## Configuration spécifique à chaque modèle

### Utiliser `fastapi-sqlmodel`

`fastapi-sqlmodel` fonctionne avec SQLite, PostgreSQL ou MySQL via une seule `DATABASE_URL`.

### Utiliser `fastapi-custom-response`

Ce modèle inclut une gestion avancée des réponses :

1. **Modèles de réponse personnalisés :**

```python
from src.helper.pagination import PaginatedResponse
from src.schemas.base import StandardResponse

@router.get("/", response_model=PaginatedResponse[Item])
def read_items(skip: int = 0, limit: int = 10):
    items = items_crud.get_multi(skip=skip, limit=limit)
    total = items_crud.count()

    return PaginatedResponse(
        data=items,
        total=total,
        page=skip // limit + 1,
        pages=(total + limit - 1) // limit
    )

@router.post("/", response_model=StandardResponse[Item])
def create_item(item: ItemCreate):
    new_item = items_crud.create(item)
    return StandardResponse(
        data=new_item,
        message="Item created successfully",
        status_code=201
    )
```

2. **Gestion d'erreurs améliorée :**

```python
from src.helper.exceptions import ItemNotFoundError, ValidationError

@router.get("/{item_id}", response_model=StandardResponse[Item])
def read_item(item_id: int):
    try:
        item = items_crud.get(item_id)
        return StandardResponse(data=item)
    except ItemNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"Item with id {item_id} not found"
        )
```

## Structure des projets de modèle

Chaque modèle suit une structure cohérente mais adaptée :

### Structure de `fastapi-default`
```
my-project/
├── src/
│   ├── main.py
│   ├── core/config.py
│   ├── api/
│   │   ├── api.py
│   │   └── routes/items.py
│   ├── crud/items.py
│   ├── schemas/items.py
│   └── mocks/mock_items.json
├── tests/
├── scripts/
└── requirements.txt
```

## Personnaliser les modèles

Après avoir créé un projet à partir d'un modèle, vous pouvez le personnaliser :

### 1. Ajouter de nouvelles routes

<div class="termy">

```console
$ fastkit addroute posts my-blog-api
$ fastkit addroute users my-blog-api
$ fastkit addroute comments my-blog-api
```

</div>

### 2. Modifier la configuration

Modifiez `src/core/config.py` selon vos besoins :

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "My Blog API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Database settings (for PostgreSQL templates)
    DATABASE_URL: str = "postgresql://user:password@localhost/dbname"

    # Security settings
    SECRET_KEY: str = "your-secret-key-here"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    class Config:
        env_file = ".env"

settings = Settings()
```

### 3. Ajouter des variables d'environnement

Créez un fichier `.env` à la racine de votre projet :

```env
# .env
PROJECT_NAME=My Blog API
VERSION=1.0.0
DEBUG=True

# Database (for PostgreSQL templates)
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/myblogdb

# Security
SECRET_KEY=your-super-secret-key-here
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

## Tests des modèles

Chaque modèle est livré avec des tests préconfigurés :

<div class="termy">

```console
$ cd my-blog-api
$ source .venv/bin/activate
$ python -m pytest

======================== test session starts ========================
tests/test_items.py::test_create_item PASSED
tests/test_items.py::test_read_items PASSED
tests/test_items.py::test_read_item PASSED
tests/test_items.py::test_update_item PASSED
tests/test_items.py::test_delete_item PASSED
======================== 5 passed in 0.23s ========================
```

</div>

## Flux de développement avec les modèles

### 1. Choisir le bon modèle

- **Apprentissage / API simples** : `fastapi-hello`, `fastapi-default`
- **Formats de réponse personnalisés** : `fastapi-custom-response`
- **Applications avec base de données** : `fastapi-sqlmodel`
- **Architecture personnalisée** : `fastapi-empty`

### 2. Créer et configurer

<div class="termy">

```console
$ fastkit startdemo
# Follow the prompts
$ cd your-project
$ source .venv/bin/activate
```

</div>

### 3. Développement

<div class="termy">

```console
# Démarrer le serveur de développement
$ fastkit runserver

# Exécuter les tests
$ python -m pytest

# Ajouter de nouvelles fonctionnalités
$ fastkit addroute new-resource your-project
```

</div>

### 4. Déploiement

Pour les modèles destinés à la production (`fastapi-sqlmodel`) :

<div class="termy">

```console
# Build for production
$ docker build -t your-app .
```

</div>

## Bonnes pratiques

### 1. Choisir les modèles judicieusement

- Commencez par les modèles plus simples pour apprendre
- Utilisez les modèles avec base de données pour les applications pilotées par les données
- Pour les déploiements en production, utilisez un modèle qui fournit un `Dockerfile` (`fastapi-sqlmodel`, `fastapi-auth-jwt`, `fastapi-llm-agent`) ou choisissez Docker dans `init`

### 2. Gestion de l'environnement

- Utilisez toujours des fichiers `.env` pour la configuration
- Ne committez jamais de données sensibles dans le contrôle de version
- Utilisez des environnements différents pour développement / production

### 3. Stratégie de personnalisation

- Ajoutez de nouvelles routes avec `fastkit addroute`
- Modifiez le code existant pour l'adapter à votre logique métier
- Gardez la structure du projet organisée

### 4. Tests

- Exécutez les tests régulièrement pendant le développement
- Ajoutez des tests pour les nouvelles fonctionnalités que vous implémentez
- Utilisez la structure de tests fournie comme guide

## Dépannage

### Problèmes de connexion à la base de données (modèles PostgreSQL)

Si vous n'arrivez pas à vous connecter à PostgreSQL :

1. **Vérifiez que Docker tourne :**

   <div class="termy">
   ```console
   $ docker ps
   ```
   </div>

2. **Vérifiez les variables d'environnement :**

   ```env
   DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/dbname
   ```

### Échecs de build Docker

Si le build Docker échoue :

1. **Vérifiez la syntaxe du Dockerfile**
2. **Vérifiez que tous les fichiers sont présents**
3. **Vérifiez que le démon Docker tourne**

### Dépendances manquantes

Si vous obtenez des erreurs d'import :

1. **Activez l'environnement virtuel :**
   <div class="termy">
   ```console
   $ source .venv/bin/activate
   ```
   </div>

2. **Installez les dépendances :**
   <div class="termy">
   ```console
   $ pip install -r requirements.txt
   ```
   </div>

## Étapes suivantes

Maintenant que vous comprenez les modèles :

1. **[Votre premier projet](../tutorial/first-project.md)** : construire une application complète
2. **[Ajouter des routes](adding-routes.md)** : étendre votre projet basé sur un modèle
3. **[Référence CLI](cli-reference.md)** : maîtriser toutes les commandes disponibles

!!! tip "Astuces sur les modèles"
    - Les modèles sont d'excellents points de départ, pas des solutions finales
    - Personnalisez les modèles pour qu'ils correspondent à vos besoins spécifiques
    - Étudiez le code des modèles pour apprendre les bonnes pratiques de FastAPI
    - Utilisez le contrôle de version pour suivre vos personnalisations
