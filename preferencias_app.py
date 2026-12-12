"""Preferencias locales de idioma y tema del selector."""

import json
import os
from dataclasses import dataclass
from pathlib import Path

from localizacion import LANGUAGES


SYSTEM = "system"
THEMES = (SYSTEM, "light", "dark")


def preferences_dir():
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "selector-grub"


@dataclass(frozen=True)
class AppSettings:
    language: str = SYSTEM
    theme: str = SYSTEM

    @staticmethod
    def path():
        return preferences_dir() / "settings.json"

    @classmethod
    def load(cls):
        try:
            stored = json.loads(cls.path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stored = None
        if not isinstance(stored, dict):
            # Las versiones anteriores guardaban solo el idioma.
            try:
                language = (preferences_dir() / "language").read_text(encoding="utf-8").strip()
            except (OSError, ValueError):
                language = SYSTEM
            stored = {"language": language}
        language = stored.get("language")
        theme = stored.get("theme")
        return cls(
            language if isinstance(language, str) and language in LANGUAGES else SYSTEM,
            theme if theme in THEMES else SYSTEM,
        )
