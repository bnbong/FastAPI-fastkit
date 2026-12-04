#!/usr/bin/env python3
# --------------------------------------------------------------------------
# Update navigation translations in mkdocs.yml automatically.
#
# This script reads navigation items from mkdocs.yml and generates translations
# for all configured languages using AI translation APIs.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import argparse
import logging
import os
import sys
from pathlib import Path
from typing import Any, List

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def extract_nav_items(nav_config: List[Any]) -> List[str]:
    """Extract all navigation item titles from nav configuration."""
    items = []

    def extract_recursive(nav_item: Any) -> None:
        if isinstance(nav_item, dict):
            for key, value in nav_item.items():
                items.append(key)
                if isinstance(value, list):
                    for sub_item in value:
                        extract_recursive(sub_item)
        elif isinstance(nav_item, str):
            items.append(nav_item)

    for item in nav_config:
        extract_recursive(item)

    return items


def translate_nav_item(
    text: str, target_lang: str, api_key: str = "", provider: str = "openai"
) -> str:
    """Translate a navigation item to target language."""
    # Section labels and the few page labels mkdocs.yml translates (the same
    # words as its nav_translations); other page labels stay English.
    translations = {
        "ko": {
            "Home": "홈",
            "Start": "시작하기",
            "Web Generator": "웹 생성기",
            "Learn": "배우기",
            "How-to": "실전 가이드",
            "Reference": "레퍼런스",
            "Contributing": "기여하기",
            "Changelog": "변경 로그",
        },
        "ja": {
            "Home": "ホーム",
            "Start": "はじめに",
            "Web Generator": "Webジェネレーター",
            "Learn": "学ぶ",
            "How-to": "ハウツー",
            "Reference": "リファレンス",
            "Contributing": "貢献",
            "Changelog": "変更履歴",
        },
        "zh": {
            "Home": "首页",
            "Start": "开始",
            "Web Generator": "网页生成器",
            "Learn": "学习",
            "How-to": "操作指南",
            "Reference": "参考",
            "Contributing": "贡献",
            "Changelog": "更新日志",
        },
        "es": {
            "Home": "Inicio",
            "Start": "Empezar",
            "Web Generator": "Generador web",
            "Learn": "Aprender",
            "How-to": "Guías prácticas",
            "Reference": "Referencia",
            "Contributing": "Contribuir",
            "Changelog": "Registro de Cambios",
        },
        "fr": {
            "Home": "Accueil",
            "Start": "Démarrer",
            "Web Generator": "Générateur web",
            "Learn": "Apprendre",
            "How-to": "Guides pratiques",
            "Reference": "Référence",
            "Contributing": "Contribuer",
            "Changelog": "Journal des Modifications",
        },
        "de": {
            "Home": "Startseite",
            "Start": "Start",
            "Web Generator": "Web-Generator",
            "Learn": "Lernen",
            "How-to": "Anleitungen",
            "Reference": "Referenz",
            "Contributing": "Beitragen",
            "Changelog": "Änderungsprotokoll",
        },
    }

    # Return pre-defined translation if available
    if target_lang in translations and text in translations[target_lang]:
        return translations[target_lang][text]

    # If API key is provided, use AI translation
    if api_key:
        # TODO: add another AI provider
        try:
            if provider == "openai":
                import openai

                client_openai = openai.OpenAI(api_key=api_key)
                response = client_openai.chat.completions.create(
                    model="gpt-5.6-sol",
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a translator. Translate only the text, no explanations.",
                        },
                        {
                            "role": "user",
                            "content": f"Translate '{text}' to {target_lang}",
                        },
                    ],
                    max_completion_tokens=1000,
                )
                response_content = response.choices[0].message.content
                if response_content is None:
                    return text
                return response_content.strip()
        except Exception as e:
            logger.warning(f"AI translation failed for '{text}': {e}")

    # Return original text if no translation available
    return text


def update_mkdocs_nav_translations(
    mkdocs_path: Path, api_key: str = "", provider: str = "openai"
) -> None:
    """Update nav_translations in mkdocs.yml file."""
    logger.info(f"Reading {mkdocs_path}")

    with open(mkdocs_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    # Extract navigation items
    nav_items = extract_nav_items(config.get("nav", []))
    logger.info(f"Found {len(nav_items)} navigation items")

    # Get languages from i18n plugin config
    i18n_config = None
    for plugin in config.get("plugins", []):
        if isinstance(plugin, dict) and "i18n" in plugin:
            i18n_config = plugin["i18n"]
            break

    if not i18n_config:
        logger.error("i18n plugin not found in mkdocs.yml")
        return

    # Update translations for each language
    for lang_config in i18n_config["languages"]:
        locale = lang_config.get("locale")
        if locale == "en":
            continue  # Skip English

        logger.info(f"Updating translations for {locale}")

        if "nav_translations" not in lang_config:
            lang_config["nav_translations"] = {}

        # Translate each nav item
        for item in nav_items:
            if item not in lang_config["nav_translations"]:
                translated = translate_nav_item(item, locale, api_key, provider)
                lang_config["nav_translations"][item] = translated
                logger.info(f"  {item} -> {translated}")

    # Write updated config
    logger.info(f"Writing updated config to {mkdocs_path}")
    with open(mkdocs_path, "w", encoding="utf-8") as f:
        yaml.dump(
            config, f, allow_unicode=True, default_flow_style=False, sort_keys=False
        )

    logger.info("Navigation translations updated successfully")


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Update navigation translations in mkdocs.yml"
    )
    parser.add_argument(
        "--mkdocs-file", type=str, default="mkdocs.yml", help="Path to mkdocs.yml file"
    )
    parser.add_argument(
        "--api-key", type=str, help="API key for AI translation (optional)"
    )
    parser.add_argument(
        "--api-provider",
        type=str,
        choices=["openai", "anthropic"],
        default="openai",
        help="AI API provider",
    )

    args = parser.parse_args()

    mkdocs_path = Path(args.mkdocs_file)
    if not mkdocs_path.exists():
        logger.error(f"File not found: {mkdocs_path}")
        sys.exit(1)

    # Get API key from args or environment
    api_key = args.api_key or os.getenv("TRANSLATION_API_KEY")

    update_mkdocs_nav_translations(mkdocs_path, api_key or "", args.api_provider)


if __name__ == "__main__":
    main()
