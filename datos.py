"""Lectura y guardado de la elección desde la app de Linux."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

import localizacion as locale
from compartido import CHOICE_FILE, check_folder, format_choice, read_choice
from localizacion import tr


HELPERS = Path("/usr/lib/selector-grub")
CANCELLED = 126


def helper_error(code, stderr):
    if code == CANCELLED:
        return tr("permission_cancelled")
    return stderr.strip() or tr("permission_failed")


class HelperStore:
    """El ayudante monta el pendrive, hace su trabajo y lo desmonta."""

    def run(self, *args):
        result = subprocess.run(
            ["pkexec", str(HELPERS / "elegir_arranque.py"), "--language", locale.language, *args], capture_output=True, text=True, encoding="utf-8",
        )
        if result.returncode:
            raise OSError(helper_error(result.returncode, result.stderr))
        return result.stdout

    def load(self):
        data = json.loads(self.run("leer"))
        return data["menu"], data["choice"]

    def save(self, target):
        format_choice(target)
        self.run("elegir", target)


class FolderStore:
    def __init__(self, folder):
        self.folder = check_folder(folder.expanduser().resolve())

    def load(self):
        menu = (self.folder / "menuentries.txt").read_text(encoding="utf-8")
        try:
            return menu, read_choice(self.folder / CHOICE_FILE)
        except ValueError:
            return menu, ""

    def save(self, target):
        data = format_choice(target)
        with tempfile.NamedTemporaryFile(dir=self.folder, delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.replace(temporary, self.folder / CHOICE_FILE)
        finally:
            temporary.unlink(missing_ok=True)
