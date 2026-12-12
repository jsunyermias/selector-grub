"""Encuentra el pendrive y lo monta solo mientras se usa. Nunca toca particiones EFI."""

import fcntl
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from compartido import FOLDER_NAME


RUN = Path("/run/selector-grub")
BY_UUID = Path("/dev/disk/by-uuid")
ESP_TYPES = {"C12A7328-F81F-11D2-BA4B-00A0C93EC93B", "0XEF"}
EFI_MOUNTS = {"/boot/efi", "/efi", "/boot"}
FAT_UUID = re.compile(r"[0-9A-F]{4}-[0-9A-F]{4}", re.IGNORECASE)
COLUMNS = "PATH,TYPE,FSTYPE,LABEL,UUID,PARTTYPE,SIZE,MODEL,HOTPLUG,RM,TRAN,MOUNTPOINTS"


def command(*args, input_text=None, statuses=(0,)):
    result = subprocess.run(
        [str(arg) for arg in args], input=input_text, text=True,
        capture_output=True, env={**os.environ, "LC_ALL": "C"},
    )
    if result.returncode not in statuses:
        detail = (result.stderr or result.stdout or "").strip()
        raise OSError(f"{args[0]} devolvió {result.returncode}. {detail}".strip())
    return result.stdout or ""


def lsblk():
    return json.loads(command("lsblk", "--json", "--tree", "--paths", "--output", COLUMNS))["blockdevices"]


def fat_volumes(nodes, removable=False, model=""):
    """Devuelve las particiones FAT de datos. Las EFI quedan siempre fuera."""
    for node in nodes:
        external = removable or bool(node.get("hotplug")) or bool(node.get("rm")) or node.get("tran") == "usb"
        name = (node.get("model") or model or "").strip()
        efi = (node.get("parttype") or "").upper() in ESP_TYPES or EFI_MOUNTS & set(node.get("mountpoints") or ())
        if node.get("fstype") == "vfat" and not efi and FAT_UUID.fullmatch(node.get("uuid") or ""):
            yield {
                "path": node["path"], "uuid": node["uuid"].upper(), "label": node.get("label") or "",
                "size": node.get("size") or "", "model": name, "external": external,
            }
        yield from fat_volumes(node.get("children") or (), external, name)


def data_volumes(nodes=None):
    """Los pendrives primero."""
    return sorted(fat_volumes(lsblk() if nodes is None else nodes), key=lambda item: not item["external"])


def is_connected(uuid):
    return (BY_UUID / uuid.upper()).exists()


@contextmanager
def locked():
    RUN.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (RUN / "volumen.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


@contextmanager
def opened(uuid, *, readonly=False):
    """Monta el volumen en una carpeta privada y lo desmonta al terminar.

    Si ya está montado en otro sitio, ese montaje sigue como estaba.
    """
    if not FAT_UUID.fullmatch(uuid):
        raise ValueError("El identificador de la unidad no es válido.")
    if not is_connected(uuid):
        raise ValueError("No se encuentra la unidad del selector. Si usas un pendrive, conéctalo y vuelve a intentarlo.")
    RUN.mkdir(mode=0o700, parents=True, exist_ok=True)
    point = Path(tempfile.mkdtemp(prefix="volumen-", dir=RUN))
    options = "nosuid,nodev,noexec,umask=0077"
    device = BY_UUID / uuid.upper()
    try:
        if uuid.upper() not in {item["uuid"] for item in data_volumes()}:
            raise ValueError("La unidad no es una partición FAT de datos. No se ha tocado.")
        try:
            command("mount", "-t", "vfat", "-o", f"{'ro' if readonly else 'rw'},{options}", device, point)
        except OSError:
            # Un volumen que ya está montado en escritura no admite otro montaje de solo lectura.
            if not readonly:
                raise
            command("mount", "-t", "vfat", "-o", f"rw,{options}", device, point)
        try:
            if not readonly and os.statvfs(point).f_flag & os.ST_RDONLY:
                raise ValueError("La unidad está protegida contra escritura.")
            yield point
        finally:
            if not readonly:
                os.sync()
            command("umount", point)
    finally:
        point.rmdir()


@contextmanager
def choice_folder(uuid, *, create=False, readonly=False):
    with locked(), opened(uuid, readonly=readonly) as root:
        folder = root / FOLDER_NAME
        if create:
            folder.mkdir(exist_ok=True)
        elif not folder.is_dir():
            raise ValueError("La unidad ya no contiene los datos del selector. Abre Ajustes y vuelve a activarlo.")
        yield folder
