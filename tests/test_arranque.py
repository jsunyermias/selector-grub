import subprocess
import tempfile
import unittest
from pathlib import Path

from compartido import format_choice, read_choice
from generador_menuentries import integration_script


class ChoiceTest(unittest.TestCase):
    def test_grub_editenv_lee_la_eleccion_y_respeta_el_texto_literal(self):
        target = "avanzado>Linux de Joaquín (6.14) 'literal' $(texto)"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "selector-grub.env"
            output.write_bytes(format_choice(target))
            self.assertEqual(output.stat().st_size, 1024)
            self.assertEqual(read_choice(output), target)
            result = subprocess.check_output(["grub-editenv", output, "list"], encoding="utf-8")
            self.assertEqual(result, f"selector_entry={target}\n")

    def test_grub_editenv_puede_escribir_el_mismo_formato(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "selector-grub.env"
            subprocess.run(["grub-editenv", output, "create"], check=True)
            subprocess.run(["grub-editenv", output, "set", "selector_entry=windows"], check=True)
            self.assertEqual(read_choice(output), "windows")

    def test_identificadores_invalidos_no_entran_en_el_bloque(self):
        for target in ("", "windows\nextra=value", "x" * 1024):
            with self.subTest(target=target[:20]), self.assertRaises(ValueError):
                format_choice(target)

    def test_grub_solo_lee_la_variable_del_selector(self):
        with tempfile.TemporaryDirectory() as directory:
            hook = Path(directory) / "09_selector_grub"
            hook.write_text(integration_script("ABCD-1234"))
            config = Path(directory) / "grub.cfg"
            script = subprocess.check_output(["sh", hook])
            config.write_bytes(script)
            subprocess.run(["grub-script-check", config], check=True)
            self.assertIn(b"load_env -f ($selector_grub_volume)/selector-grub/selector-grub.env selector_entry", script)
            self.assertNotIn(b"source ", script)


if __name__ == "__main__":
    unittest.main()
