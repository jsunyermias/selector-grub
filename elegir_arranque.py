#!/usr/bin/python3 -Es
"""Lee las opciones o guarda la elegida. La app lo ejecuta con permisos mediante polkit."""

import json
import sys

from almacen import choice_folder
from compartido import CHOICE_FILE, format_choice, read_choice
from generador_menuentries import atomic_write
from localizacion import helper_args
from vigilar_menu import SETTINGS


def main(args):
    uuid = json.loads(SETTINGS.read_text(encoding="utf-8"))["uuid"]
    if args == ["leer"]:
        with choice_folder(uuid, readonly=True) as folder:
            menu = (folder / "menuentries.txt").read_text(encoding="utf-8")
            try:
                choice = read_choice(folder / CHOICE_FILE)
            except ValueError:
                choice = ""
        print(json.dumps({"menu": menu, "choice": choice}))
    elif len(args) == 2 and args[0] == "elegir":
        data = format_choice(args[1])
        with choice_folder(uuid) as folder:
            atomic_write(folder / CHOICE_FILE, data.decode("utf-8"))
    else:
        raise ValueError("Uso: elegir_arranque.py leer | elegir ENTRADA")


if __name__ == "__main__":
    try:
        main(helper_args(sys.argv[1:]))
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
