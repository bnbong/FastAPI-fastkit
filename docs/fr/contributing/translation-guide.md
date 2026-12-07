# Guide de traduction

La documentation est publiée en sept langues : anglais (`en`), coréen (`ko`), japonais (`ja`), chinois (`zh`), espagnol (`es`), français (`fr`) et allemand (`de`).

Cette page explique :

- ce qu'il faut traduire ;
- ce qui reste en anglais ;
- comment se traduisent les tableaux générés, les textes du catalogue et la page du générateur web ;
- comment les tests vérifient une traduction.

## L'anglais est la source

Chaque page est d'abord écrite en anglais, dans `docs/en/`. Chaque langue a la même page au même chemin sous `docs/<lang>/`, par exemple `docs/en/learn/generate.md` et `docs/ko/learn/generate.md`.

Chaque page existe dans les sept langues ; quand vous ajoutez ou modifiez une page anglaise, les six traductions suivent dans la même pull request ou dans la suivante.

Quand une langue n'a pas de fichier pour une page, le site affiche la page anglaise dans le menu de cette langue. Considérez cette situation comme un manque à combler, et non comme l'état normal.

`CHANGELOG.md` reste en anglais. Chaque `docs/<lang>/changelog.md` contient uniquement `\{!CHANGELOG.md!}`, qui inclut le fichier anglais.

## Ce qui reste en anglais

- Tout ce que la ligne de commande affiche ou demande : questions, messages, tableaux, textes d'aide et autres sorties. Les lecteurs comparent la page avec leur terminal.
- Les commandes, les options, les noms de fichiers, les chemins, le code, les clés de configuration et les noms de paquets, à l'intérieur comme à l'extérieur des blocs de code.
- Les blocs de code. Chaque bloc délimité reste exactement tel qu'en anglais, commentaires et exemples de sortie compris.
- Les blocs générés `cli` (les textes de `--help` de la page de référence de la CLI) et les titres des vérifications du tableau `doctor-checks`. Le script les produit en anglais dans toutes les langues.
- Le texte à l'intérieur des images. Les images sont des fichiers partagés dans `docs/img/` ; toutes les langues utilisent la même image, alors faites un lien vers elle et n'en créez jamais de copie traduite.
- Les cibles des liens et les identifiants des titres. Certains titres se terminent par un identifiant comme `{#features}`, parce que d'autres pages et des redirections pointent vers lui. Traduisez le texte du titre et conservez l'identifiant. Les titres formés de l'identifiant d'un template sur la page des projets d'exemple (`## fastapi-auth-jwt {#fastapi-auth-jwt}` et les autres) restent tels quels.

Traduisez le texte qui les entoure, les titres, le texte des encadrés, les textes des liens et le texte alternatif de chaque image. Laissez les liens relatifs tels quels : les chemins sont les mêmes dans toutes les langues.

## Blocs générés

Certains tableaux sont générés à partir du catalogue et de la CLI. Dans la page, ils se trouvent entre deux lignes de commentaire :

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

1. Copiez les deux lignes de commentaire depuis la page anglaise, et ne traduisez ni ne modifiez jamais ce qui se trouve entre elles.
2. Produisez les blocs de votre langue :

    ```console
    $ python scripts/docs_blocks.py --lang ko
    $ python scripts/docs_blocks.py --check
    ```

Les blocs du catalogue (`levels`, `features`, `rules`, `package-managers`, `examples`, `concepts`) prennent leurs textes dans l'overlay du catalogue de la langue de la page, décrit ci-dessous.

Les mots fixes des tableaux proviennent de la table `HEADINGS` en haut de `scripts/docs_blocks.py` :

- les en-têtes de colonnes ;
- des phrases courtes comme `{when} needs {require}.` ;
- la ponctuation et les liaisons des listes (`separator`, `join_or`, `join_and`), afin qu'une langue comme le japonais puisse supprimer les espaces qui les entourent.

Une langue traduite a besoin d'une entrée avec toutes les clés de `en` et les mêmes `{placeholders}` ; une langue sans entrée reçoit les mots anglais.

Les blocs `cli` et les titres des vérifications du tableau `doctor-checks` restent en anglais, car ce sont les textes propres de la ligne de commande.

## Overlays du catalogue {#catalog-overlays}

Ces textes proviennent du catalogue :

- les descriptions des niveaux ;
- les libellés et résumés des fonctionnalités ;
- les messages des règles ;
- les titres des concepts ;
- les textes des étapes suivantes.

Le texte anglais se trouve dans `src/fastapi_fastkit/catalog/catalog.toml`. Chaque langue a un overlay dans `src/fastapi_fastkit/catalog/i18n/<lang>.toml`, avec les mêmes clés :

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다."
```

Les overlays alimentent les blocs générés et la page du générateur web.

Pour voir toutes les clés à traduire, affichez le squelette anglais :

```console
$ python -m fastapi_fastkit.catalog strings
[levels."hello"]
label = "Hello"
description = "One main.py: 3 endpoints, in-memory data, tests."
...
```

Règles que vérifie `tests/test_catalog` :

- Un overlay traduit chaque texte du squelette et ne contient aucune clé absente du catalogue.
- Les identifiants, les noms de paquets et les URL ne sont jamais traduits, et les extraits de code entre backticks restent exactement tels qu'en anglais.
- Les placeholders comme `{services}` restent, avec les mêmes noms.
- Un texte ne peut être identique au texte anglais que pour les quelques noms listés dans `tests/test_catalog/test_overlays.py` (par exemple le libellé `Hello` du niveau).

## Page du générateur web

`docs/<lang>/start/web-generator.md` est une copie de la page anglaise dans laquelle vous traduisez uniquement :

- le titre H1 et le paragraphe d'introduction (conservez le lien vers Pyodide et l'extrait de code `fastkit init ... --no-venv`) ;
- le texte de `<noscript>`, en conservant `<code>fastkit init</code>` et le `href` du lien, et en traduisant le texte du lien ;
- le texte du paragraphe `fkg-static` ;
- la phrase et le texte du lien du paragraphe masqué `fkg-static-failed`, en conservant `hidden`, la classe, `<code>fastkit init</code>` et le `href`.

Conservez octet pour octet le front matter, la ligne `<div id="fastkit-generator" class="fkg" data-fkg-schema="1">`, chaque balise et la ligne `<script>`, et ne laissez aucune ligne vide à l'intérieur du `<div>`.

Les textes propres à la page se trouvent dans `docs/js/web-generator-strings/<lang>.json` : un fichier plat `{"key": "text"}` en UTF-8, avec des fins de ligne LF et une indentation de deux espaces. Chaque fichier de langue suit ces règles :

- Il a exactement les clés de `en.json`, dans le même ordre.
- Chaque texte conserve les noms des `{placeholder}` du texte anglais (`{name}`, `{package}`, `{max}`, `{count}`, `{filename}`, `{version}`, `{commit}`).
- Les textes ne contiennent pas de HTML.

Ne traduisez pas :

- `fastkit`, `fastkit init`, `--author`, `--author-email` et `git config` ;
- `Pyodide`, `MPL-2.0`, `PyPI` et `PowerShell` ;
- `Ctrl+C` / `⌘C` ;
- l'exemple `orjson, httpx>=0.28` ;
- `(_)` / `(-)`.

`tests/test_docs/test_web_generator_page.py` vérifie les clés et les placeholders.

## Libellés de navigation

Les libellés du menu proviennent de `nav` dans `mkdocs.yml`. Chaque langue liste ses libellés traduits sous `nav_translations` :

```yaml title="mkdocs.yml"
        - locale: ko
          name: 한국어
          build: true
          nav_translations:
            Home: 홈
            Web Generator: 웹 생성기
            Start: 시작하기
```

Un libellé qui n'est pas listé reste en anglais ; une langue traduite liste donc chaque libellé de section et de page de la `nav`, ce que vérifie `tests/test_docs/test_locale_parity.py`.

Quand la `nav` anglaise reçoit un nouveau libellé, ajoutez-le à chaque langue traduite. Conservez les fins de ligne de `mkdocs.yml` telles qu'elles sont.

## Traduction automatique

`scripts/translate.py` envoie des pages anglaises à l'API d'OpenAI et écrit le résultat dans `docs/<lang>/`, au même chemin. Une autre API compatible avec OpenAI fonctionne aussi : passez son adresse avec `--api-base-url`.

Le script a besoin du groupe de dépendances `translation` (`pdm install -G translation`) et d'une clé d'API dans `--api-key` ou `TRANSLATION_API_KEY`.

```console
$ python scripts/translate.py --help
usage: translate.py [-h] [--target-lang TARGET_LANG] [--api-provider {openai}]
                    [--api-key API_KEY] [--api-base-url API_BASE_URL]
                    [--model MODEL] [--no-pr] [--files FILES [FILES ...]]
                    [--docs-dir DOCS_DIR] [--max-retries MAX_RETRIES]
                    [--retry-delay RETRY_DELAY]
                    [--request-delay REQUEST_DELAY]
...
```

Utilisez-le avec prudence :

- Sans `--files`, il traduit chaque fichier `.md` sous `docs/en/` et écrase les traductions existantes. Passez avec `--files` les pages que vous visez (chemins relatifs à `docs/en/`).
- Il ne traduit jamais `start/web-generator.md`, dont les règles figurent plus haut, ni `changelog.md`.
- Les blocs de code, les blocs générés et le front matter ne sont pas envoyés à l'API et reviennent inchangés, avec les fins de ligne du fichier. Lancez ensuite `python scripts/docs_blocks.py --lang <lang>` pour produire les blocs générés dans votre langue.
- Quand une page ne peut pas être traduite, par exemple parce que la réponse a perdu l'une des lignes de placeholder qui remplacent le code, le script écrit les autres pages, puis se termine avec le code de sortie 1.
- Sans `--no-pr`, il crée une branche, commite, pousse et ouvre une pull request avec `gh`, puis revient sur `main`. Passez `--no-pr` pour relire d'abord les fichiers en local.
- Une personne qui parle couramment la langue relit chaque traduction automatique avant qu'elle soit fusionnée.

`make translate LANG=ko MODEL=gpt-4o-mini` lance le même script. Le workflow « Translate Documentation » sur GitHub le lance, produit les blocs générés et ouvre la pull request.

## Traduire une langue

Une langue est soit en attente, avec ses anciennes pages 1.x encore en place, soit traduite. Les langues en attente sont listées dans `PENDING_LOCALES` dans `tests/test_docs/docs_support.py`.

La pull request qui traduit une langue :

1. Traduit chaque page de `docs/en/` dans `docs/<lang>/` au même chemin, y compris le texte alternatif de chaque image.
2. Supprime les pages de `docs/<lang>/` qui n'ont pas de page anglaise. Leurs anciennes adresses redirigent vers les nouvelles pages.
3. Ajoute l'entrée de la langue à `HEADINGS` dans `scripts/docs_blocks.py`, avec toutes les clés de `en`.
4. Produit les blocs générés avec `python scripts/docs_blocks.py --lang <lang>`.
5. Retire la langue de `PENDING_LOCALES`, afin que les vérifications ci-dessous s'exécutent pour elle.

## Vérifier votre traduction

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

Pour chaque langue qui n'est pas en attente, `tests/test_docs/test_locale_parity.py` compare chaque page avec la page anglaise et indique la page et le problème :

- les mêmes pages que `docs/en/`, ni plus ni moins, et un `changelog.md` identique au fichier anglais ;
- les mêmes blocs générés dans le même ordre, produits pour la langue, et le même front matter ;
- les mêmes blocs de code, au contenu identique ;
- les mêmes niveaux de titres dans le même ordre, les mêmes identifiants de titres, ainsi que les mêmes encadrés et onglets (`!!!`, `???`, `===`) avec leurs types ;
- le même nombre de paragraphes et d'éléments de liste sur la page, et des tableaux avec les mêmes lignes et le même nombre de cellules dans chaque ligne ;
- les mêmes images dans le même ordre, chacune avec un texte alternatif, et les mêmes cibles de liens ;
- chaque lien vers un `#fragment` atteint un titre de la page de cette langue ;
- un texte traduit : une page qui reprend le texte anglais échoue, tout comme une phrase de quatre mots ou plus laissée en anglais (hors tableaux).

Le build strict échoue sur un lien vers une page qui n'existe ni dans votre langue ni en anglais.

Ouvrez les pages construites de votre langue et vérifiez :

- les libellés du menu ;
- les tableaux générés ;
- la page du générateur web.
