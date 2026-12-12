#!/usr/bin/python3 -Es
"""Activa o desactiva el selector en el GRUB de este Linux."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import adaptadores_inicio as startup
from almacen import RUN, choice_folder, command, data_volumes, is_connected
from compartido import CHOICE_FILE, MARKER_CONTENT, MARKER_NAME
from generador_menuentries import atomic_write, grub_config_path, integration_script, update_menu
from vigilar_menu import SETTINGS, STAMP


HOOK = Path("/etc/grub.d/09_selector_grub")


def write(path, contents, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, contents)
    path.chmod(mode)


def grub_tools():
    maker = shutil.which("grub-mkconfig") or shutil.which("grub2-mkconfig")
    checker = shutil.which("grub-script-check") or shutil.which("grub2-script-check")
    if not maker or not checker or not HOOK.parent.is_dir():
        raise ValueError("Este Linux no usa GRUB 2 o le faltan sus herramientas.")
    return maker, checker


def check_other_hooks(directory=HOOK.parent):
    for path in sorted(directory.glob("*")):
        if path.name == HOOK.name or not path.is_file() or not os.access(path, os.X_OK):
            continue
        script = path.read_text(encoding="utf-8", errors="replace")
        if "current.txt" in script and "default_entry" in script or "selector-grub.env" in script:
            raise ValueError(
                f"{path} es de una versión anterior del selector. Desactívalo con este comando y vuelve a intentarlo:\n\n"
                f"sudo chmod -x {path}"
            )


def rebuild_grub(config, tools, menu=None):
    """Genera y comprueba la configuración aparte. Solo entonces sustituye la que arranca."""
    maker, checker = tools
    fd, name = tempfile.mkstemp(prefix=".selector-grub-", dir=config.parent)
    os.close(fd)
    staged = Path(name)
    try:
        command(maker, "-o", staged)
        command(checker, staged)
        if menu is not None:
            update_menu(staged, menu)
        os.replace(staged, config)
    finally:
        staged.unlink(missing_ok=True)
        staged.with_name(staged.name + ".new").unlink(missing_ok=True)


def remove_data(uuid):
    with choice_folder(uuid) as folder:
        for name in ("menuentries.txt", CHOICE_FILE, MARKER_NAME):
            (folder / name).unlink(missing_ok=True)
        try:
            folder.rmdir()
        except OSError:
            pass  # Contiene algo que no es del selector.


def activate(uuid):
    tools = grub_tools()
    check_other_hooks()
    config = grub_config_path().resolve()
    init = startup.detect("auto")
    startup.prerequisites(init)
    previous = json.loads(SETTINGS.read_text(encoding="utf-8")) if SETTINGS.is_file() else None

    uuid = uuid.upper()
    if uuid not in {item["uuid"] for item in data_volumes()}:
        raise ValueError("No se encuentra ese pendrive o su formato no es FAT32.")
    previous_hook = HOOK.read_text(encoding="utf-8") if HOOK.exists() else None
    try:
        with choice_folder(uuid, create=True) as folder:
            write(HOOK, integration_script(uuid), 0o755)
            rebuild_grub(config, tools, folder / "menuentries.txt")
            atomic_write(folder / MARKER_NAME, MARKER_CONTENT + "\n")
        settings = {"uuid": uuid, "grub_config": str(config), "init": init}
        write(SETTINGS, json.dumps(settings, indent=2) + "\n", 0o644)
        STAMP.unlink(missing_ok=True)
        startup.enable(init, write)
    except Exception:
        if previous_hook is None:
            HOOK.unlink(missing_ok=True)
        else:
            write(HOOK, previous_hook, 0o755)
        if previous is None:
            SETTINGS.unlink(missing_ok=True)
        else:
            write(SETTINGS, json.dumps(previous, indent=2) + "\n", 0o644)
        rebuild_grub(config, tools)
        raise
    if previous and previous["uuid"] != uuid and is_connected(previous["uuid"]):
        remove_data(previous["uuid"])


def deactivate():
    if not SETTINGS.is_file():
        return
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    tools = grub_tools()
    startup.disable(settings["init"])
    HOOK.unlink(missing_ok=True)
    rebuild_grub(Path(settings["grub_config"]), tools)
    if is_connected(settings["uuid"]):
        try:
            remove_data(settings["uuid"])
        except (OSError, ValueError) as error:
            print(f"GRUB ya está como antes, pero quedan archivos en la unidad. {error}", file=sys.stderr)
    SETTINGS.unlink()
    STAMP.unlink(missing_ok=True)


def main(args):
    if os.geteuid() != 0:
        raise ValueError("Se necesitan permisos de administrador.")
    RUN.mkdir(mode=0o700, parents=True, exist_ok=True)
    if len(args) == 2 and args[0] == "activar":
        activate(args[1])
    elif args == ["desactivar"]:
        deactivate()
    else:
        raise ValueError("Uso: configurar_arranque.py activar UUID | desactivar")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
