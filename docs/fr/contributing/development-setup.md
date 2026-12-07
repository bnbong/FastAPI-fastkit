# Configuration de l'environnement de développement

Cette page explique comment :

- mettre en place le dépôt FastAPI-fastkit ;
- lancer ses tests et ses vérifications ;
- respecter ses règles de code ;
- construire la documentation avec le générateur web ;
- préparer une nouvelle version.

Pour le déroulement d'une pull request, lisez `CONTRIBUTING.md` dans le dépôt.

## Prérequis

- Python 3.12 ou une version plus récente (`requires-python = ">=3.12"`).
- git.
- PDM, qu'utilisent les workflows de CI, ou uv. pip fonctionne aussi.
- Node.js (la CI utilise la version 22), uniquement pour comparer le générateur web avec la ligne de commande.

## Installation

Clonez le dépôt et installez fastkit en mode éditable avec les outils de développement :

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ pdm install -G dev -G test-runtime
$ pdm run pre-commit install
```

Avec uv, lancez `uv sync --extra dev --group test-runtime`.

Avec pip :

1. Créez et activez un environnement virtuel.
2. Lancez `make dev-setup`. Cette cible :
    - met pip à niveau ;
    - installe fastkit avec `pip install -e ".[dev]"` ;
    - installe les dépendances de la documentation depuis `requirements-docs.txt` ;
    - lance `pre-commit install`.
3. Pour les tests d'exécution, ajoutez `pip install --group test-runtime` (pip 25.1 ou une version plus récente).

Les outils de développement ont les mêmes versions dans `pyproject.toml` et dans les deux fichiers de verrouillage :

- black 26.10.1 ;
- isort 9.0.1 ;
- mypy 2.3.1 ;
- ruff 0.17.6.

Les hooks pre-commit fixent black, isort et mypy aux mêmes versions.

Après un pull, alignez votre environnement avec `pdm sync -G dev --clean` (ou `uv sync --extra dev`).

Les tests qui démarrent des applications générées ont besoin de FastAPI et de quelques autres paquets, que fournit le groupe de dépendances `test-runtime` ; sans eux, ces tests sont ignorés.

La CI l'installe avec `pdm install -G dev -G test-runtime`. En local, vous pouvez utiliser :

- `pdm sync -G dev -G test-runtime --clean` ;
- `uv sync --extra dev --group test-runtime` ;
- `pip install --group test-runtime` (pip 25.1 ou une version plus récente).

## Lancer les tests

`pytest` lance toute la suite depuis la racine du dépôt (`testpaths = ["tests"]`).

Les tests marqués `extended` sont des tests de bout en bout plus lents ; laissez-les de côté pendant que vous itérez :

```console
$ pdm run pytest -m "not extended"
$ pdm run pytest tests/test_docs -q
```

`make test` lance `pytest`, et `make test-coverage` le lance avec la mesure de couverture (`--cov-fail-under=80`) et écrit `htmlcov/` et `coverage.xml`.

Le workflow Test and Coverage exécute la suite sur Ubuntu avec Python 3.12, 3.13 et 3.14, et sur Windows avec Python 3.12 et 3.14. Un second job l'exécute en transformant en erreurs les encodages de texte implicites, puis une nouvelle fois avec une locale C qui n'est pas en UTF-8.

## Vérifications

```console
$ make lint
Running isort check...
isort --sp pyproject.toml --check .
Skipped 5 files
Running black check...
black --config pyproject.toml --check .
All done! ✨ 🍰 ✨
253 files would be left unchanged.
Running mypy check...
mypy --config-file pyproject.toml src
Success: no issues found in 98 source files
```

| Commande | Ce qu'elle fait |
| --- | --- |
| `make format` | Trie les imports avec isort et formate le code avec black. |
| `make format-check` | Montre ce que `make format` changerait, sans rien modifier. |
| `make lint` | isort et black en mode vérification, puis `mypy src` (strict). |
| `make dev-check` | `make format-check`, `make lint` et `make test`. |
| `make dev-setup` | Installe avec pip fastkit et ses outils de développement, ainsi que les dépendances de la documentation et les hooks pre-commit. |
| `make help` | Liste toutes les cibles. |

Les hooks pre-commit lancent les mêmes commandes isort, black et mypy, ainsi que des vérifications des espaces, des fins de fichier, du YAML et du TOML.

## Règles de code

- Le code sous `src/fastapi_fastkit/` (hors templates) lit et écrit les fichiers texte avec `src/fastapi_fastkit/utils/textio.py`, qui impose l'UTF-8 et conserve ou définit explicitement les fins de ligne.
- Chaque appel à `subprocess` passe `encoding="utf-8", errors="replace"`.
- Les différences entre plateformes (chemins Windows des environnements virtuels, exécutables, encodage de la console, suppression de fichiers) passent par `src/fastapi_fastkit/utils/platform.py`.
- Les tests doivent réussir sous Windows : pas de `/tmp` écrit en dur, pas de chemins attendus assemblés avec `/`, et un skip réservé à POSIX pour les tests de `chmod`. Pour tester une branche propre à Windows, patchez la vérification dans `src/fastapi_fastkit/utils/platform.py` ; ne patchez jamais `os.name`.
- Conservez les fins de ligne de chaque fichier.
- Tout nouveau code s'accompagne de tests de comportement.

### Options et code généré

Les options que propose `fastkit init`, leurs paquets et les règles qui les lient proviennent de `src/fastapi_fastkit/catalog/catalog.toml`.

Une nouvelle option s'ajoute dans son groupe de fonctionnalités de ce fichier et dans la liste d'options correspondante de `src/fastapi_fastkit/core/settings.py` ; `tests/test_catalog/test_agreement.py` échoue quand les deux ne concordent pas.

Les fichiers que les fonctionnalités ajoutent à un projet sont des templates Jinja2 sous `src/fastapi_fastkit/fragments/`, jamais des chaînes assemblées en Python. `src/fastapi_fastkit/fragments/README.md` décrit l'organisation des fichiers et les étapes pour ajouter une fonctionnalité. Chaque fragment se termine par un saut de ligne.

## Documentation

Le site est construit avec MkDocs et Material. Installez les dépendances de la documentation avec `pdm install -G docs` ou `pip install -r requirements-docs.txt`, puis construisez le site comme le fait la CI :

```console
$ mkdocs build --strict -d site
```

`make serve-docs` sert le site sur `http://127.0.0.1:8000/` pendant que vous modifiez les pages ; `make build-docs` le construit sans `--strict`.

Les pages anglaises se trouvent dans `docs/en/` ; le [Guide de traduction](translation-guide.md) traite des autres langues.

### Blocs générés

Les tableaux de référence et les textes d'aide se trouvent entre deux lignes de commentaire dans la page et sont produits à partir du catalogue et de la CLI :

```markdown
<!-- fastkit:generated cli init -->
...
<!-- /fastkit:generated -->
```

Ne modifiez jamais l'intérieur d'un bloc.

Après avoir changé le catalogue, le texte d'aide d'une commande ou les vérifications de doctor, ou après avoir ajouté un bloc (les deux lignes de commentaire sans rien entre elles), lancez le script :

```console
$ python scripts/docs_blocks.py
$ python scripts/docs_blocks.py --check
```

La première commande réécrit tous les blocs périmés ; `--check` liste les blocs périmés et se termine avec le code de sortie 1. `--lang ko` limite l'une ou l'autre commande à une seule langue.

`tests/test_docs` échoue tant qu'un bloc est périmé.

### Règles des pages

`tests/test_docs` vérifie aussi les pages anglaises :

- Chaque page sous `docs/en/` figure dans la `nav` de `mkdocs.yml`, et chaque entrée de la `nav` existe.
- Les liens vers la documentation de FastAPI utilisent les adresses des concepts du catalogue (les blocs `concepts` générés) ou une adresse listée dans `tests/test_docs/test_site_structure.py`.
- Aucun numéro de pull request ni d'issue.
- Un paragraphe de texte compte au plus 50 mots ; divisez un paragraphe plus long ou transformez-le en liste.
- Dans toutes les langues, chaque encadré a un titre entre guillemets (`!!! note "Title"`), et une page compte au plus quatre encadrés.

Dans les blocs ```` ```console ````, placez `$ ` devant chaque commande et ne commencez jamais une ligne par `# ` : le bouton de copie copierait cette ligne comme une commande. Placez plutôt les commentaires après la commande.

### Quand vous déplacez ou supprimez une page

Ajoutez l'ancien chemin à `REDIRECTS` dans `scripts/mkdocs_hooks/redirects.py`, avec la nouvelle adresse comme valeur. Après chaque build, le hook écrit à l'ancienne adresse, dans chaque langue, une page qui renvoie le lecteur vers la nouvelle.

`tests/test_docs/test_redirects.py` vérifie qu'aucun ancien chemin n'existe encore en tant que page et que chaque cible existe.

### Page du générateur web

La page `docs/en/start/web-generator.md` exécute fastkit dans le navigateur avec Pyodide. Elle charge des fichiers que `scripts/web_generator/build_assets.py` construit à partir du wheel de fastkit ; construisez-les donc avant de prévisualiser la page.

!!! note "Node.js et un environnement virtuel"
    Il vous faut Node.js (la CI utilise la version 22) pour la comparaison ci-dessous, ainsi qu'un environnement virtuel dans lequel vous pouvez réinstaller fastkit, car le wheel remplace une installation éditable.

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

Ouvrez ensuite `/start/web-generator/` sur le serveur local.

Le premier build télécharge Pyodide dans `.cache/web-generator` et vérifie chaque fichier par rapport aux sommes de contrôle fixées (`--no-cache` contourne le cache). `docs/en/assets/fastkit-generator/` et `.cache/web-generator/` sont ignorés par git et ne sont jamais commités.

Sans ces fichiers, la page affiche un message indiquant que les fichiers du générateur ne sont pas construits.

Pour vérifier que la page crée les mêmes projets que la ligne de commande, faites passer chaque cas du fichier de fixtures par le générateur de la page dans Node et par la commande `fastkit` du wheel installé :

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

Ajoutez `--only 01-hello,03-layered` pour ne lancer que certains cas (avec les identifiants du fichier de fixtures) et `--keep DIR` pour conserver les deux résultats.

Pour comparer un zip téléchargé depuis la page avec la commande affichée à côté, utilisez `compare_with_cli.py --zip demo.zip -- init --project-name demo ...`.

Pour vérifier un site construit, lancez `mkdocs build --strict -d site`, puis `python scripts/web_generator/check_site.py site`.

Les textes de la page dans chaque langue se trouvent dans `docs/js/web-generator-strings/<lang>.json`, et les textes des niveaux et des fonctionnalités proviennent des overlays du catalogue dans `src/fastapi_fastkit/catalog/i18n/`. `tests/test_docs` vérifie que chaque langue a les mêmes clés et les mêmes placeholders.

En CI, le workflow Web generator s'exécute sur les pushs vers `main` et sur les pull requests qui modifient l'un de ces éléments :

- `src/`, `docs/`, `README.md` ou `CHANGELOG.md` ;
- les scripts de la documentation et du générateur web ;
- `pyproject.toml` ou `mkdocs.yml`.

Le workflow :

- construit le wheel et les fichiers du générateur ;
- compare chaque cas avec la ligne de commande ;
- construit le site de documentation en mode strict ;
- vérifie la page dans les sept langues.

Le déploiement de la documentation refait le build et la comparaison avant de publier avec `mkdocs gh-deploy --strict`.

## Pull requests

Commencez le titre de la pull request par une étiquette de `CONTRIBUTING.md` : `[FEAT]`, `[FIX]`, `[DOCS]`, `[STYLE]`, `[TEST]`, `[REFACTOR]` ou `[CHORE]`, par exemple `[FIX] Fix virtual environment activation in Windows`.

Lancez `make dev-check` avant de pousser.

Une pull request qui modifie un template lance aussi l'inspection des templates décrite dans le [Guide des templates](template-creation-guide.md#checks).

## Publication des versions

1. Définissez `__version__` dans `src/fastapi_fastkit/__init__.py` ; la version du paquet est lue à cet endroit.
2. Ajoutez la version à `CHANGELOG.md` sous un titre `## vX.Y.Z`. Chaque entrée tient en une ou deux phrases, sans numéro de pull request ni nom de fonction interne.
3. Publiez une release GitHub. Le workflow Distribute écrit alors le tag de la release dans `src/fastapi_fastkit/__init__.py`, construit le paquet avec PDM et le publie sur PyPI.
