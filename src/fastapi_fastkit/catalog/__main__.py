# --------------------------------------------------------------------------
# ``python -m fastapi_fastkit.catalog {export,strings}``
#
# ``export`` writes the catalog as JSON (docs build, web generator);
# ``strings`` prints the translation overlay skeleton as TOML.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import argparse
import json
import sys
from typing import Any, Mapping, Sequence

from .export import dumps
from .i18n import translatable_strings
from .loader import LANGUAGES, load_catalog


def _toml_string(value: str) -> str:
    # JSON string escapes are valid TOML basic-string escapes.
    return json.dumps(value, ensure_ascii=False)


def strings_toml(skeleton: Mapping[str, Any]) -> str:
    """
    Render :func:`~fastapi_fastkit.catalog.i18n.translatable_strings` as TOML.

    :param skeleton: ``{kind: {id: {field: text}}}``; ``guide`` is flat
        (``{key: text}``)
    :return: TOML text with quoted table keys
    """
    lines: list[str] = []
    for kind, entries in skeleton.items():
        if kind == "guide":
            if entries:
                lines.append("[guide]")
                for key, text in entries.items():
                    lines.append(f"{key} = {_toml_string(text)}")
                lines.append("")
            continue
        for item_id, fields in entries.items():
            header = f"{kind}.{_toml_string(item_id)}"
            lines.append(f"[{header}]")
            for field, text in fields.items():
                if field != "options":
                    lines.append(f"{field} = {_toml_string(text)}")
            lines.append("")
            for option_id, texts in fields.get("options", {}).items():
                lines.append(f"[{header}.options.{_toml_string(option_id)}]")
                for field, text in texts.items():
                    lines.append(f"{field} = {_toml_string(text)}")
                lines.append("")
    return "\n".join(lines)


def _write_stdout(text: str) -> None:
    # UTF-8 regardless of the console code page, so piping the output into
    # a file gives the same bytes on every platform.
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:
        sys.stdout.write(text)
        return
    sys.stdout.flush()
    buffer.write(text.encode("utf-8"))
    buffer.flush()


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point of ``python -m fastapi_fastkit.catalog``."""
    parser = argparse.ArgumentParser(prog="python -m fastapi_fastkit.catalog")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="write the catalog as JSON")
    export.add_argument("--lang", default="en", choices=LANGUAGES)
    export.add_argument("--out", help="output file (default: standard output)")
    commands.add_parser("strings", help="print the translation overlay skeleton")
    args = parser.parse_args(argv)

    if args.command == "export":
        text = dumps(load_catalog(args.lang))
        if args.out:
            with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        else:
            _write_stdout(text)
        return 0

    _write_stdout(strings_toml(translatable_strings(load_catalog())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
