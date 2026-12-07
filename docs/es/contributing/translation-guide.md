# Guía de traducción

La documentación se publica en siete idiomas: inglés (`en`), coreano (`ko`), japonés (`ja`), chino (`zh`), español (`es`), francés (`fr`) y alemán (`de`).

Esta página explica:

- qué se traduce;
- qué se queda en inglés;
- cómo se traducen las tablas generadas, los textos del catálogo y la página del generador web;
- cómo comprueban las pruebas una traducción.

## El inglés es el original

Cada página se escribe primero en inglés, en `docs/en/`. Cada idioma tiene la misma página en la misma ruta dentro de `docs/<lang>/`, por ejemplo `docs/en/learn/generate.md` y `docs/ko/learn/generate.md`.

Todas las páginas existen en los siete idiomas: cuando añades o cambias una página en inglés, las seis traducciones se actualizan en el mismo pull request o en el siguiente.

Si un idioma no tiene el archivo de una página, el sitio muestra la página en inglés dentro del menú de ese idioma. Tómalo como un hueco que hay que llenar, no como la situación normal.

`CHANGELOG.md` se queda en inglés. Cada `docs/<lang>/changelog.md` contiene solo `\{!CHANGELOG.md!}`, que incluye el archivo en inglés.

## Lo que se queda en inglés

- Todo lo que la línea de comandos muestra o pregunta: preguntas, mensajes, tablas, textos de ayuda y cualquier otra salida. Los lectores comparan la página con lo que ven en su terminal.
- Comandos, opciones, nombres de archivo, rutas, código, claves de configuración y nombres de paquetes, dentro y fuera de los bloques de código.
- Los bloques de código. Cada bloque delimitado se queda exactamente como en inglés, incluidos los comentarios y la salida de ejemplo.
- Los bloques generados `cli` (los textos de `--help` de la página de referencia de la CLI) y los títulos de las revisiones de la tabla `doctor-checks`. El script los genera en inglés en todos los idiomas.
- El texto que aparece dentro de las imágenes. Las imágenes son archivos compartidos en `docs/img/`; todos los idiomas usan la misma imagen, así que enlázala y no hagas nunca una copia traducida.
- Los destinos de los enlaces y los ids de los encabezados. Algunos encabezados terminan con un id como `{#features}` porque otras páginas y redirecciones enlazan a él. Traduce el texto del encabezado y conserva el id. Los encabezados con el id de una plantilla en la página de proyectos de ejemplo (`## fastapi-auth-jwt {#fastapi-auth-jwt}` y los demás) se quedan como están.

Traduce el texto que los rodea, los encabezados, el texto de los bloques de aviso, los textos de los enlaces y el texto alternativo de cada imagen. Deja los enlaces relativos como están: las rutas son las mismas en todos los idiomas.

## Bloques generados

Algunas tablas se generan a partir del catálogo y de la CLI. En la página quedan entre dos líneas de comentario:

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

1. Copia las dos líneas de comentario de la página en inglés y no traduzcas ni edites nunca lo que hay entre ellas.
2. Genera los bloques de tu idioma:

    ```console
    $ python scripts/docs_blocks.py --lang ko
    $ python scripts/docs_blocks.py --check
    ```

Los bloques del catálogo (`levels`, `features`, `rules`, `package-managers`, `examples`, `concepts`) toman sus textos del overlay del catálogo en el idioma de la página, que se describe más abajo.

Las palabras fijas de las tablas vienen de la tabla `HEADINGS`, al principio de `scripts/docs_blocks.py`:

- los encabezados de columna;
- frases cortas como `{when} needs {require}.`;
- la puntuación y las uniones de las listas (`separator`, `join_or`, `join_and`), para que un idioma como el japonés pueda quitar los espacios que las rodean.

Un idioma traducido necesita una entrada con todas las claves de `en` y los mismos `{placeholders}`; un idioma sin entrada recibe las palabras en inglés.

Los bloques `cli` y los títulos de las revisiones de la tabla `doctor-checks` se quedan en inglés, porque son el propio texto de la línea de comandos.

## Overlays del catálogo {#catalog-overlays}

Estos textos vienen del catálogo:

- las descripciones de los niveles;
- las etiquetas y los resúmenes de las funcionalidades;
- los mensajes de las reglas;
- los títulos de los conceptos;
- los textos de «Next steps».

El texto en inglés está en `src/fastapi_fastkit/catalog/catalog.toml`. Cada idioma tiene un overlay en `src/fastapi_fastkit/catalog/i18n/<lang>.toml` con las mismas claves:

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다."
```

Los overlays alimentan los bloques generados y la página del generador web.

Para ver todas las claves que hay que traducir, muestra el esqueleto en inglés:

```console
$ python -m fastapi_fastkit.catalog strings
[levels."hello"]
label = "Hello"
description = "One main.py: 3 endpoints, in-memory data, tests."
...
```

Reglas que comprueba `tests/test_catalog`:

- Un overlay traduce todos los textos del esqueleto y no tiene ninguna clave que falte en el catálogo.
- Los ids, los nombres de paquetes y las URL no se traducen nunca, y los fragmentos de código entre comillas invertidas se quedan exactamente como en inglés.
- Los marcadores de posición como `{services}` se conservan, con los mismos nombres.
- Un texto solo puede ser igual al inglés en los pocos nombres que aparecen en `tests/test_catalog/test_overlays.py` (por ejemplo, la etiqueta `Hello` del nivel).

## Página del generador web

`docs/<lang>/start/web-generator.md` es una copia de la página en inglés en la que solo traduces:

- el H1 y el párrafo de introducción (conserva el enlace a Pyodide y el fragmento de código `fastkit init ... --no-venv`);
- el texto de `<noscript>`, conservando `<code>fastkit init</code>` y el `href` del enlace, y traduciendo el texto del enlace;
- el texto del párrafo `fkg-static`;
- la frase y el texto del enlace del párrafo oculto `fkg-static-failed`, conservando `hidden`, la clase, `<code>fastkit init</code>` y el `href`.

Conserva byte a byte el front matter, la línea `<div id="fastkit-generator" class="fkg" data-fkg-schema="1">`, todas las etiquetas y la línea `<script>`, y no dejes ninguna línea en blanco dentro del `<div>`.

Los textos propios de la página están en `docs/js/web-generator-strings/<lang>.json`: un archivo plano `{"key": "text"}` en UTF-8, con finales de línea LF y una sangría de dos espacios. Cada archivo de idioma sigue estas reglas:

- Tiene exactamente las claves de `en.json`, en el mismo orden.
- Cada texto conserva los nombres de los `{placeholder}` del texto en inglés (`{name}`, `{package}`, `{max}`, `{count}`, `{filename}`, `{version}`, `{commit}`).
- Los textos no contienen HTML.

No traduzcas:

- `fastkit`, `fastkit init`, `--author`, `--author-email` ni `git config`;
- `Pyodide`, `MPL-2.0`, `PyPI` ni `PowerShell`;
- `Ctrl+C` / `⌘C`;
- el ejemplo `orjson, httpx>=0.28`;
- `(_)` / `(-)`.

`tests/test_docs/test_web_generator_page.py` comprueba las claves y los marcadores de posición.

## Etiquetas de navegación

Las etiquetas del menú vienen de `nav` en `mkdocs.yml`. Cada idioma enumera sus etiquetas traducidas en `nav_translations`:

```yaml title="mkdocs.yml"
        - locale: ko
          name: 한국어
          build: true
          nav_translations:
            Home: 홈
            Web Generator: 웹 생성기
            Start: 시작하기
```

Una etiqueta que no aparece en la lista se queda en inglés, así que un idioma traducido enumera todas las etiquetas de secciones y páginas de `nav`; `tests/test_docs/test_locale_parity.py` lo comprueba.

Cuando el `nav` en inglés recibe una etiqueta nueva, añádela a todos los idiomas traducidos. Conserva los finales de línea de `mkdocs.yml` tal como están.

## Traducción automática

`scripts/translate.py` envía las páginas en inglés a la API de OpenAI y escribe el resultado en `docs/<lang>/`, en la misma ruta. También sirve otra API compatible con OpenAI: pasa su dirección con `--api-base-url`.

Necesita el grupo de dependencias `translation` (`pdm install -G translation`) y una clave de API en `--api-key` o en `TRANSLATION_API_KEY`.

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

Úsalo con cuidado:

- Sin `--files`, traduce todos los archivos `.md` de `docs/en/` y sobrescribe las traducciones existentes. Indica con `--files` las páginas que quieres traducir (rutas relativas a `docs/en/`).
- Nunca traduce `start/web-generator.md`, cuyas reglas están más arriba, ni `changelog.md`.
- Los bloques de código, los bloques generados y el front matter no se envían a la API y vuelven sin cambios, con los finales de línea del archivo. Después, ejecuta `python scripts/docs_blocks.py --lang <lang>` para generar los bloques en tu idioma.
- Cuando una página no se puede traducir, por ejemplo porque la respuesta perdió una de las líneas de marcador que sustituyen al código, el script escribe las demás páginas y termina con el código de salida 1.
- Sin `--no-pr`, crea una rama, hace commit, hace push y abre un pull request con `gh`, y después cambia a `main`. Pasa `--no-pr` para revisar antes los archivos en tu máquina.
- Una persona con dominio del idioma revisa cada traducción automática antes de que se fusione.

`make translate LANG=ko MODEL=gpt-4o-mini` ejecuta el mismo script. El workflow «Translate Documentation» de GitHub lo ejecuta, genera los bloques y abre el pull request.

## Traducir un idioma

Un idioma está pendiente, con sus antiguas páginas de la versión 1.x todavía en su sitio, o traducido. Los idiomas pendientes aparecen en `PENDING_LOCALES`, en `tests/test_docs/docs_support.py`.

El pull request que traduce un idioma:

1. Traduce todas las páginas de `docs/en/` a `docs/<lang>/` en la misma ruta, incluido el texto alternativo de cada imagen.
2. Elimina las páginas de `docs/<lang>/` que no tienen página en inglés. Sus antiguas direcciones redirigen a las páginas nuevas.
3. Añade la entrada del idioma a `HEADINGS` en `scripts/docs_blocks.py`, con todas las claves de `en`.
4. Genera los bloques con `python scripts/docs_blocks.py --lang <lang>`.
5. Quita el idioma de `PENDING_LOCALES`, para que las comprobaciones de abajo se ejecuten también para él.

## Revisa tu traducción

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

Para cada idioma que no está pendiente, `tests/test_docs/test_locale_parity.py` compara cada página con la página en inglés e indica la página y el problema:

- las mismas páginas que `docs/en/`, ni más ni menos, y `changelog.md` idéntico al archivo en inglés;
- los mismos bloques generados en el mismo orden, generados para el idioma, y el mismo front matter;
- los mismos bloques de código, con contenido idéntico;
- los mismos niveles de encabezado en el mismo orden, los mismos ids de encabezado y los mismos bloques de aviso y pestañas (`!!!`, `???`, `===`) con sus tipos;
- el mismo número de párrafos y de elementos de lista en la página, y tablas con las mismas filas y el mismo número de celdas en cada fila;
- las mismas imágenes en el mismo orden, cada una con su texto alternativo, y los mismos destinos de enlace;
- cada enlace a un `#fragment` llega a un encabezado de la página de ese idioma;
- prosa traducida: falla una página que sea el texto en inglés, y también una frase de cuatro palabras o más que se haya quedado en inglés (fuera de las tablas).

La compilación estricta falla con un enlace a una página que no existe ni en tu idioma ni en inglés.

Abre las páginas compiladas de tu idioma y revisa:

- las etiquetas del menú;
- las tablas generadas;
- la página del generador web.
