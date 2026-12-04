#!/usr/bin/env python3
# --------------------------------------------------------------------------
# Generated blocks in the documentation pages.
#
#   python scripts/docs_blocks.py            rewrite every stale block
#   python scripts/docs_blocks.py --check    list stale blocks, exit 1 if any
#   python scripts/docs_blocks.py --lang ko  only docs/ko/
#
# A block is the Markdown between two marker lines:
#
#   <!-- fastkit:generated NAME [ARGS] -->
#   ...rendered Markdown...
#   <!-- /fastkit:generated -->
#
# NAME picks a renderer (RENDERERS); the content comes from the catalog in
# the page's language or from the CLI, so reference tables and help texts
# never drift from the code. Markers inside fenced code blocks are text, not
# blocks. Each file keeps its line endings. Stdlib + fastapi_fastkit only;
# the CLI and doctor modules (rich, click) load only for their blocks.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Dict, Iterator, List, Optional, Sequence

if TYPE_CHECKING:
    from fastapi_fastkit.catalog import Catalog, Rule

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
LANGUAGES = ("en", "ko", "ja", "zh", "es", "fr", "de")

OPEN = re.compile(r"^<!-- fastkit:generated ([a-z][a-z0-9-]*)(?: +(\S.*?))? *-->$")
CLOSE = "<!-- /fastkit:generated -->"
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")

#: Fixed words and sentence patterns of the rendered blocks, by language.
#: Every language-dependent piece of a rendering is here, punctuation and
#: list joins included. A translated language has every key of "en" with
#: the same placeholders (tests/test_docs/test_locale_parity.py); a language
#: without an entry, or a missing key, falls back to English.
HEADINGS: Dict[str, Dict[str, str]] = {
    "en": {
        "level": "Level",
        "description": "Description",
        "template": "Template",
        "database_question": "Database question",
        "read_first": "Read first",
        "preset_template": "{template} (preset {preset})",
        "yes_default": "Yes (default: {default})",
        "no": "No",
        "option": "Option",
        "summary": "Summary",
        "runtime": "Runtime packages",
        "dev": "Dev packages",
        "link": "Learn more",
        "docs": "Documentation",
        "built_in": "Built in to every project.",
        "description_end": ". ",
        "select_database": "Select with `--database OPTION`.",
        "select_feature": "Select with `--feature {axis}=OPTION`.",
        "select_feature_multi": (
            "Select with `--feature {axis}=OPTION`; several options are "
            "separated by commas."
        ),
        "rule_requires": "{when} needs {require}.",
        "rule_implies": "{when} also selects {add}.",
        "rule_adds": "{when} adds {packages}.",
        "rule_note": "{when}: {message}",
        "any": "any {axis}",
        "selection": "{axis} {values}",
        "separator": ", ",
        "join_or": "{items} or {last}",
        "join_and": "{items} and {last}",
        # Joins the selections of a rule ("{when}" with two axes).
        "join_selections": "{items} and {last}",
        "dev_package": "{package} (dev)",
        "package_manager": "Package manager",
        "dependency_file": "Dependency file",
        "check": "Check",
        "title": "Title",
        "severity": "Severity",
    },
    "ko": {
        "level": "레벨",
        "description": "설명",
        "template": "템플릿",
        "database_question": "데이터베이스 질문",
        "read_first": "먼저 읽을 파일",
        "preset_template": "{template}(프리셋 {preset})",
        "yes_default": "예(기본값: {default})",
        "no": "아니요",
        "option": "옵션",
        "summary": "요약",
        "runtime": "런타임 패키지",
        "dev": "개발 패키지",
        "link": "더 알아보기",
        "docs": "문서",
        "built_in": "모든 프로젝트에 기본으로 들어 있습니다.",
        # The Korean axis descriptions end with their own period.
        "description_end": " ",
        "select_database": "옵션은 `--database OPTION`으로 지정합니다.",
        "select_feature": "옵션은 `--feature {axis}=OPTION`으로 지정합니다.",
        "select_feature_multi": (
            "옵션은 `--feature {axis}=OPTION`으로 지정하며, 여러 옵션은 "
            "쉼표로 구분합니다."
        ),
        "rule_requires": "{when} 옵션을 사용하려면 {require} 옵션이 필요합니다.",
        "rule_implies": "{when} 옵션을 선택하면 {add} 옵션도 함께 선택됩니다.",
        "rule_adds": "{when} 옵션을 선택하면 {packages} 패키지가 추가됩니다.",
        "rule_note": "{when} 옵션을 선택한 경우: {message}",
        "any": "아무 {axis}",
        "selection": "{axis} {values}",
        "separator": ", ",
        "join_or": "{items} 또는 {last}",
        "join_and": "{items} 및 {last}",
        "join_selections": "{items} 및 {last}",
        "dev_package": "{package}(개발용)",
        "package_manager": "패키지 관리자",
        "dependency_file": "의존성 파일",
        "check": "검사",
        "title": "제목",
        "severity": "심각도",
    },
    "ja": {
        "level": "レベル",
        "description": "説明",
        "template": "テンプレート",
        "database_question": "データベースの質問",
        "read_first": "最初に読むファイル",
        "preset_template": "{template}(プリセット {preset})",
        "yes_default": "あり(既定値: {default})",
        "no": "なし",
        "option": "オプション",
        "summary": "概要",
        "runtime": "実行時のパッケージ",
        "dev": "開発用のパッケージ",
        "link": "詳しく見る",
        "docs": "ドキュメント",
        "built_in": "すべてのプロジェクトに組み込まれています。",
        # The Japanese axis descriptions end with their own 。, and Japanese
        # puts no space between sentences.
        "description_end": "",
        "select_database": "オプションは `--database OPTION` で指定します。",
        "select_feature": "オプションは `--feature {axis}=OPTION` で指定します。",
        "select_feature_multi": (
            "オプションは `--feature {axis}=OPTION` で指定します。複数の"
            "オプションはカンマで区切ります。"
        ),
        # Each selection is quoted in 「」, so the particles that follow it
        # need no space, whether it ends with a code span or with a word.
        "rule_requires": "{when}には、{require}が必要です。",
        "rule_implies": "{when}を選ぶと、{add}も選択されます。",
        "rule_adds": "{when}を選ぶと、{packages} が追加されます。",
        "rule_note": "{when}を選んだ場合、{message}",
        "any": "「任意の{axis}」",
        "selection": "「{axis}の {values}」",
        "separator": "、",
        "join_or": "{items} または {last}",
        "join_and": "{items}、{last}",
        "join_selections": "{items}、{last}",
        "dev_package": "開発用の {package}",
        "package_manager": "パッケージマネージャー",
        "dependency_file": "依存関係ファイル",
        "check": "チェック",
        "title": "タイトル",
        "severity": "重大度",
    },
    "zh": {
        "level": "级别",
        "description": "说明",
        "template": "模板",
        "database_question": "询问数据库",
        "read_first": "首先阅读",
        "preset_template": "{template}（预设 {preset}）",
        "yes_default": "是（默认：{default}）",
        "no": "否",
        "option": "选项",
        "summary": "简介",
        "runtime": "运行时依赖包",
        "dev": "开发依赖包",
        "link": "了解更多",
        "docs": "文档",
        "built_in": "所有项目都已内置。",
        # The Chinese axis descriptions end with their own 。, and Chinese
        # puts no space between sentences.
        "description_end": "",
        "select_database": "选项通过 `--database OPTION` 指定。",
        "select_feature": "选项通过 `--feature {axis}=OPTION` 指定。",
        "select_feature_multi": (
            "选项通过 `--feature {axis}=OPTION` 指定；多个选项之间用逗号分隔。"
        ),
        # Each selection is quoted in “”, so the words around it need no
        # space, whether it ends with a code span or with a word.
        "rule_requires": "选择{when}时，必须同时选择{require}。",
        "rule_implies": "选择{when}时，也会自动选择{add}。",
        "rule_adds": "选择{when}时，会添加 {packages}。",
        "rule_note": "选择{when}时，{message}",
        "any": "“任意{axis}”",
        "selection": "“{axis} {values}”",
        "separator": "、",
        "join_or": "{items} 或 {last}",
        "join_and": "{items} 和 {last}",
        # The selections are quoted in “”, which take no space around them.
        "join_selections": "{items}和{last}",
        "dev_package": "{package}（开发依赖）",
        "package_manager": "包管理器",
        "dependency_file": "依赖文件",
        "check": "检查项",
        "title": "标题",
        "severity": "严重级别",
    },
    "es": {
        "level": "Nivel",
        "description": "Descripción",
        "template": "Plantilla",
        "database_question": "Pregunta por la base de datos",
        "read_first": "Qué leer primero",
        "preset_template": "{template} (preset {preset})",
        "yes_default": "Sí (por defecto: {default})",
        "no": "No",
        "option": "Opción",
        "summary": "Resumen",
        "runtime": "Paquetes de ejecución",
        "dev": "Paquetes de desarrollo",
        "link": "Más información",
        "docs": "Documentación",
        "built_in": "Forma parte de todos los proyectos.",
        "description_end": ". ",
        "select_database": "Para elegir una opción, usa `--database OPTION`.",
        "select_feature": "Para elegir una opción, usa `--feature {axis}=OPTION`.",
        "select_feature_multi": (
            "Para elegir una opción, usa `--feature {axis}=OPTION`; separa "
            "varias opciones con comas."
        ),
        # The axis label is a capitalised menu label, so it is quoted in «»
        # after the values; the infinitive subject keeps the verb singular
        # whatever the values are.
        "rule_requires": "Elegir {when} requiere {require}.",
        "rule_implies": "Elegir {when} también selecciona {add}.",
        "rule_adds": "Elegir {when} añade {packages}.",
        "rule_note": "Con {when}: {message}",
        "any": "cualquier opción en «{axis}»",
        "selection": "{values} en «{axis}»",
        "separator": ", ",
        "join_or": "{items} o {last}",
        "join_and": "{items} y {last}",
        "join_selections": "{items} y {last}",
        "dev_package": "{package} (para desarrollo)",
        "package_manager": "Gestor de paquetes",
        "dependency_file": "Archivo de dependencias",
        "check": "Revisión",
        "title": "Título",
        "severity": "Gravedad",
    },
    "fr": {
        "level": "Niveau",
        "description": "Description",
        "template": "Template",
        "database_question": "Question sur la base de données",
        "read_first": "À lire en premier",
        "preset_template": "{template} (preset {preset})",
        "yes_default": "Oui (par défaut : {default})",
        "no": "Non",
        "option": "Option",
        "summary": "Résumé",
        "runtime": "Paquets d'exécution",
        "dev": "Paquets de développement",
        "link": "En savoir plus",
        "docs": "Documentation",
        "built_in": "Inclus dans chaque projet.",
        "description_end": ". ",
        "select_database": "Pour choisir une option, utilisez `--database OPTION`.",
        "select_feature": "Pour choisir une option, utilisez `--feature {axis}=OPTION`.",
        "select_feature_multi": (
            "Pour choisir une option, utilisez `--feature {axis}=OPTION` ; "
            "séparez plusieurs options par des virgules."
        ),
        # The axis label is a capitalised menu label, so it is quoted in « »
        # after the values; the infinitive subject keeps the verb singular
        # and avoids any article or elision before the inserted values.
        "rule_requires": "Choisir {when} nécessite {require}.",
        "rule_implies": "Choisir {when} sélectionne aussi {add}.",
        "rule_adds": "Choisir {when} ajoute {packages}.",
        "rule_note": "Avec {when} : {message}",
        "any": "n'importe quelle option dans « {axis} »",
        "selection": "{values} dans « {axis} »",
        "separator": ", ",
        "join_or": "{items} ou {last}",
        "join_and": "{items} et {last}",
        "join_selections": "{items} et {last}",
        "dev_package": "{package} (pour le développement)",
        "package_manager": "Gestionnaire de paquets",
        "dependency_file": "Fichier de dépendances",
        "check": "Vérification",
        "title": "Titre",
        "severity": "Gravité",
    },
    "de": {
        "level": "Stufe",
        "description": "Beschreibung",
        "template": "Template",
        "database_question": "Frage nach der Datenbank",
        "read_first": "Zuerst lesen",
        "preset_template": "{template} (Preset {preset})",
        "yes_default": "Ja (Defaultwert: {default})",
        "no": "Nein",
        "option": "Option",
        "summary": "Zusammenfassung",
        "runtime": "Laufzeitpakete",
        "dev": "Entwicklungspakete",
        "link": "Mehr erfahren",
        "docs": "Dokumentation",
        "built_in": "In jedem Projekt enthalten.",
        "description_end": ". ",
        "select_database": "Wähle eine Option mit `--database OPTION`.",
        "select_feature": "Wähle eine Option mit `--feature {axis}=OPTION`.",
        "select_feature_multi": (
            "Wähle eine Option mit `--feature {axis}=OPTION`; mehrere Optionen "
            "trennst du durch Kommas."
        ),
        # The axis label is quoted in „“ after the values, so no article,
        # case ending or compound depends on it; "Die Auswahl von" keeps the
        # verb singular whatever the selections are.
        "rule_requires": "Die Auswahl von {when} erfordert {require}.",
        "rule_implies": "Die Auswahl von {when} wählt auch {add} aus.",
        "rule_adds": "Die Auswahl von {when} fügt {packages} hinzu.",
        "rule_note": "Bei {when}: {message}",
        "any": "eine beliebige Option unter „{axis}“",
        "selection": "{values} unter „{axis}“",
        "separator": ", ",
        "join_or": "{items} oder {last}",
        "join_and": "{items} und {last}",
        "join_selections": "{items} und {last}",
        "dev_package": "{package} (für die Entwicklung)",
        "package_manager": "Paketmanager",
        "dependency_file": "Abhängigkeitsdatei",
        "check": "Prüfung",
        "title": "Titel",
        "severity": "Schweregrad",
    },
}

#: HEADINGS keys a language may set to an empty or whitespace-only text:
#: ``description_end`` follows an axis description, and a language whose
#: descriptions end with their own punctuation needs only a space or
#: nothing there.
BLANK_ALLOWED = frozenset({"description_end"})


class BlockError(Exception):
    """A block that cannot be rendered (unknown name, bad arguments)."""


@dataclass(frozen=True)
class Block:
    """One generated block of a page; line numbers are 0-based."""

    name: str
    args: str
    #: Line of the opening marker.
    start: int
    #: Line of the closing marker.
    end: int
    #: Text between the two markers, lines joined with "\n".
    body: str


# ---------------------------------------------------------------- parsing


def find_blocks(text: str) -> List[Block]:
    """
    The generated blocks of a page, in order.

    :raises BlockError: on a closing marker without an opening one, an
        opening marker inside a block, or a block that is never closed
    """
    lines = text.replace("\r\n", "\n").split("\n")
    blocks: List[Block] = []
    fence: Optional[str] = None
    index = 0
    while index < len(lines):
        line = lines[index]
        if fence is not None:
            match = FENCE.match(line)
            if (
                match
                and match.group(1)[0] == fence[0]
                and len(match.group(1)) >= len(fence)
            ):
                if not line.strip().strip(fence[0]):
                    fence = None
            index += 1
            continue
        match = FENCE.match(line)
        # A backtick fence's info string cannot contain a backtick
        # (CommonMark); such a line is text, not a fence.
        if match and not (match.group(1)[0] == "`" and "`" in line[match.end() :]):
            fence = match.group(1)
            index += 1
            continue
        if line.rstrip() == CLOSE:
            raise BlockError(f"line {index + 1}: closing marker without a block")
        opening = OPEN.match(line.rstrip())
        if not opening:
            index += 1
            continue
        end = index + 1
        while end < len(lines) and lines[end].rstrip() != CLOSE:
            if OPEN.match(lines[end].rstrip()):
                raise BlockError(f"line {end + 1}: block opened inside a block")
            end += 1
        if end == len(lines):
            raise BlockError(
                f"line {index + 1}: block '{opening.group(1)}' is not closed"
            )
        blocks.append(
            Block(
                name=opening.group(1),
                args=opening.group(2) or "",
                start=index,
                end=end,
                body="\n".join(lines[index + 1 : end]),
            )
        )
        index = end + 1
    return blocks


# -------------------------------------------------------------- rendering


def _text(lang: str, key: str) -> str:
    # A key the language defines is used as it is, even when it is blank
    # (only the BLANK_ALLOWED keys may be; the docs tests check the rest).
    entry = HEADINGS.get(lang, {})
    return entry[key] if key in entry else HEADINGS["en"][key]


def _catalog(lang: str) -> "Catalog":
    from fastapi_fastkit.catalog import load_catalog

    return load_catalog(lang)


def _cell(value: str) -> str:
    return " ".join(value.split()).replace("|", "\\|")


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(_cell(h) for h in header) + " |"]
    lines.append("|" + "|".join(" --- " for _ in header) + "|")
    lines.extend("| " + " | ".join(_cell(c) for c in row) + " |" for row in rows)
    return "\n".join(lines)


def _code(value: str) -> str:
    return f"`{value}`"


def _codes(values: Sequence[str], lang: str) -> str:
    return _text(lang, "separator").join(_code(v) for v in values)


def _no_args(name: str, args: str) -> None:
    if args:
        raise BlockError(f"'{name}' takes no arguments, got '{args}'")


def render_levels(args: str, lang: str) -> str:
    _no_args("levels", args)
    catalog = _catalog(lang)
    default = catalog.axis("database").default
    rows = []
    for level in catalog.levels:
        if level.preset:
            preset = catalog.preset(level.preset)
            template = _text(lang, "preset_template").format(
                template=_code(preset.template), preset=_code(preset.id)
            )
        else:
            template = _code(level.template or "")
        if level.asks_database:
            database = str(level.bundle.get("database", default))
            question = _text(lang, "yes_default").format(default=database)
        else:
            question = _text(lang, "no")
        rows.append(
            [_code(level.id), level.description, template, question, level.read_first]
        )
    header = [
        _text(lang, key)
        for key in (
            "level",
            "description",
            "template",
            "database_question",
            "read_first",
        )
    ]
    return _table(header, rows)


def render_features(args: str, lang: str) -> str:
    _no_args("features", args)
    catalog = _catalog(lang)
    parts = []
    header = [
        _text(lang, key) for key in ("option", "summary", "runtime", "dev", "link")
    ]
    for axis in catalog.axes:
        if axis.id == "database":
            select = _text(lang, "select_database")
        else:
            key = "select_feature_multi" if axis.multi else "select_feature"
            select = _text(lang, key).format(axis=axis.id)
        rows = []
        for option in axis.options:
            if option.none:
                continue
            if option.concepts:
                concept = catalog.concept(option.concepts[0])
                link = f"[{concept.title}]({concept.url})"
            elif option.docs:
                link = f"[{_text(lang, 'docs')}]({option.docs})"
            else:
                link = ""
            summary = option.summary or (
                _text(lang, "built_in") if option.built_in else ""
            )
            rows.append(
                [
                    _code(option.id),
                    summary,
                    _codes(option.runtime, lang),
                    _codes(option.dev, lang),
                    link,
                ]
            )
        parts.append(
            f"### {axis.label}\n\n{axis.description}{_text(lang, 'description_end')}"
            f"{select}\n\n{_table(header, rows)}"
        )
    return "\n\n".join(parts)


def _join(values: Sequence[str], lang: str, word: str = "or") -> str:
    if len(values) < 2:
        return "".join(values)
    items = _text(lang, "separator").join(values[:-1])
    key = f"join_{word}"
    # An entry without its own "join_selections" joins selections like
    # other lists, with its "join_and".
    if word == "selections" and key not in HEADINGS.get(lang, {}):
        key = "join_and"
    return _text(lang, key).format(items=items, last=values[-1])


def _selection(
    catalog: "Catalog", values: Dict[str, tuple[str, ...]], lang: str
) -> str:
    parts = []
    for axis_id, choices in values.items():
        label = catalog.axis(axis_id).label
        if choices == ("*",):
            parts.append(_text(lang, "any").format(axis=label))
        else:
            values = _join([_code(c) for c in choices], lang)
            parts.append(_text(lang, "selection").format(axis=label, values=values))
    return _join(parts, lang, "selections")


def _rule_text(catalog: "Catalog", rule: "Rule", lang: str) -> str:
    when = _selection(catalog, dict(rule.when), lang)
    if rule.kind == "requires":
        require = _selection(catalog, dict(rule.require), lang)
        return _text(lang, "rule_requires").format(when=when, require=require)
    if rule.kind == "implies":
        add = _selection(catalog, dict(rule.add), lang)
        return _text(lang, "rule_implies").format(when=when, add=add)
    if rule.kind == "adds":
        packages = [_code(p) for p in rule.runtime] + [
            _text(lang, "dev_package").format(package=_code(p)) for p in rule.dev
        ]
        return _text(lang, "rule_adds").format(
            when=when, packages=_join(packages, lang, "and")
        )
    # Note messages start with a label ("Info: ", French "Info : ", Chinese
    # "提示：") for the CLI; the list item says what the note is about instead.
    message = re.sub(r"^[^\s:：]{1,12} ?(?::\s+|：\s*)", "", rule.message or "")
    return _text(lang, "rule_note").format(when=when, message=message)


def render_rules(args: str, lang: str) -> str:
    _no_args("rules", args)
    catalog = _catalog(lang)
    return "\n".join(f"- {_rule_text(catalog, rule, lang)}" for rule in catalog.rules)


def render_package_managers(args: str, lang: str) -> str:
    _no_args("package-managers", args)
    catalog = _catalog(lang)
    rows = [
        [_code(pm.id), _code(pm.dependency_file), pm.description]
        for pm in catalog.package_managers
    ]
    header = [
        _text(lang, key)
        for key in ("package_manager", "dependency_file", "description")
    ]
    return _table(header, rows)


def render_examples(args: str, lang: str) -> str:
    _no_args("examples", args)
    catalog = _catalog(lang)
    rows = [
        [_code(t.id), t.description, t.read_first]
        for t in catalog.templates
        if t.kind == "example"
    ]
    header = [_text(lang, key) for key in ("template", "description", "read_first")]
    return _table(header, rows)


def render_concepts(args: str, lang: str) -> str:
    catalog = _catalog(lang)
    if not args:
        ids = [concept.id for concept in catalog.concepts]
    elif args.startswith("level="):
        level_id = args[len("level=") :]
        try:
            ids = list(catalog.level(level_id).concepts)
        except KeyError:
            raise BlockError(f"unknown level '{level_id}'") from None
    else:
        ids = [part for part in args.split(",") if part]
    lines = []
    for concept_id in ids:
        try:
            concept = catalog.concept(concept_id)
        except KeyError:
            raise BlockError(f"unknown concept '{concept_id}'") from None
        lines.append(f"- [{concept.title}]({concept.url})")
    return "\n".join(lines)


def render_cli(args: str, lang: str) -> str:
    import click

    from fastapi_fastkit.cli import fastkit_cli

    group = click.Context(
        fastkit_cli, info_name="fastkit", terminal_width=80, max_content_width=80
    )
    if not args:
        text = fastkit_cli.get_help(group)
    else:
        command = fastkit_cli.get_command(group, args)
        if command is None:
            raise BlockError(f"unknown command '{args}'")
        context = click.Context(
            command,
            info_name=args,
            parent=group,
            terminal_width=80,
            max_content_width=80,
        )
        text = command.get_help(context)
    body = "\n".join(line.rstrip() for line in text.strip("\n").split("\n"))
    return f"```text\n{body}\n```"


def render_doctor_checks(args: str, lang: str) -> str:
    _no_args("doctor-checks", args)
    from fastapi_fastkit.backend.doctor import default_checks

    rows = [[_code(c.id), c.title, c.severity.value] for c in default_checks()]
    header = [_text(lang, key) for key in ("check", "title", "severity")]
    return _table(header, rows)


#: Block name -> renderer(args, lang) returning Markdown without the markers.
RENDERERS: Dict[str, Callable[[str, str], str]] = {
    "levels": render_levels,
    "features": render_features,
    "rules": render_rules,
    "package-managers": render_package_managers,
    "examples": render_examples,
    "concepts": render_concepts,
    "cli": render_cli,
    "doctor-checks": render_doctor_checks,
}


def render(name: str, args: str, lang: str) -> str:
    """
    The body a block must hold: a blank line, the rendering, a blank line.

    :raises BlockError: for an unknown name or arguments the renderer refuses
    """
    renderer = RENDERERS.get(name)
    if renderer is None:
        raise BlockError(f"unknown block '{name}'")
    return "\n" + renderer(args, lang) + "\n"


def opening_marker(name: str, args: str = "") -> str:
    return f"<!-- fastkit:generated {name}{' ' + args if args else ''} -->"


# ------------------------------------------------------------------ pages


def pages(
    docs: str = DOCS, langs: Optional[Sequence[str]] = None
) -> Iterator[tuple[str, str]]:
    """(language, path) of every Markdown page, symlinked folders skipped."""
    for lang in langs or LANGUAGES:
        top = os.path.join(docs, lang)
        found: List[str] = []
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames.sort()
            found.extend(
                os.path.join(dirpath, name)
                for name in filenames
                if name.endswith(".md")
            )
        for path in sorted(found):
            yield lang, path


def _read(path: str) -> str:
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


@dataclass(frozen=True)
class Problem:
    """A stale block (``reason`` empty; fixed by a rewrite) or an error."""

    path: str
    name: str
    reason: str = ""

    @property
    def stale(self) -> bool:
        return not self.reason

    def __str__(self) -> str:
        parts = [self.path, self.name] + ([self.reason] if self.reason else [])
        return ": ".join(part for part in parts if part)


def update_text(text: str, lang: str, path: str = "") -> tuple[str, List[Problem]]:
    """
    ``text`` with every block rendered, and the problems found.

    A stale block is fixed in the returned text; a block that cannot be
    rendered is left as it is. A structural error (a marker without its
    pair) leaves the whole text unchanged.
    """
    try:
        blocks = find_blocks(text)
    except BlockError as error:
        return text, [Problem(path, "", str(error))]
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.replace("\r\n", "\n").split("\n")
    problems: List[Problem] = []
    for block in reversed(blocks):
        try:
            body = render(block.name, block.args, lang)
        except BlockError as error:
            problems.append(Problem(path, block.name, str(error)))
            continue
        if block.body != body:
            problems.append(Problem(path, block.name))
            lines[block.start + 1 : block.end] = body.split("\n")
    problems.reverse()
    if not any(problem.stale for problem in problems):
        return text, problems
    return newline.join(lines), problems


def run(
    docs: str = DOCS, langs: Optional[Sequence[str]] = None, write: bool = False
) -> List[Problem]:
    """
    Check (and with ``write`` rewrite) every page; return the problems, each
    with its path relative to ``docs`` and "/" separators.

    :raises NotADirectoryError: if ``docs`` is not a directory
    """
    if not os.path.isdir(docs):
        raise NotADirectoryError(f"docs directory not found: {docs}")
    report: List[Problem] = []
    for lang, path in pages(docs, langs):
        text = _read(path)
        shown = os.path.relpath(path, docs).replace(os.sep, "/")
        updated, problems = update_text(text, lang, shown)
        report.extend(problems)
        if write and updated != text:
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(updated)
    return report


def check(docs: str = DOCS, langs: Optional[Sequence[str]] = None) -> List[str]:
    """``path: NAME[: reason]`` for every problem (empty when all is current)."""
    return [str(problem) for problem in run(docs, langs, write=False)]


def _use_repo_sources() -> None:
    """Render from this checkout's ``src`` even if another fastkit is installed."""
    src = os.path.join(ROOT, "src")
    if os.path.isdir(os.path.join(src, "fastapi_fastkit")) and src not in sys.path:
        sys.path.insert(0, src)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the generated blocks of the docs."
    )
    parser.add_argument(
        "--check", action="store_true", help="list stale blocks and exit 1 if any"
    )
    parser.add_argument("--lang", choices=LANGUAGES, help="only this locale")
    parser.add_argument("--docs", default=DOCS, help=argparse.SUPPRESS)
    options = parser.parse_args(argv)
    _use_repo_sources()
    langs = [options.lang] if options.lang else None
    try:
        report = run(options.docs, langs, write=not options.check)
    except NotADirectoryError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for problem in report:
        if options.check or not problem.stale:
            print(problem)
        else:
            print(f"{problem} (rewritten)")
    if options.check:
        return 1 if report else 0
    # Rewritten blocks are fixed; blocks that cannot be rendered are not.
    return 1 if any(not problem.stale for problem in report) else 0


if __name__ == "__main__":
    sys.exit(main())
