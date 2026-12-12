"""Shared message catalog and the Linux language preference."""

import json
from pathlib import Path


DEFAULT_LANGUAGE = "en"
CATALOG = Path(__file__).resolve().parent / "locales"


def read_catalog(name):
    return json.loads((CATALOG / f"{name}.json").read_text(encoding="utf-8"))


LANGUAGES = read_catalog("languages")
ENGLISH = read_catalog(DEFAULT_LANGUAGE)
language = DEFAULT_LANGUAGE
messages = ENGLISH


def set_language(code):
    global language, messages
    language = code if code in LANGUAGES else DEFAULT_LANGUAGE
    messages = ENGLISH if language == DEFAULT_LANGUAGE else read_catalog(language)


def tr(key, *args):
    return messages.get(key, ENGLISH[key]).format(*args)


def resolve_language(preference, system_languages):
    if preference in LANGUAGES:
        return preference
    for tag in system_languages:
        normalized = tag.replace("_", "-").lower()
        primary = normalized.partition("-")[0]
        exact = next((code for code in LANGUAGES if code.lower() == normalized), None)
        if exact:
            return exact
        match = next((code for code in LANGUAGES if code.partition("-")[0] == primary), None)
        if match:
            return match
    return DEFAULT_LANGUAGE


def helper_args(args):
    """Accept a language from the caller without reading user files as root."""
    if len(args) >= 2 and args[0] == "--language":
        set_language(args[1])
        return args[2:]
    return args
