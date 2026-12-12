import tempfile
import unittest
from collections import Counter
from pathlib import Path
from string import Formatter
from unittest.mock import patch

import localizacion as locale
from preferencias_app import AppSettings


class LocalizationTest(unittest.TestCase):
    def tearDown(self):
        locale.set_language(locale.DEFAULT_LANGUAGE)

    def test_catalogs_have_the_same_messages_and_placeholders(self):
        def fields(message):
            return Counter(field for _, field, _, _ in Formatter().parse(message) if field is not None)

        for code in locale.LANGUAGES:
            with self.subTest(language=code):
                messages = locale.read_catalog(code)
                self.assertEqual(messages.keys(), locale.ENGLISH.keys())
                for key, source in locale.ENGLISH.items():
                    self.assertTrue(messages[key].strip(), key)
                    self.assertEqual(fields(messages[key]), fields(source), key)

    def test_system_language_default_and_english_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"XDG_CONFIG_HOME": tmp}):
            self.assertEqual(AppSettings.load(), AppSettings("system", "system"))
            self.assertEqual(locale.resolve_language("system", ["es-ES"]), "es")
            self.assertEqual(locale.resolve_language("system", ["sv-SE", "ca_ES"]), "ca")
            self.assertEqual(locale.resolve_language("system", ["pt-PT"]), "pt-BR")
            self.assertEqual(locale.resolve_language("system", ["sv-SE", "C"]), "en")
            self.assertEqual(locale.resolve_language("en", ["ja-JP"]), "en")

    def test_settings_preserve_old_language_and_allow_return_to_system(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"XDG_CONFIG_HOME": tmp}):
            path = AppSettings.path()
            path.parent.mkdir()
            path.with_name("language").write_text("ja\n", encoding="utf-8")
            settings = AppSettings.load()
            locale.set_language(locale.resolve_language(settings.language, ["es"]))
            self.assertEqual(locale.tr("save"), "保存")
            path.write_text('{"language": "system", "theme": "dark"}', encoding="utf-8")
            self.assertEqual(AppSettings.load(), AppSettings("system", "dark"))
            path.write_text('{"language": ["es"], "theme": "unknown"}', encoding="utf-8")
            self.assertEqual(AppSettings.load(), AppSettings())

    def test_missing_translation_falls_back_to_english(self):
        with patch.object(locale, "messages", {}):
            self.assertEqual(locale.tr("save"), "Save")

    def test_helper_language_keeps_command_and_target_intact(self):
        target = "advanced>linux-recovery"
        self.assertEqual(locale.helper_args(["--language", "ca", "elegir", target]), ["elegir", target])
        self.assertEqual(locale.tr("save"), "Desa")
        self.assertEqual(locale.helper_args(["--language", "../../etc", "leer"]), ["leer"])
        self.assertEqual(locale.language, "en")
