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
    # The labels mkdocs.yml already translates (the same words as its
    # nav_translations). A translated language lists every section and page
    # label of the nav; a label missing from both falls back to the API, or
    # to the English text without an API key.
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
            "Installation": "설치",
            "Generate": "생성하기",
            "Understand": "이해하기",
            "Extend": "확장하기",
            "Test": "테스트하기",
            "Migrate": "도메인 구조로 옮기기",
            "Deploy": "배포하기",
            "Choose a Level": "레벨 고르기",
            "Customise Features": "기능 커스터마이즈하기",
            "Scripts and Config Files": "스크립트와 설정 파일",
            "Example Projects": "예제 프로젝트",
            "Check a Project": "프로젝트 검사하기",
            "Upgrade from 1.x": "1.x에서 업그레이드하기",
            "Troubleshooting": "문제 해결",
            "CLI": "CLI",
            "Levels and Features": "레벨과 기능",
            "Generated Projects": "생성된 프로젝트",
            "Development Setup": "개발 환경 설정",
            "Template Guide": "템플릿 가이드",
            "Translation Guide": "번역 가이드",
        },
        "ja": {
            "Home": "ホーム",
            "Start": "はじめに",
            "Web Generator": "Web ジェネレーター",
            "Learn": "学ぶ",
            "How-to": "ハウツーガイド",
            "Reference": "リファレンス",
            "Contributing": "コントリビューション",
            "Changelog": "変更履歴",
            "Installation": "インストール",
            "Generate": "アプリを生成する",
            "Understand": "コードを理解する",
            "Extend": "アプリを拡張する",
            "Test": "アプリをテストする",
            "Migrate": "ドメイン構成へ移行する",
            "Deploy": "本番環境にデプロイする",
            "Choose a Level": "レベルを選ぶ",
            "Customise Features": "機能をカスタマイズする",
            "Scripts and Config Files": "スクリプトと設定ファイル",
            "Example Projects": "サンプルプロジェクト",
            "Check a Project": "プロジェクトを検査する",
            "Upgrade from 1.x": "1.x からアップグレードする",
            "Troubleshooting": "トラブルシューティング",
            "CLI": "CLI",
            "Levels and Features": "レベルと機能",
            "Generated Projects": "生成されるプロジェクト",
            "Development Setup": "開発環境のセットアップ",
            "Template Guide": "テンプレートガイド",
            "Translation Guide": "翻訳ガイド",
        },
        "zh": {
            "Home": "首页",
            "Start": "开始使用",
            "Web Generator": "网页生成器",
            "Learn": "学习",
            "How-to": "操作指南",
            "Reference": "参考",
            "Contributing": "参与贡献",
            "Changelog": "更新日志",
            "Installation": "安装",
            "Generate": "生成应用",
            "Understand": "理解代码",
            "Extend": "扩展应用",
            "Test": "测试应用",
            "Migrate": "迁移到领域结构",
            "Deploy": "部署到生产环境",
            "Choose a Level": "选择级别",
            "Customise Features": "自定义功能",
            "Scripts and Config Files": "脚本和配置文件",
            "Example Projects": "示例项目",
            "Check a Project": "检查项目",
            "Upgrade from 1.x": "从 1.x 升级",
            "Troubleshooting": "故障排除",
            "CLI": "CLI",
            "Levels and Features": "级别和功能",
            "Generated Projects": "生成的项目",
            "Development Setup": "开发环境搭建",
            "Template Guide": "模板指南",
            "Translation Guide": "翻译指南",
        },
        "es": {
            "Home": "Inicio",
            "Start": "Empezar",
            "Web Generator": "Generador web",
            "Learn": "Aprender",
            "How-to": "Guías prácticas",
            "Reference": "Referencia",
            "Contributing": "Contribuir",
            "Changelog": "Registro de cambios",
            "Installation": "Instalación",
            "Generate": "Genera la aplicación",
            "Understand": "Entiende el código",
            "Extend": "Amplía la aplicación",
            "Test": "Prueba la aplicación",
            "Migrate": "Pasa a una estructura por dominios",
            "Deploy": "Despliega en producción",
            "Choose a Level": "Elige un nivel",
            "Customise Features": "Personaliza las funcionalidades",
            "Scripts and Config Files": "Scripts y archivos de configuración",
            "Example Projects": "Proyectos de ejemplo",
            "Check a Project": "Revisa un proyecto",
            "Upgrade from 1.x": "Actualiza desde 1.x",
            "Troubleshooting": "Solución de problemas",
            "CLI": "CLI",
            "Levels and Features": "Niveles y funcionalidades",
            "Generated Projects": "Proyectos generados",
            "Development Setup": "Entorno de desarrollo",
            "Template Guide": "Guía de plantillas",
            "Translation Guide": "Guía de traducción",
        },
        "fr": {
            "Home": "Accueil",
            "Start": "Démarrer",
            "Web Generator": "Générateur web",
            "Learn": "Apprendre",
            "How-to": "Guides pratiques",
            "Reference": "Référence",
            "Contributing": "Contribuer",
            "Changelog": "Journal des modifications",
            "Installation": "Installation",
            "Generate": "Générer l'application",
            "Understand": "Comprendre le code",
            "Extend": "Étendre l'application",
            "Test": "Tester l'application",
            "Migrate": "Passer à une structure par domaines",
            "Deploy": "Déployer en production",
            "Choose a Level": "Choisir un niveau",
            "Customise Features": "Personnaliser les fonctionnalités",
            "Scripts and Config Files": "Scripts et fichiers de configuration",
            "Example Projects": "Projets d'exemple",
            "Check a Project": "Vérifier un projet",
            "Upgrade from 1.x": "Mettre à niveau depuis 1.x",
            "Troubleshooting": "Dépannage",
            "CLI": "CLI",
            "Levels and Features": "Niveaux et fonctionnalités",
            "Generated Projects": "Projets générés",
            "Development Setup": "Environnement de développement",
            "Template Guide": "Guide des templates",
            "Translation Guide": "Guide de traduction",
        },
        "de": {
            "Home": "Startseite",
            "Start": "Start",
            "Web Generator": "Web-Generator",
            "Learn": "Lernen",
            "How-to": "Anleitungen",
            "Reference": "Referenz",
            "Contributing": "Mitwirken",
            "Changelog": "Änderungsprotokoll",
            "Installation": "Installation",
            "Generate": "Anwendung erzeugen",
            "Understand": "Code verstehen",
            "Extend": "Anwendung erweitern",
            "Test": "Anwendung testen",
            "Migrate": "Zur Domänenstruktur wechseln",
            "Deploy": "In Produktion deployen",
            "Choose a Level": "Stufe wählen",
            "Customise Features": "Features anpassen",
            "Scripts and Config Files": "Skripte und Konfigurationsdateien",
            "Example Projects": "Beispielprojekte",
            "Check a Project": "Projekt prüfen",
            "Upgrade from 1.x": "Von 1.x aktualisieren",
            "Troubleshooting": "Fehlerbehebung",
            "CLI": "CLI",
            "Levels and Features": "Stufen und Features",
            "Generated Projects": "Erzeugte Projekte",
            "Development Setup": "Entwicklungsumgebung",
            "Template Guide": "Template-Leitfaden",
            "Translation Guide": "Übersetzungsleitfaden",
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
