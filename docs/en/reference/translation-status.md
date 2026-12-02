# Translation status

FastAPI-fastkit ships docs in several languages, but those translations
are **not at parity**. This page is the single source of truth for what
is actually translated where, what gets shown when a page hasn't been
translated, and how to help.

## Source of truth

> **English (`en`) is the source of truth.** All product, CLI, and API
> behaviour described in the docs is authored against the English files
> first. Other locales are translations of those English sources and may
> lag behind a release.
>
> If a translated page disagrees with the English page, **trust the
> English page** until the translation is updated.

The English files live under [`docs/en/`](https://github.com/bnbong/FastAPI-fastkit/tree/main/docs/en).
Every other locale (`docs/ko/`, `docs/ja/`, ...) is a translation
target.

The repository-root `CHANGELOG.md` is part of that English source of
truth. Locale-specific `changelog.md` pages may exist as wrappers or
entry points, but they intentionally reuse the canonical English
release history instead of maintaining translated copies.

## Per-locale completeness

The numbers below count Markdown pages in each locale's directory tree
relative to the English source. They reflect what's actually present in
the repository — not what shows up in the language switcher (which the
next section explains).

| Locale | Status | Markdown pages | Notes |
|---|---|---:|---|
| 🇬🇧 English (`en`) | ✅ Source of truth | 26 / 26 | Authoritative. |
| 🇰🇷 Korean (`ko`) | ✅ Complete | 26 / 26 | Phases 1-3 complete. Re-synced with the v1.5.0 English sources on 2026-10-14: the three v1.4.0 tutorials (`tutorial/auth-jwt.md`, `tutorial/sqlmodel.md`, `tutorial/llm-agent.md`) are translated and pages that had drifted since their original translation were brought back in line. `docs/ko/changelog.md` intentionally reuses the canonical English `CHANGELOG.md`. The Korean starter-selection guide was synchronized with the English starter options and deprecation notes on 2026-11-29. |
| 🇯🇵 Japanese (`ja`) | ✅ Complete | 26 / 26 | Phases 1-3 complete. Re-synced with the v1.5.0 English sources on 2026-10-14: the three v1.4.0 tutorials (`tutorial/auth-jwt.md`, `tutorial/sqlmodel.md`, `tutorial/llm-agent.md`) are translated and pages that had drifted since their original translation were brought back in line. `docs/ja/changelog.md` intentionally reuses the canonical English `CHANGELOG.md`. |
| 🇨🇳 Chinese (`zh`) | ✅ Complete | 26 / 26 | Phases 1-3 complete. Re-synced with the v1.5.0 English sources on 2026-10-14: the three v1.4.0 tutorials (`tutorial/auth-jwt.md`, `tutorial/sqlmodel.md`, `tutorial/llm-agent.md`) are translated and pages that had drifted since their original translation were brought back in line. `docs/zh/changelog.md` intentionally reuses the canonical English `CHANGELOG.md`. |
| 🇪🇸 Spanish (`es`) | ✅ Complete | 26 / 26 | Phases 1-3 complete. Re-synced with the v1.5.0 English sources on 2026-10-14: the three v1.4.0 tutorials (`tutorial/auth-jwt.md`, `tutorial/sqlmodel.md`, `tutorial/llm-agent.md`) are translated and pages that had drifted since their original translation were brought back in line. `docs/es/changelog.md` intentionally reuses the canonical English `CHANGELOG.md`. |
| 🇫🇷 French (`fr`) | ✅ Complete | 26 / 26 | Phases 1-3 complete. Re-synced with the v1.5.0 English sources on 2026-10-14: the three v1.4.0 tutorials (`tutorial/auth-jwt.md`, `tutorial/sqlmodel.md`, `tutorial/llm-agent.md`) are translated and pages that had drifted since their original translation were brought back in line. `docs/fr/changelog.md` intentionally reuses the canonical English `CHANGELOG.md`. |
| 🇩🇪 German (`de`) | ✅ Complete | 26 / 26 | Phases 1-3 complete. Re-synced with the v1.5.0 English sources on 2026-10-14: the three v1.4.0 tutorials (`tutorial/auth-jwt.md`, `tutorial/sqlmodel.md`, `tutorial/llm-agent.md`) are translated and pages that had drifted since their original translation were brought back in line. `docs/de/changelog.md` intentionally reuses the canonical English `CHANGELOG.md`. |

**Not yet re-synced after v1.5.2 and v2.0.0.** In all six locales these
pages still describe v1.5.1; follow the English pages until they are updated:

- `index`
- `user-guide/`: `cli-reference`, `adding-routes`, `creating-projects`, `using-templates`, `choosing-a-starter`, `quick-start`, `installation`
- `tutorial/`: all nine tutorials (`getting-started`, `first-project`, `basic-api-server`, `custom-response-handling`, `mcp-integration`, `auth-jwt`, `sqlmodel`, `domain-starter`, `llm-agent`)
- `contributing/template-creation-guide`, `reference/preset-feature-matrix`, `reference/template-quality-assurance`

**Edited for the v2.0.0 template set.** The tutorials `async-crud-api`,
`database-integration` and `docker-deployment` were removed in every locale
together with the templates they were built on (`fastapi-async-crud`,
`fastapi-psql-orm`, `fastapi-dockerized`), which is why each locale now has
26 pages. In all seven locales, a minimal edit removed those templates and
links from `index`, `user-guide/choosing-a-starter`, `user-guide/cli-reference`,
`user-guide/using-templates`, `tutorial/basic-api-server`,
`tutorial/custom-response-handling`, `tutorial/domain-starter`,
`tutorial/first-project`, `tutorial/sqlmodel`, `reference/faq`, `reference/template-quality-assurance` and
`contributing/development-setup`, and added `fastapi-hello` to the template
lists. These edits are not a re-sync: the rest of each translated page is
unchanged.

**English pages changed after that edit (not yet translated).** The sample
`fastkit list-templates` output in `index`, `user-guide/using-templates`,
`user-guide/cli-reference` and `reference/faq` was replaced with the real
output in all seven locales, and `user-guide/using-templates` now names the
templates that ship a `Dockerfile` in every locale. The following changes
exist in the English pages only: the `--help` and `--version` samples
(`index`, `user-guide/cli-reference`, `user-guide/installation`,
`tutorial/getting-started`), the interactive utilities menu (CORS and
Pagination are built in), the `deleteproject`, `runserver` and `startdemo`
behaviour, the `doctor` output, and the `fastapi-hello` answer in
`user-guide/choosing-a-starter`. Translated pages that describe these still
show the earlier behaviour; follow the English pages.

**English pages changed for the development-dependency split (not yet
translated).** `fastkit init` projects and the `fastapi-sqlmodel`,
`fastapi-auth-jwt` and `fastapi-llm-agent` templates keep test and lint tools
out of `requirements.txt` and ship `requirements-dev.txt`. This is described
in the English pages only: `user-guide/cli-reference` (also the `testing`
default, `startdemo`, package manager fallback and `addroute` import order),
`user-guide/creating-projects`, `user-guide/quick-start`, `tutorial/sqlmodel`,
`tutorial/auth-jwt`, `tutorial/llm-agent`, `contributing/template-creation-guide`
(catalog entry for a new template) and `contributing/development-setup`
(adding an option). Translated pages still show the earlier behaviour; follow
the English pages.

**English pages changed for the guided `init`, the levels and the template
changes (not yet translated).** `fastkit init` now asks for a project name and
a level (`hello`, `single-file`, `layered`, `domain`, `production`) instead of
a stack, takes `--level`, `--database`, `--feature`, `--extra-package`,
`--template`, `--name` and `--in-place`, asks nothing without a terminal, and
`init --template` replaces `startdemo`, which stays as an alias. The
`fastapi-empty` template is removed and the `minimal` preset is an alias of
`single-module`. This is described in the English pages only: `index`,
`user-guide/quick-start`, `user-guide/creating-projects`,
`user-guide/cli-reference`, `user-guide/choosing-a-starter`,
`user-guide/using-templates`, `user-guide/installation`,
`user-guide/adding-routes`, `tutorial/getting-started`,
`tutorial/first-project`, `tutorial/basic-api-server`,
`tutorial/custom-response-handling`, `tutorial/mcp-integration`,
`tutorial/auth-jwt`, `tutorial/sqlmodel`, `tutorial/domain-starter`,
`tutorial/llm-agent`, `reference/preset-feature-matrix`, `reference/faq`,
`reference/template-quality-assurance`, `contributing/development-setup`,
`contributing/template-creation-guide` and `contributing/code-guidelines`.
In all seven locales only the `fastapi-empty` row was removed from `index`.
Translated pages still show the earlier behaviour; follow the English pages.

*Snapshot verified 2026-10-14, after the v1.5.0 release. All six translated
locales were brought to parity with the English sources: the three tutorials
added in v1.4.0 were translated and every page that had drifted since its
original translation was re-synced. Translations can still lag within a
release — if a translated page disagrees with English, trust English.* These counts are maintained by hand;
to recount the current state from the repo root, run:

```console
$ for loc in en ko ja zh es fr de; do
    echo "$loc: $(find docs/$loc -name '*.md' 2>/dev/null | wc -l | tr -d ' ')"
  done
```

If the recount disagrees with the table, the table is stale — please
update it (or open a PR / issue noting the drift).

Legend:

- ✅ **Source of truth** — the locale we author against.
- ✅ **Complete** — every English page has a translated counterpart.
  Individual pages may still lag behind an English update within a release.
- 🟡 **Partial** — some pages translated; missing pages fall back.
- 🔴 **Skeleton** — language switcher entry exists, but no translated
  pages are checked in yet. The site renders English content under the
  translated nav labels.

## How fallback works

The docs site uses
[`mkdocs-static-i18n`](https://github.com/ultrabug/mkdocs-static-i18n)
with `fallback_to_default: true`. This means:

- For each translated locale, MkDocs only writes pages that exist in
  that locale's directory.
- For every page **not** present in a locale, the build falls back to
  the English version of that page.
- The site-wide language switcher always lists every configured locale
  regardless of how many pages each one has, because the build emits a
  reachable URL for each (page → fallback to English if needed).

So a 🔴 Skeleton entry in the language switcher is **not** a promise
that the docs are translated — only that the locale build target is
configured. The behaviour is intentional (out-of-tree contributors can
incrementally translate a page at a time without breaking the link
graph), but it makes the language switcher look more complete than the
underlying content actually is.

## How to read the docs site

- **Always default to English** if you want the most accurate, current
  information.
- **Use a translated locale** only after checking this page for the
  locale's status. If it's 🟡 or 🔴 and you hit a topic that hasn't been
  translated, you're reading an English fallback under a translated nav
  label.

## How to help

The current rollout is **one tracking issue per locale**, with the work
broken into **phases** — for example `ko` is being landed across
Phase 1 (top-level + core user-guide), Phase 2 (remaining user-guide +
all tutorials), Phase 3 (contributing + reference). Each phase ships
as its own PR so reviewers can sign off on a coherent slice without
waiting for the entire locale to be finished.

If you'd like to contribute:

1. Read the [Translation Guide](../contributing/translation-guide.md)
   for the workflow, tooling, and style conventions.
2. **Check or open the locale tracking issue first.** If a locale
   already has an open tracking issue, claim a phase (or a specific
   page within a phase) there so the work doesn't double up. If no
   tracking issue exists for the locale you want to work on, open one
   that lists which pages belong to which phase, then start with
   Phase 1.
3. **One PR per phase is the preferred shape.** Smaller "fix this
   single page" PRs are still welcome — especially for correcting an
   out-of-sync translation — but for net-new locale work, batching by
   phase keeps glossary decisions and cross-link wording consistent
   across the slice.
4. Open the PR adding files under `docs/<locale>/<same path>`. Keep
   filenames identical to the English source so MkDocs picks them up
   automatically.
5. Treat localized changelog pages as wrappers around the canonical
   English `CHANGELOG.md` unless project policy explicitly changes.
6. Update this page's table to reflect the new completeness count
   (use the recount snippet at the top of this page) and bump the
   "Snapshot verified" date so reviewers can see when it was last
   reconciled. Note in the "Notes" column which phase has landed if
   the locale is still partial.

Bug reports about translated pages going out of sync with the English
source are welcome — please link the English page and the translated
page so we can triage.

## Why we ship 🔴 Skeleton locales at all

Two reasons:

1. **Predictable URL space.** Each locale already has its `/<locale>/`
   subtree reachable, so when a translated page lands the link is
   stable from day one — including links published in this guide.
2. **Lower contributor friction.** Contributors translating a single
   page don't have to also wire a new locale build into MkDocs config —
   they just drop the file in.

If a locale stays at 🔴 Skeleton with no contribution activity for an
extended period, we may revisit whether to keep its build target
enabled. That decision is tracked separately and is **not** something
this status page silently changes.
