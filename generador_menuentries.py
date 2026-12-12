"""Extrae las opciones del menú generado por GRUB, incluidas las anidadas."""

import os
import re
import shlex
from pathlib import Path
from tempfile import NamedTemporaryFile


GRUB_CONFIGS = (Path("/boot/grub/grub.cfg"), Path("/boot/grub2/grub.cfg"))
DECLARATION = re.compile(r"^(menuentry|submenu)\s+")
BLS_CALL = re.compile(r"^[ \t]*blscfg(?:[ \t;]|$)", re.MULTILINE)
BLS_MACHINE = re.compile(r"^([a-f0-9]{32})-", re.IGNORECASE)
VERSION_PARTS = re.compile(r"(\d+)")


def read_header(line):
    kind, title, *options = shlex.split(line, comments=True)
    if "{" not in options:
        raise ValueError(f"No se encontró el inicio del bloque de {title!r}.")
    end = options.index("{")
    entry_id = title
    for index, option in enumerate(options[:end]):
        if option in {"--id", "$menuentry_id_option", "${menuentry_id_option}"}:
            if index + 1 < end:
                entry_id = options[index + 1]
            break
        if option.startswith("--id="):
            entry_id = option.removeprefix("--id=")
            break
    return kind, title, entry_id, options[:end], options[-1] == "}"


def classify(title, entry_id, options):
    description = f"{title} {entry_id} {' '.join(options)}".casefold()
    for clues, label in (
        (("uefi-firmware", "fwupd"), "UEFI"),
        (("memtest", "memory test"), "Memtest"),
        (("windows",), "Windows"),
        (("gnulinux", "gnu-linux", "--class linux", "kubuntu", "ubuntu", "debian", "fedora", "arch linux", "opensuse", "gentoo", "alpine linux"), "Linux"),
    ):
        if any(clue in description for clue in clues):
            return label
    return "Otro"


def read_menu(config, bls=()):
    primary = []
    advanced = []
    submenus = []
    entry_indent = None
    bls_added = False
    for raw_line in config.splitlines():
        expanded = raw_line.expandtabs()
        line = expanded.lstrip()
        indent = len(expanded) - len(line)
        closing = line.startswith("}")
        if entry_indent is not None:
            if closing and indent <= entry_indent:
                entry_indent = None
            continue
        if closing and submenus and indent <= submenus[-1][0]:
            submenus.pop()
            continue
        if not submenus and not bls_added and BLS_CALL.match(line):
            primary.extend(bls)
            bls_added = True
            continue
        if not DECLARATION.match(line):
            continue
        kind, title, entry_id, options, inline = read_header(line)
        if kind == "submenu":
            if not inline:
                submenus.append((indent, entry_id))
            continue
        if not inline:
            entry_indent = indent
        path = [parent_id for _, parent_id in submenus] + [entry_id]
        if any(not part or ">" in part for part in path):
            continue
        target = advanced if submenus else primary
        os_name = classify(title, entry_id, options)
        target.append(f"id={'>'.join(path)}\ntitle={title}\nos={os_name}\n")
    if entry_indent is not None or submenus:
        raise ValueError("Hay bloques de GRUB sin cerrar.")
    return primary + advanced


def grub_config_path():
    paths = {path.resolve(): path for path in GRUB_CONFIGS if path.is_file()}
    if len(paths) != 1:
        raise ValueError("No se encontró la configuración de GRUB 2. Instala el selector en el Linux cuyo menú de GRUB aparece al encender.")
    return next(iter(paths.values()))


def default_bls_dir(config_path):
    boot = config_path.parent.parent
    env = config_path.with_name("grubenv")
    if env.is_file():
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("blsdir=") and line[7:]:
                return boot / line[7:].lstrip("/")
    return boot / "loader" / "entries"


def read_bls(path):
    entries = []

    def version_key(file):
        return tuple(int(part) if i % 2 else part for i, part in enumerate(VERSION_PARTS.split(file.stem)))

    for file in sorted(path.glob("*.conf"), key=version_key, reverse=True):
        fields = {}
        for line in file.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split(maxsplit=1)
            if len(parts) == 2 and parts[0] in {"title", "version", "linux"}:
                fields[parts[0]] = parts[1]
        if not fields.get("linux") or ">" in file.stem:
            continue
        title = fields.get("title") or file.stem
        version = fields.get("version", "")
        mode = "recovery" if "-rescue-" in file.stem or version.startswith("0-rescue") else "normal"
        machine = BLS_MACHINE.match(file.stem)
        metadata = ""
        if machine:
            label = title.split(" (", 1)[0]
            metadata = f"group=bls:{machine[1].lower()}\ngroup_label={label}\n"
        entries.append(f"id={file.stem}\ntitle={title}\n{metadata}kernel={version}\nmode={mode}\nos=Linux\n")
    if not entries:
        raise ValueError(f"GRUB usa blscfg, pero no se encontraron entradas Linux en {path}.")
    return entries


def atomic_write(path, content):
    temporary = NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8")
    staging = Path(temporary.name)
    try:
        with temporary:
            temporary.write(content)
        staging.chmod(0o644)
        os.replace(staging, path)
    finally:
        staging.unlink(missing_ok=True)


def update_menu(config_path, menu_path, bls_dir=None):
    config = config_path.read_text(encoding="utf-8")
    bls = read_bls(bls_dir or default_bls_dir(config_path)) if BLS_CALL.search(config) else ()
    entries = read_menu(config, bls)
    if not entries:
        raise ValueError(f"No hay entradas de arranque en {config_path}.")
    # Escribir primero al lado del destino conserva la lista anterior si algo falla.
    atomic_write(menu_path, "# Entradas generadas a partir de GRUB\n\n" + "\n".join(entries))
    return len(entries)


def integration_script(uuid):
    if not re.fullmatch(r"[a-f0-9]{4}-[a-f0-9]{4}", uuid, flags=re.IGNORECASE):
        raise ValueError("El UUID debe ser el de una partición FAT32.")
    script = """#!/bin/sh
cat <<'EOF'
# Selector GRUB: conserva los arranques puntuales solicitados por GRUB.
insmod part_gpt
insmod part_msdos
insmod fat
if [ "$boot_once" != true ]; then
    if search --no-floppy --fs-uuid --set=selector_grub_volume @UUID@; then
        if [ -f ($selector_grub_volume)/selector-grub/selector-grub.env ]; then
            set selector_entry=
            if load_env -f ($selector_grub_volume)/selector-grub/selector-grub.env selector_entry; then
                if [ -n "$selector_entry" ]; then
                    set default="$selector_entry"
                fi
            fi
        fi
    fi
fi
EOF
"""
    return script.replace("@UUID@", uuid.upper())
