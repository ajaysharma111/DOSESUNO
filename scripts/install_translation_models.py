#!/usr/bin/env python3
"""Install free Argos Translate language-pair models for offline DOSESUNO use.

Examples:
  python scripts/install_translation_models.py en hi
  python scripts/install_translation_models.py hi en
  python scripts/install_translation_models.py en mr
"""
import argparse
import sys

def main():
    parser = argparse.ArgumentParser(description="Install an offline Argos Translate language pair.")
    parser.add_argument("source", help="Source language code, e.g. en or hi")
    parser.add_argument("target", help="Target language code, e.g. hi or en")
    args = parser.parse_args()

    try:
        import argostranslate.package
    except ImportError:
        print("Missing dependency. Run: pip install -r requirements-translation.txt")
        return 1

    print("Refreshing the free Argos model catalogue (internet required for first download)...")
    argostranslate.package.update_package_index()
    available = argostranslate.package.get_available_packages()
    matches = [
        p for p in available
        if p.from_code == args.source and p.to_code == args.target
    ]
    if not matches:
        print(f"No Argos model is currently listed for {args.source} -> {args.target}.")
        print("No fallback language or cloud service was used. Keep the original text and choose another installed pair.")
        return 2

    package = sorted(matches, key=lambda p: getattr(p, "package_version", 0), reverse=True)[0]
    print(f"Downloading {args.source} -> {args.target} model...")
    package_path = package.download()
    argostranslate.package.install_from_path(package_path)
    print(f"Installed offline translation model: {args.source} -> {args.target}")
    print("After installation, translation runs locally without a paid API.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
