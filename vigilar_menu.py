#!/usr/bin/python3 -Es
"""Publica la lista de nuevo cuando cambian GRUB o sus archivos BLS."""

import argparse
import json
import sys
import time
from pathlib import Path

from almacen import RUN, choice_folder, is_connected
from generador_menuentries import BLS_CALL, atomic_write, default_bls_dir, update_menu


SETTINGS = Path("/etc/selector-grub/ajustes.json")
STAMP = RUN / "menu.json"


def signature(config):
    paths = [config, config.with_name("grubenv")]
    if BLS_CALL.search(config.read_text(encoding="utf-8")):
        paths.extend(sorted(default_bls_dir(config).glob("*.conf")))
    result = []
    for path in paths:
        try:
            info = path.stat()
        except FileNotFoundError:
            continue
        result.append((str(path), info.st_ino, info.st_size, info.st_mtime_ns))
    return result


def refresh(settings_file=SETTINGS, stamp=STAMP):
    """Monta la unidad solo si la lista ha cambiado y la unidad está conectada."""
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    config = Path(settings["grub_config"])
    before = signature(config)
    expected = json.dumps([settings["uuid"], before])
    if stamp.is_file() and stamp.read_text(encoding="utf-8") == expected:
        return False
    if not is_connected(settings["uuid"]):
        return False
    with choice_folder(settings["uuid"]) as folder:
        update_menu(config, folder / "menuentries.txt")
        if signature(config) == before:
            atomic_write(stamp, expected)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--una-vez", action="store_true", help="para cron o un hook de paquetes")
    args = parser.parse_args()
    previous_error = None
    while True:
        try:
            if refresh():
                print("Lista de GRUB actualizada.", flush=True)
            previous_error = None
        except (OSError, ValueError, KeyError) as error:
            message = str(error)
            if previous_error != message:
                print(f"Selector GRUB: {message}", file=sys.stderr, flush=True)
                previous_error = message
            if args.una_vez:
                return 1
        if args.una_vez:
            return 0
        time.sleep(15)


if __name__ == "__main__":
    sys.exit(main())
