# Vérifier et corriger un projet

`fastkit doctor` recherche dans un projet généré les problèmes que les templates plus récents de fastkit corrigent, par exemple :

- un `.env` commité
- un secret d'exemple encore utilisé
- des scripts shell avec des fins de ligne CRLF

À votre demande, il corrige les problèmes qui peuvent l'être sans risque, et il n'affiche jamais la valeur d'un secret.

Mettre fastkit à niveau ne modifie jamais un projet existant : lancez donc `doctor` dans vos projets après une mise à niveau.

## Le lancer

Lancez `fastkit doctor` dans le dossier du projet, ou passez ce dossier en argument.

La commande affiche un tableau de ses vérifications ; sur un projet tout juste créé, chaque vérification réussit ou est ignorée :

```console
$ fastkit init --level layered --name shop --no-venv -y
...
$ cd shop
$ fastkit doctor
fastkit doctor
  template fastapi-default, preset classic-layered, generated with fastkit 2.0.0
...
╭────────────── Success ───────────────╮
│ ✨ No problems found.                │
╰──────────────────────────────────────╯
```

Une vérification est ignorée lorsqu'elle ne s'applique pas, par exemple les vérifications MCP en dehors d'un projet `fastapi-mcp`. La [référence de la CLI](../reference/cli.md#fastkit-doctor) liste toutes les vérifications avec leur gravité.

## Lire les constats

Le projet ci-dessous a été placé dans un dépôt git où son `.env` a été commité par erreur (`git add -f .env`), et `scripts/test.sh` a été enregistré avec des fins de ligne CRLF.

`doctor` signale chaque problème avec les fichiers concernés et la manière de le corriger, puis affiche le tableau des vérifications et un résumé :

![Terminal exécutant fastkit doctor avec deux constats : env-tracked sous HIGH, crlf-scripts sous MEDIUM, et le panneau d'avertissement qui propose fastkit doctor --fix](../img/2.0/doctor-findings.svg)

```console
$ fastkit doctor
fastkit doctor
  template fastapi-default, preset classic-layered, generated with fastkit 2.0.0

HIGH (1) ───────────────────────────────────────────────────────────────────────

[env-tracked] .env is committed to git
  - .env is in the git index and is pushed with every commit.
  How to fix:
    Run `git rm --cached <file>` for each file listed and commit; the file stays
...

MEDIUM (1) ─────────────────────────────────────────────────────────────────────

[crlf-scripts] Shell scripts or Dockerfiles have CRLF line endings
  - scripts/test.sh has CRLF line endings.
  How to fix:
    Convert the files to LF (the fix does) and add .gitattributes so Git keeps
    them that way. With CRLF, `bash` fails with `$'\r': command not found` and
    containers with `env: 'bash\r': No such file or directory`.
  Fixable with `fastkit doctor --fix`.
...
╭──────────────────────────────── Warning ─────────────────────────────────╮
│ ⚠️ 2 problem(s) found (1 high, 1 medium). 1 can be fixed automatically:  │
│ run `fastkit doctor --fix` to review and apply the changes.              │
╰──────────────────────────────────────────────────────────────────────────╯
```

## Corriger les problèmes sans risque

`--fix` liste les modifications qu'il ferait et demande une seule confirmation. `--dry-run` (ou `--diff`) les liste sans rien écrire.

Après la correction, `doctor` vérifie à nouveau le projet et liste ce qui reste. Les problèmes signalés à titre de conseil, comme le `.env` commité, ne sont jamais modifiés automatiquement :

```console
$ fastkit doctor --fix
...
Planned changes ────────────────────────────────────────────────────────────────

modify scripts/test.sh  (convert scripts/test.sh from CRLF to LF line endings)

Apply these 1 file change(s)? [y/N]: y
updated scripts/test.sh
...
╭────────────── Warning ───────────────╮
│ ⚠️ 1 problem(s) found (1 high).      │
╰──────────────────────────────────────╯
```

Appliquez à la main la correction indiquée :

1. Lancez `git rm --cached .env`.
2. Faites un commit.
3. Renouvelez les secrets.

Le `fastkit doctor` suivant se termine par `No problems found.`

## L'utiliser en CI

Sans terminal, `--fix` a besoin de `--yes` pour écrire, ou de `--dry-run` pour afficher un aperçu. Sinon, il ne modifie rien et se termine avec le code de sortie 2.

`--format json` affiche un document JSON unique destiné aux scripts ; `fastkit doctor --help` en décrit les champs. Voici la partie résumé pour le projet dont le `.env` est commité :

```console
$ fastkit doctor --format json
{
  "schema_version": 1,
  "fastkit_version": "2.0.0",
...
  "summary": {
    "problems": 1,
    "fixable": 0,
...
```

Le code de sortie indique à un job de CI ce qui s'est passé :

- 0 si aucun problème n'est trouvé (ou si tous ont été corrigés)
- 1 s'il reste des problèmes
- 2 si `doctor` n'a pas pu s'exécuter

## Projets sans métadonnées fastkit

`doctor` lit la table `[tool.fastapi-fastkit]` que fastkit écrit dans `pyproject.toml`.

Dans un projet généré avant fastkit 1.4.0, ou qui n'a pas été généré par fastkit, il s'arrête avec le code de sortie 2 et suggère `--force`. `fastkit doctor --force` vérifie un tel projet en ignorant les vérifications qui ont besoin de ces métadonnées.
