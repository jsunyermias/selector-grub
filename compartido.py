"""Formato de los archivos que comparten GRUB, Linux y Windows."""

from pathlib import Path
from shutil import which


FOLDER_NAME = "selector-grub"
MARKER_NAME = "selector-grub.volume"
MARKER_CONTENT = "selector-grub-v2"
CHOICE_FILE = "selector-grub.env"
ENV_HEADER = b"# GRUB Environment Block\n"
ENV_ENTRY = "selector_entry="


def has_marker(folder):
    try:
        return (folder / MARKER_NAME).read_text(encoding="utf-8-sig").strip() == MARKER_CONTENT
    except (OSError, UnicodeError):
        return False


def check_folder(folder):
    for candidate in (folder / FOLDER_NAME, folder):
        if has_marker(candidate) and (candidate / "menuentries.txt").is_file():
            return candidate
    raise ValueError(f"No se encontraron los datos del selector en {folder}.")


def format_choice(target):
    if not target or any(ord(character) < 32 for character in target):
        raise ValueError("Entrada de arranque no válida.")
    data = ENV_HEADER + f"{ENV_ENTRY}{target}\n".encode("utf-8")
    if len(data) > 1024:
        raise ValueError("El identificador es demasiado largo para el bloque de GRUB.")
    return data.ljust(1024, b"#")


def read_choice(path):
    if not path.is_file():
        return ""
    raw = path.read_bytes()
    if len(raw) != 1024 or not raw.startswith(ENV_HEADER):
        return ""
    for line in raw[len(ENV_HEADER):].decode("utf-8").split("\n"):
        if line.startswith(ENV_ENTRY):
            return line[len(ENV_ENTRY):]
    return ""


def reboot_command():
    systemctl = which("systemctl")
    if systemctl and Path("/run/systemd/system").is_dir():
        return systemctl, ["reboot"]
    reboot = which("reboot")
    if not reboot and Path("/sbin/reboot").is_file():
        reboot = "/sbin/reboot"
    return (reboot, []) if reboot else (None, [])
