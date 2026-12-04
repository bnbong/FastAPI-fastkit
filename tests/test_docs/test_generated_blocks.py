# --------------------------------------------------------------------------
# Test cases for the generated blocks of the docs (scripts/docs_blocks.py):
# every block in every locale equals its rendering, the parser rejects
# broken markers, and a rewrite fixes stale blocks in place.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from typing import Any, List

import click
import pytest

from .docs_support import DOCS, EN, docs_blocks, read

blocks = docs_blocks()


def _page(root: Path, rel: str, text: str, newline: str = "\n") -> Path:
    path = root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))
    return path


def _block(name: str, args: str = "", body: str = "stale") -> str:
    return f"{blocks.opening_marker(name, args)}\n{body}\n{blocks.CLOSE}\n"


# ------------------------------------------------------------ the docs tree


def test_every_generated_block_is_current() -> None:
    assert blocks.check(str(DOCS)) == []


def test_cli_reference_has_a_block_for_every_command() -> None:
    from fastapi_fastkit.cli import fastkit_cli

    found = {
        block.args
        for block in blocks.find_blocks(read(EN / "reference" / "cli.md"))
        if block.name == "cli"
    }
    commands = fastkit_cli.list_commands(click.Context(fastkit_cli))
    assert commands
    assert {""} | set(commands) <= found


# ---------------------------------------------------------------- parsing


def test_find_blocks_reads_name_args_and_body() -> None:
    text = "# T\n\n" + _block("concepts", "first-steps,testing", "a\nb")
    (block,) = blocks.find_blocks(text)
    assert (block.name, block.args, block.body) == (
        "concepts",
        "first-steps,testing",
        "a\nb",
    )
    assert (block.start, block.end) == (2, 5)


@pytest.mark.parametrize(
    "text, message",
    [
        (blocks.opening_marker("levels") + "\ntext\n", "not closed"),
        ("text\n" + blocks.CLOSE + "\n", "without a block"),
        (
            blocks.opening_marker("levels")
            + "\n"
            + blocks.opening_marker("rules")
            + "\n"
            + blocks.CLOSE
            + "\n",
            "inside a block",
        ),
    ],
)
def test_broken_markers_are_errors(text: str, message: str) -> None:
    with pytest.raises(blocks.BlockError, match=message):
        blocks.find_blocks(text)


def test_markers_inside_fenced_code_are_text() -> None:
    text = (
        "````markdown\n```\n"
        + _block("levels")
        + "```\n````\n\n~~~\n"
        + blocks.CLOSE
        + "\n~~~\n"
        + _block("rules")
    )
    assert [b.name for b in blocks.find_blocks(text)] == ["rules"]


def test_backtick_line_with_a_backtick_in_its_info_string_is_not_a_fence() -> None:
    # "``` x`y" is text in CommonMark; the blocks after it still count.
    text = (
        "``` x`y\n" + _block("levels") + "~~~ a`b\n" + "text\n~~~\n" + _block("rules")
    )
    assert [b.name for b in blocks.find_blocks(text)] == ["levels", "rules"]


# -------------------------------------------------------------- rendering


@pytest.mark.parametrize("lang", blocks.LANGUAGES)
@pytest.mark.parametrize(
    "name, args",
    [
        ("levels", ""),
        ("features", ""),
        ("rules", ""),
        ("package-managers", ""),
        ("examples", ""),
        ("concepts", ""),
        ("concepts", "level=hello"),
        ("concepts", "first-steps,testing"),
        ("doctor-checks", ""),
    ],
)
def test_every_renderer_works_in_every_locale(name: str, args: str, lang: str) -> None:
    body = blocks.render(name, args, lang)
    assert body.startswith("\n") and body.endswith("\n") and body.strip()
    assert all(line == line.rstrip() for line in body.split("\n"))


def test_concepts_blocks_follow_the_catalog() -> None:
    from fastapi_fastkit.catalog import load_catalog

    catalog = load_catalog("ko")
    body = blocks.render("concepts", "level=hello", "ko")
    expected = [
        f"- [{catalog.concept(c).title}]({catalog.concept(c).url})"
        for c in catalog.level("hello").concepts
    ]
    assert body.strip().split("\n") == expected
    assert blocks.render("concepts", "testing", "en") == (
        "\n- [Testing](https://fastapi.tiangolo.com/tutorial/testing/)\n"
    )


def test_cli_block_is_the_help_at_80_columns() -> None:
    body = blocks.render("cli", "init", "ko")
    lines = body.strip().split("\n")
    assert lines[0] == "```text" and lines[-1] == "```"
    assert lines[1] == "Usage: fastkit init [OPTIONS]"
    assert max(len(line) for line in lines) <= 80
    assert (
        blocks.render("cli", "", "en")
        .split("\n")[2]
        .startswith("Usage: fastkit [OPTIONS] COMMAND")
    )


def test_tables_have_a_row_per_item() -> None:
    from fastapi_fastkit.backend.doctor import default_checks
    from fastapi_fastkit.catalog import load_catalog

    catalog = load_catalog()
    levels = blocks.render("levels", "", "en").strip().split("\n")
    assert len(levels) == 2 + len(catalog.levels)
    assert levels[2].startswith("| `hello` |")
    examples = blocks.render("examples", "", "en").strip().split("\n")
    assert len(examples) == 2 + sum(t.kind == "example" for t in catalog.templates)
    checks = blocks.render("doctor-checks", "", "en").strip().split("\n")
    assert len(checks) == 2 + len(default_checks())


@pytest.mark.parametrize(
    "name, args, message",
    [
        ("nope", "", "unknown block"),
        ("concepts", "first-steps,nope", "unknown concept 'nope'"),
        ("concepts", "level=nope", "unknown level 'nope'"),
        ("cli", "nope", "unknown command 'nope'"),
        ("levels", "extra", "takes no arguments"),
    ],
)
def test_bad_blocks_are_refused(name: str, args: str, message: str) -> None:
    with pytest.raises(blocks.BlockError, match=message):
        blocks.render(name, args, "en")


def test_missing_locale_headings_fall_back_to_english(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(blocks.HEADINGS, "de", {"check": "Prüfung"})
    header = blocks.render("package-managers", "", "de").split("\n")[1]
    assert header.startswith("| Package manager |")
    monkeypatch.delitem(blocks.HEADINGS, "de")
    header = blocks.render("package-managers", "", "de").split("\n")[1]
    assert header.startswith("| Package manager |")


def test_blank_locale_heading_is_used_without_english_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A language whose axis descriptions end with their own punctuation
    # sets description_end to a space or to nothing.
    from fastapi_fastkit.catalog import load_catalog

    description = load_catalog("de").axis("database").description
    for value in ("", " "):
        monkeypatch.setitem(blocks.HEADINGS, "de", {"description_end": value})
        german = blocks.render("features", "", "de")
        assert f"\n{description}{value}Select with `--database OPTION`.\n" in german
    english = blocks.render("features", "", "en")
    assert "\nDatabase and ORM selection. Select with `--database OPTION`.\n" in english


def test_locale_headings_set_words_punctuation_and_joins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Joins, separators and sentence patterns come from HEADINGS, so a
    # language such as Japanese can drop the spaces around them.
    monkeypatch.setitem(
        blocks.HEADINGS,
        "ja",
        {
            "separator": "、",
            "join_or": "{items}または{last}",
            "join_and": "{items}と{last}",
            "selection": "{axis}が{values}",
            "rule_requires": "{when}には{require}が必要です。",
            "preset_template": "{template}(プリセット {preset})",
        },
    )
    rules = blocks.render("rules", "", "ja")
    assert "`PostgreSQL`、`MySQL`または`SQLite`が必要です。" in rules
    assert " or " not in rules and ", " not in rules
    levels = blocks.render("levels", "", "ja")
    assert "`fastapi-default`(プリセット `classic-layered`)" in levels
    features = blocks.render("features", "", "ja")
    assert "`, `" not in features


def _note_rule(message: str) -> Any:
    import dataclasses

    from fastapi_fastkit.catalog import load_catalog

    rule = next(r for r in load_catalog("en").rules if r.kind == "note")
    return dataclasses.replace(rule, message=message)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        # The CLI label is dropped, with a half-width or a full-width colon.
        ("Info: Redis is shared.", "Redis is shared."),
        ("提示：缓存和任务队列共用 Redis。", "缓存和任务队列共用 Redis。"),
        ("情報: Redis を共有します。", "Redis を共有します。"),
        # French puts a space before the colon of the label.
        ("Info : Redis est partagé.", "Redis est partagé."),
        # A message without a label is kept whole.
        ("Redis is shared: one server.", "Redis is shared: one server."),
        (
            "Redis est partagé : un seul serveur.",
            "Redis est partagé : un seul serveur.",
        ),
        (
            "缓存和任务队列共用 Redis：一个服务器。",
            "缓存和任务队列共用 Redis：一个服务器。",
        ),
    ],
)
def test_rule_note_drops_the_cli_label(message: str, expected: str) -> None:
    from fastapi_fastkit.catalog import load_catalog

    catalog = load_catalog("en")
    text = blocks._rule_text(catalog, _note_rule(message), "en")
    assert text.endswith(f": {expected}")
    assert text.count(":") == expected.count(":") + 1


def test_rule_note_of_the_catalog_reads_without_its_label() -> None:
    english = blocks.render("rules", "", "en").splitlines()[-1]
    assert english == (
        "- Caching `Redis` and Background tasks `Celery` or `Dramatiq`: "
        "Redis will be used for both caching and task queue (shared dependency)."
    )
    chinese = blocks.render("rules", "", "zh").splitlines()[-1]
    assert "提示" not in chinese
    assert chinese.endswith("时，缓存和任务队列都将使用 Redis（共享依赖）。")
    french = blocks.render("rules", "", "fr").splitlines()[-1]
    assert "Info" not in french
    assert french.endswith(
        "» : Redis sera utilisé à la fois pour le cache et pour la file de tâches "
        "(dépendance partagée)."
    )
    german = blocks.render("rules", "", "de").splitlines()[-1]
    assert "Info" not in german
    assert german.endswith(
        "“: Redis wird sowohl für das Caching als auch für die Task-Warteschlange "
        "verwendet (gemeinsame Abhängigkeit)."
    )


def test_selections_have_their_own_join(monkeypatch: pytest.MonkeyPatch) -> None:
    # Chinese quotes each selection in “”, which take no space around them,
    # while package lists still need the spaces of join_and.
    chinese = blocks.render("rules", "", "zh")
    assert "“缓存 `Redis`”和“后台任务 `Celery` 或 `Dramatiq`”" in chinese
    assert "” 和 “" not in chinese
    # An entry without join_selections joins selections with its join_and.
    monkeypatch.setitem(blocks.HEADINGS, "de", {"join_and": "{items} und {last}"})
    german = blocks.render("rules", "", "de").splitlines()[-1]
    assert german.startswith("- Caching `Redis` und ")


# ------------------------------------------------- check and rewrite modes


def _tree(tmp_path: Path) -> List[Path]:
    return [
        _page(tmp_path, "en/learn/a.md", "# A\n\n" + _block("concepts", "testing")),
        _page(
            tmp_path,
            "ko/learn/a.md",
            "# A\n\n" + _block("concepts", "testing"),
            newline="\r\n",
        ),
        _page(tmp_path, "en/b.md", "# B\n\n" + _block("nope")),
    ]


def test_check_lists_stale_and_unknown_blocks(tmp_path: Path) -> None:
    _tree(tmp_path)
    assert blocks.check(str(tmp_path)) == [
        "en/b.md: nope: unknown block 'nope'",
        "en/learn/a.md: concepts",
        "ko/learn/a.md: concepts",
    ]
    assert blocks.check(str(tmp_path), ["ko"]) == ["ko/learn/a.md: concepts"]


def test_check_reports_broken_markers(tmp_path: Path) -> None:
    _page(tmp_path, "en/c.md", blocks.opening_marker("levels") + "\n")
    assert blocks.check(str(tmp_path)) == [
        "en/c.md: line 1: block 'levels' is not closed"
    ]


def test_rewrite_fixes_stale_blocks_and_keeps_line_endings(tmp_path: Path) -> None:
    english, korean, unknown = _tree(tmp_path)
    before = unknown.read_bytes()
    assert blocks.main(["--docs", str(tmp_path)]) == 1  # the unknown block stays
    assert unknown.read_bytes() == before
    assert blocks.check(str(tmp_path)) == ["en/b.md: nope: unknown block 'nope'"]
    marker = blocks.opening_marker("concepts", "testing")
    assert korean.read_bytes().decode("utf-8") == (
        "# A\n\n"
        + marker
        + "\n"
        + blocks.render("concepts", "testing", "ko")
        + "\n"
        + blocks.CLOSE
        + "\n"
    ).replace("\n", "\r\n")
    assert english.read_bytes().decode("utf-8") == (
        "# A\n\n"
        + marker
        + "\n\n- [Testing](https://fastapi.tiangolo.com/tutorial/testing/)\n\n"
        + blocks.CLOSE
        + "\n"
    )


@pytest.mark.parametrize("check", [True, False])
def test_missing_docs_directory_fails(
    tmp_path: Path, check: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = str(tmp_path / "nope")
    argv = ["--docs", missing] + (["--check"] if check else [])
    assert blocks.main(argv) == 2
    assert "docs directory not found" in capsys.readouterr().err
    with pytest.raises(NotADirectoryError):
        blocks.check(missing)


def test_main_check_exit_codes_and_lang(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _tree(tmp_path)
    assert blocks.main(["--check", "--docs", str(tmp_path), "--lang", "ko"]) == 1
    assert capsys.readouterr().out.splitlines() == ["ko/learn/a.md: concepts"]
    assert blocks.main(["--docs", str(tmp_path), "--lang", "ko"]) == 0
    assert blocks.main(["--check", "--docs", str(tmp_path), "--lang", "ko"]) == 0
    assert blocks.main(["--check", "--docs", str(tmp_path)]) == 1
