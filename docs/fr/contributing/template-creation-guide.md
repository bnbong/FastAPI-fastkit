# Guide des templates

Cette page décrit :

- l'organisation d'un template fourni avec fastkit ;
- son enregistrement dans le catalogue ;
- les conventions que suit chaque template ;
- les vérifications qui s'exécutent sur lui.

Mettez d'abord le dépôt en place en suivant la page [Configuration de l'environnement de développement](development-setup.md).

## Organisation d'un template

Chaque template est un dossier sous `src/fastapi_fastkit/fastapi_project_template/`, nommé d'après l'identifiant du template (`fastapi-<purpose>`, par exemple `fastapi-auth-jwt`).

Le dossier `modules/` situé au même endroit n'est pas un template : il contient les fichiers qu'écrit `fastkit addroute`.

Les fichiers qui se terminent par `-tpl` perdent ce suffixe quand fastkit copie le template : `src/main.py-tpl` devient `src/main.py`, et `.env.example-tpl` devient `.env.example`.

Chaque fichier Python doit se terminer par `.py-tpl` ; l'inspection échoue si elle trouve un fichier `.py` sans le suffixe `-tpl`.

La génération remplace quatre placeholders dans les fichiers copiés :

- `<project_name>` ;
- `<author>` ;
- `<author_email>` ;
- `<description>`.

Un template doit contenir au minimum :

- `README.md-tpl` et un `main.py-tpl` qui crée l'application `FastAPI`, à la racine du template, dans `src/` ou dans `src/app/`.
- `pyproject.toml-tpl` avec `fastapi` dans `[project].dependencies`.
- Un dossier `tests/` avec au moins un module `test_*.py-tpl`.

La plupart des templates fournissent aussi les fichiers suivants ; copiez-les depuis `fastapi-default` et adaptez-les :

```text
fastapi-default/
├── .env.example-tpl
├── .gitattributes-tpl
├── .gitignore-tpl
├── README.md-tpl
├── pyproject.toml-tpl
├── requirements-dev.txt-tpl
├── requirements.txt-tpl
├── scripts/
├── src/
│   ├── api/
│   ├── core/
│   ├── crud/
│   ├── main.py-tpl
│   ├── mocks/
│   └── schemas/
└── tests/
```

`template-config.yml-tpl` est facultatif et n'est lu que par l'inspection. Par exemple, `requires_docker: true` exécute les tests du template dans sa stack Docker Compose, et `app_module` désigne l'application pour le smoke test. Ce fichier n'est jamais copié dans un projet généré.

## Enregistrer le template dans le catalogue

Ajoutez une entrée `[[templates]]` dans `src/fastapi_fastkit/catalog/catalog.toml`. L'ordre des entrées est celui de `fastkit list-templates`.

```toml title="src/fastapi_fastkit/catalog/catalog.toml"
[[templates]]
id = "fastapi-auth-jwt"
kind = "example"
description = "FastAPI JWT Authentication"
read_first = "Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`."
addroute = false
```

| Clé | Signification |
| --- | --- |
| `id` | Le nom du dossier. Les entrées et les dossiers doivent former le même ensemble. |
| `kind` | `level` (accessible par un niveau), `example` (accessible avec `fastkit init --template`) ou `internal` (fourni, mais pas proposé). Un nouveau projet d'exemple utilise `example`. |
| `description` | Le premier titre de `README.md-tpl`, sans le `# `. |
| `read_first` | L'étape « à lire en premier » de la liste des étapes suivantes ; obligatoire pour `level` et `example`. Chaque chemin entre backticks doit exister dans le template. |
| `extend` | Texte facultatif pour l'étape « étendre ». |
| `concepts` | Les identifiants des entrées `[[concepts]]` dont le template porte les commentaires ; omettez cette clé s'il n'y en a aucun. |
| `addroute` | `false` lorsque la liste des étapes suivantes ne doit pas suggérer `fastkit addroute` ; la valeur par défaut est `true`. |

Le chargeur du catalogue rejette les clés inconnues et les identifiants de concepts inconnus. `tests/test_catalog/test_agreement.py` échoue quand une entrée ne concorde pas avec son dossier ou avec le titre de son README.

Ajoutez aussi les traductions de `description`, `read_first` et `extend` dans chaque overlay `src/fastapi_fastkit/catalog/i18n/<lang>.toml` ; les tests des overlays échouent tant que toutes les langues ne les ont pas (consultez le [Guide de traduction](translation-guide.md#catalog-overlays)).

## Conventions

### API HTTP

Les templates qui ont des routes métier suivent l'API décrite dans [Projets générés](../reference/generated-projects.md#http-api) :

- des routes sous `settings.API_V1_PREFIX` ;
- `GET /health` à la racine qui renvoie `{"status": "ok"}` ;
- des listes avec `limit` et `offset` qui renvoient `Page[XRead]` ;
- 201 avec `Location` ;
- 204 lors d'une suppression ;
- `PUT` pour remplacer et `PATCH` pour mettre à jour ;
- 404 `{"detail": "<Resource> not found"}` ;
- les noms de schémas `XCreate`, `XUpdate`, `XRead`.

Un routeur ne porte que le préfixe de sa ressource (`APIRouter(prefix="/items", tags=["items"])`).

Lorsqu'un template fournit `core/pagination.py-tpl` et `core/responses.py-tpl`, ces fichiers doivent être identiques à ceux de `fastapi_project_template/modules/core/` ; un test du dépôt compare chaque copie.

### Paramètres et secrets

- Un seul module de paramètres, construit sur pydantic-settings, lit l'environnement et `.env`. Copiez les vérifications de `SECRET_KEY` et la liste des clés d'exemple publiques depuis `fastapi-default/src/core/config.py-tpl` : avec `ENVIRONMENT=staging` ou `production`, l'application refuse une `SECRET_KEY` absente, publique ou trop courte (moins de 32 octets).
- Fournissez `.env.example-tpl` avec des valeurs factices, jamais un `.env-tpl`. fastkit crée `.env` à partir de ce fichier avec une `SECRET_KEY` unique.
- `.gitignore-tpl` ignore `.env` et `.env.*`, et réintègre `!.env.example`.
- `.gitattributes-tpl` impose LF pour les scripts shell, les fichiers Docker, le `Makefile` et les fichiers d'environnement.
- Les origines CORS proviennent uniquement de `BACKEND_CORS_ORIGINS`, et `*` désactive les informations d'identification (credentials).

### Dépendances et outils

- Ciblez Python 3.12 partout : `requires-python = ">=3.12"`, black `target-version = ["py312"]`, mypy `python_version = "3.12"`, et `python:3.12-slim` comme image Docker de base. L'inspection vérifie les trois premiers.
- Les paquets d'exécution vont dans `[project].dependencies` et dans `requirements.txt-tpl` ; les outils de test et de lint vont dans le groupe de dépendances `dev` et dans `requirements-dev.txt-tpl`, qui commence par `-r requirements.txt`. Un `Dockerfile-tpl` installe uniquement `requirements.txt`. L'inspection échoue lorsqu'un paquet de `[project].dependencies` manque dans `requirements.txt-tpl`.
- Ne déclarez jamais `FastAPI-fastkit` comme dépendance du projet généré.
- Conservez la table `[tool.fastapi-fastkit]` avec `managed = true` et le préfixe `[FastAPI-fastkit templated]` dans `description` ; fastkit remplit le reste du bloc lors de la génération.
- Placez tous les paramètres des outils dans `pyproject.toml-tpl` (`[tool.pytest.ini_options]`, `[tool.coverage.*]`, `[tool.black]`, `[tool.isort]`, `[tool.mypy]`, `[tool.ruff]`) ; aucun template ne fournit de `setup.cfg-tpl` ni de `pytest.ini-tpl`.
- Tous les templates sauf `fastapi-hello` fournissent le même bloc `[tool.ruff]` que celui qu'écrit `fastkit init --feature tooling=ruff`, et les projets générés doivent passer black, isort, `ruff check` et `ruff format --check`.
- Les templates des niveaux qui suivent `fastapi-hello` listent aussi pytest-cov, black, isort, mypy et ruff dans leur groupe `dev` et portent les paramètres de couverture, si bien que `pytest --cov` fonctionne dans chaque projet créé à partir d'eux.

### Lignes de commentaire et marqueur du README

- `main.py-tpl`, ainsi que le module qui rassemble les routeurs des ressources, conservent les lignes de commentaire `# fastkit:imports` et `# fastkit:routes` : `fastkit init` et `fastkit addroute` insèrent du code à ces endroits.
- `README.md-tpl` contient exactement une ligne `<!-- fastkit:next-steps -->`, après l'introduction et avant le titre `##` suivant, avec une ligne vide de chaque côté. La génération la remplace par la liste des étapes suivantes.

### Commentaires de concept

Un commentaire de concept explique une construction de FastAPI à l'endroit où elle apparaît pour la première fois dans le template, en deux lignes placées juste au-dessus du code :

```python title="fastapi-default/src/main.py-tpl"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

- La première ligne est une seule phrase et ne nomme pas fastkit ; la seconde ligne contient l'URL seule, qui doit être l'URL d'une entrée `[[concepts]]` du catalogue. Les deux lignes tiennent en 88 colonnes.
- Un template renvoie vers chaque concept au plus une fois. Les identifiants des commentaires d'un template `level` doivent être exactement ceux de sa liste `concepts` dans le catalogue ; les identifiants des commentaires d'un template `example` doivent figurer dans sa liste.
- Le bloc se place juste au-dessus du code : ni à l'intérieur d'un bloc d'imports, ni entre un décorateur et sa fonction.
- Les fichiers sous `modules/` ne portent aucun commentaire de concept.

`tests/test_templates/test_concept_comments.py` vérifie chaque règle de cette section.

## Vérifications {#checks}

### Inspecter un template en local

`scripts/inspect-templates.py` crée un vrai projet à partir du template (sans environnement virtuel), lance une série de vérifications sur ce projet et s'arrête au premier échec :

| Étape | Ce qu'elle vérifie |
| --- | --- |
| File structure | `tests/`, `README.md-tpl` et `pyproject.toml-tpl` existent. |
| File extensions | Aucun fichier `.py` sans `-tpl`. |
| Test suite presence | Au moins un `test_*.py-tpl` sous `tests/`. |
| Junk files | Aucun `.DS_Store`, `__pycache__`, `.venv`, `.pyc` ni fichier semblable. |
| Dependencies | `fastapi` est déclaré. |
| Configuration consistency | Les versions fixées à Python 3.12, aucun paquet de `[project].dependencies` absent de `requirements.txt-tpl`, aucune dépendance à `FastAPI-fastkit`. |
| FastAPI implementation | Le projet généré a un `main.py` à la racine, dans `src/` ou dans `src/app/`, et ce fichier crée une application `FastAPI(...)`. |
| Placeholder substitution | Il ne reste aucun `<placeholder>` dans le projet généré. |
| Compile check | Chaque fichier Python se compile. |
| Template tests | Crée un environnement virtuel, installe les dépendances et lance `scripts/test.sh`, ou `pytest tests/ -v` si ce script n'existe pas. |
| Type check | `mypy .` dans le projet généré, tests compris, avec les paramètres mypy du template (uniquement avec `--mypy`). |
| Smoke test | Démarre l'application avec uvicorn ; `/docs` doit répondre 200, ainsi que `/health` lorsqu'il existe. |
| Dependency freshness | Avertit lorsque des versions fixées sont en retard sur la dernière release PyPI (ignoré avec `--offline`). |

```console
$ python scripts/inspect-templates.py --help
usage: inspect-templates.py [-h] [--templates TEMPLATES] [--output OUTPUT]
                            [--verbose] [--offline] [--no-smoke] [--mypy]

Inspect FastAPI templates locally

options:
  -h, --help            show this help message and exit
  --templates TEMPLATES
                        Specific templates to inspect (comma-separated, leave
                        empty for all)
  --output OUTPUT       Output JSON file for results
  --verbose             Enable verbose output
  --offline             Skip every network lookup (dependency freshness
                        reporting)
  --no-smoke            Skip booting the generated project with uvicorn
  --mypy                Type check the generated project with mypy (slow)
```

Les tests des templates ont besoin de uv dans le `PATH`. Sans `--output`, les résultats sont écrits dans `template_inspection_results.json`.

Voici une exécution sur un seul template :

```console
$ python scripts/inspect-templates.py --templates fastapi-hello --offline --output results.json
📋 Found 1 templates to inspect: fastapi-hello
============================================================
🔍 Inspecting template: fastapi-hello
...
✅ fastapi-hello: PASSED
----------------------------------------
============================================================
📊 INSPECTION SUMMARY
   Total templates: 1
   ✅ Passed: 1
   ❌ Failed: 0
🎉 All templates passed inspection!
📄 Results saved to: results.json
```

Avec `make` :

- `make inspect-templates` inspecte tous les templates.
- `make inspect-templates-verbose` ajoute `--verbose`.
- `make inspect-template TEMPLATES="fastapi-default,fastapi-hello"` inspecte ceux que vous nommez.

Pendant que vous itérez, `--offline --no-smoke` évite le réseau et l'étape la plus lente.

!!! note "--mypy est plus strict que les vérifications des projets eux-mêmes"
    `--mypy` est plus strict que ce qu'exécutent les projets générés eux-mêmes : leur `scripts/lint.sh` vérifie seulement `mypy src`, alors que `--mypy` vérifie aussi les types des tests. `fastapi-domain-starter` passe toutes les autres étapes, mais échoue avec `--mypy`, car ses tests n'ont pas d'annotations de type.

### Tests du dépôt

`pytest` couvre aussi les templates. Les tests de `tests/test_templates/` :

- créent un projet à partir de chaque template ;
- lancent les linters sur les projets générés ;
- comparent les fichiers de dépendances avec `pyproject.toml-tpl` ;
- vérifient les commentaires de concept et le marqueur du README.

La plupart de ces tests prennent en compte d'eux-mêmes un nouveau dossier de template ; `tests/test_templates/test_template_requirements_split.py` liste chaque template par son nom, ajoutez-y donc le vôtre.

### En CI

- Le workflow Template PR Inspection lance `scripts/inspect-changed-templates.py --offline` sur chaque pull request qui modifie un fichier sous `src/fastapi_fastkit/fastapi_project_template/`, et publie le résultat en commentaire sur la pull request.
- Le workflow Weekly Template Inspection inspecte tous les templates le mercredi à 00:00 UTC, avec la vérification de fraîcheur des dépendances, et ouvre une issue lorsqu'un template échoue. Il peut aussi être lancé à la main pour des templates choisis.
