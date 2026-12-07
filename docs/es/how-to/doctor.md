# Revisa y corrige un proyecto

`fastkit doctor` revisa un proyecto generado en busca de problemas que las plantillas más recientes de fastkit ya corrigen, como estos:

- un `.env` incluido en un commit
- un secreto de ejemplo que sigue en uso
- scripts de shell con finales de línea CRLF

Si se lo pides, corrige los problemas que se pueden corregir de forma segura, y nunca muestra el valor de los secretos.

Actualizar fastkit nunca modifica un proyecto existente, así que ejecuta `doctor` en tus proyectos después de cada actualización.

## Ejecútalo

Ejecuta `fastkit doctor` en la carpeta del proyecto o pásale la carpeta como argumento.

Muestra una tabla con sus revisiones; en un proyecto recién creado, cada revisión se supera o se omite:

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

Una revisión se omite cuando no es aplicable; por ejemplo, las revisiones de MCP fuera de un proyecto `fastapi-mcp`. La [referencia de la CLI](../reference/cli.md#fastkit-doctor) enumera todas las revisiones con su gravedad.

## Interpreta los hallazgos

El proyecto siguiente se puso en un repositorio git con su `.env` incluido por error en un commit (`git add -f .env`), y `scripts/test.sh` se guardó con finales de línea CRLF.

`doctor` informa de cada problema con los archivos afectados y la forma de corregirlo, y después muestra la tabla de revisiones y un resumen:

![Terminal que ejecuta fastkit doctor con dos hallazgos: env-tracked en «HIGH», crlf-scripts en «MEDIUM» y el panel de aviso que propone fastkit doctor --fix](../img/2.0/doctor-findings.svg)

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

## Corrige los problemas que tienen una corrección segura

`--fix` enumera los cambios que haría y pide confirmación una sola vez. `--dry-run` (o `--diff`) los enumera sin escribir nada.

Después de la corrección, `doctor` vuelve a revisar el proyecto y enumera lo que queda pendiente. Los problemas para los que `doctor` solo da recomendaciones, como el `.env` incluido en un commit, nunca se corrigen de forma automática:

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

Sigue a mano las indicaciones de corrección:

1. Ejecuta `git rm --cached .env`.
2. Haz un commit.
3. Rota los secretos.

La siguiente ejecución de `fastkit doctor` terminará con `No problems found.`

## Úsalo en CI

Sin una terminal, `--fix` necesita `--yes` para escribir, o `--dry-run` para previsualizar. Si no recibe ninguna de las dos, no cambia nada y termina con el código de salida 2.

`--format json` muestra un único documento JSON pensado para scripts; `fastkit doctor --help` describe sus campos. Esta es la parte del resumen para el proyecto con el `.env` incluido en un commit:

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

El código de salida le indica a un job de CI qué ha ocurrido:

- 0 cuando no se encuentra ningún problema (o cuando se corrigieron todos)
- 1 cuando quedan problemas
- 2 cuando `doctor` no pudo ejecutarse

## Proyectos sin metadatos de fastkit

`doctor` lee la tabla `[tool.fastapi-fastkit]` que fastkit escribe en `pyproject.toml`.

En un proyecto generado antes de fastkit 1.4.0, o que no generó fastkit, se detiene con el código de salida 2 y sugiere `--force`. `fastkit doctor --force` revisa un proyecto así y omite las revisiones que necesitan los metadatos.
