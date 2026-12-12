#!/usr/bin/python3
"""Selector gráfico para el archivo de arranque que lee GRUB."""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, replace
from math import isqrt
from pathlib import Path

from PyQt6.QtCore import QEvent, QLineF, QPoint, QProcess, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QHBoxLayout,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ajustes import SettingsDialog, is_active
from compartido import reboot_command
from datos import FolderStore, HelperStore
from marco import window_shell
from personalizacion import EditableEntry, EntryEditor, Preferences, config_path


ICONS = Path(__file__).resolve().parent / "iconos"
APP_TITLE = "Selector de arranque GRUB"
PRIMARY_WIDTH = 152
PRIMARY_HEIGHT = 128
PRIMARY_MARGIN = 8
SAVE_SIZE = 44
SECONDARY_HEIGHT = 32
SCROLL_SIZE = 8
ARROW_KEYS = {
    Qt.Key.Key_Left: (-1, 0),
    Qt.Key.Key_Right: (1, 0),
    Qt.Key.Key_Up: (0, -1),
    Qt.Key.Key_Down: (0, 1),
}
LINUX_SYSTEM = re.compile(r"((?:osprober-)?gnulinux)-(simple|advanced)-(.+)")
LINUX_KERNEL = re.compile(r"((?:osprober-)?gnulinux)-(.+)-(advanced|recovery)-(.+)")
STYLE = """
/* Fondo de la decoración activa de YaruKdeDark3. */
QDialog { background: #312f2f; color: #eef4ff; }
QScrollArea#entries, QWidget#tiles { background: transparent; border: none; }
QToolButton, QPushButton#compact {
    font-size: 15px; font-weight: 600; color: #e2eaf7;
    background: #1c273a; border: 1px solid #38465b;
    border-radius: 15px;
}
QPushButton#compact { font-size: 12px; border-radius: 8px; padding: 0 6px; }
QToolButton:hover, QPushButton#compact:hover { background: #263550; }
QToolButton:focus:!checked, QPushButton#compact:focus:!checked { border: 2px solid #9badc5; }
QToolButton:checked, QPushButton#compact:checked {
    background: #203956; color: #ffffff; border: 2px solid #7ac8ff;
}
QScrollBar:horizontal {
    background: #242222; height: 8px; border: none; border-radius: 4px;
}
QScrollBar:vertical {
    background: #242222; width: 8px; border: none; border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #777172; min-width: 28px; border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #777172; min-height: 28px; border-radius: 4px;
}
QScrollBar::handle:hover { background: #a29a9b; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QMenu {
    background: #1c273a; color: #eef4ff; border: 1px solid #53627a;
    border-radius: 8px; padding: 5px;
}
QMenu::item { padding: 8px 20px 8px 27px; border-radius: 4px; }
QMenu::item:selected { background: #355575; color: #ffffff; }
QPushButton#save, QPushButton#restart {
    border: 2px solid transparent; border-radius: 22px; padding: 0 6px;
    font-size: 12px; font-weight: 600;
}
QPushButton#save { background: #8ad3ff; color: #101b2b; }
QPushButton#save:hover { background: #b1e2ff; }
QPushButton#save:pressed { background: #65b8ed; }
QPushButton#restart { background: #a4303f; color: #ffffff; }
QPushButton#restart:hover { background: #b43b4b; }
QPushButton#restart:pressed { background: #872634; }
QPushButton#save:focus, QPushButton#restart:focus { border-color: #f4f7ff; }
"""


@dataclass(frozen=True)
class Entry:
    id: str
    title: str
    os: str
    selection_id: str = ""
    group: str = ""
    group_label: str = ""
    kernel: str = ""
    mode: str = ""

    @property
    def leaf_id(self):
        return self.id.rsplit(">", 1)[-1]

    @property
    def target(self):
        return self.selection_id or self.id

    @property
    def group_key(self):
        path = self.id.split(">")
        if self.group:
            return ("explicit", *path[:-1], self.group)
        for index, part in enumerate(path):
            system = LINUX_SYSTEM.fullmatch(part)
            if system:
                family, _, device = system.groups()
                return ("linux", *path[:index], family, device)
        kernel = LINUX_KERNEL.fullmatch(self.leaf_id)
        if kernel:
            family, _, _, device = kernel.groups()
            return ("linux", *path[:-1], family, device)
        if self.os.casefold() == "memtest" and self.leaf_id.casefold().startswith("memtest"):
            return ("memtest", *path[:-1])
        return ("entry", self.id, self.title)

    @property
    def icon_name(self):
        title = self.title.casefold()
        for distribution in ("kubuntu", "ubuntu", "debian", "fedora", "archlinux"):
            if distribution in title.replace("arch linux", "archlinux"):
                return distribution
        return {
            "windows": "windows",
            "linux": "linux",
            "memtest": "memoria",
            "uefi": "firmware",
        }.get(self.os.casefold(), "equipo")

    @property
    def label(self):
        if self.group_label:
            return self.group_label
        if self.title.startswith("Windows Boot Manager"):
            return "Windows"
        if self.title.split(", with Linux ", 1)[0] == "Kubuntu GNU/Linux":
            return "Kubuntu"
        if self.os == "UEFI":
            return "UEFI" if self.leaf_id == "uefi-firmware" else self.title
        if self.os == "Memtest":
            return "Memtest"
        return self.title.split(", with Linux ", 1)[0]

    @property
    def variant_label(self):
        if self.kernel:
            suffix = " · Recuperación" if self.mode == "recovery" else ""
            return f"Linux {self.kernel}{suffix}"
        system = LINUX_SYSTEM.fullmatch(self.leaf_id)
        if system and system[2] == "simple":
            return "Arranque normal"
        kernel = LINUX_KERNEL.fullmatch(self.leaf_id)
        if kernel:
            _, version, mode, _ = kernel.groups()
            if mode == "recovery":
                return f"Linux {version} · Recuperación"
            return f"Linux {version}"
        if self.os == "Memtest" and self.title.startswith("Memory test (") and self.title.endswith(")"):
            variant = self.title.removeprefix("Memory test (")[:-1]
            return variant.replace("serial console", "consola serie")
        return self.title

    @property
    def details(self):
        fields = [("Tipo", self.os), ("Identificador en GRUB", self.leaf_id)]
        if self.id != self.leaf_id:
            fields.append(("Ruta completa en GRUB", self.id))
        if self.target != self.id:
            fields.append(("Valor que se guarda", self.target))
        kernel = LINUX_KERNEL.fullmatch(self.leaf_id)
        if self.kernel:
            fields.extend((("Kernel", self.kernel), ("Modo", "Recuperación" if self.mode == "recovery" else "Normal")))
        elif kernel:
            _, version, mode, _ = kernel.groups()
            fields.extend((("Kernel", version), ("Modo", "Recuperación" if mode == "recovery" else "Normal")))
        return tuple(fields)


def group_entries(entries):
    unique = list(dict.fromkeys(entries))
    counts = Counter(entry.id for entry in unique)
    groups = {}
    for entry in unique:
        if counts[entry.id] > 1:
            # GRUB reutiliza IDs como memtest86+ para varios binarios. El título distingue cada variante.
            path = entry.id.split(">")
            path[-1] = entry.title
            entry = replace(entry, selection_id=">".join(path))
        group = groups.setdefault(entry.group_key, [])
        system = LINUX_SYSTEM.fullmatch(entry.leaf_id)
        if system and system[2] == "simple":
            group.insert(0, entry)
        else:
            group.append(entry)
    return list(groups.values())


def read_entries(text):
    entries = []
    fields = {}
    for line in text.splitlines():
        key, _, value = line.partition("=")
        if key == "id":
            fields = {"id": value}
        elif key in {"title", "os", "group", "group_label", "kernel", "mode"} and fields:
            fields[key] = value
            if {"id", "title", "os"} <= fields.keys():
                if all(part.strip() for part in fields["id"].split(">")):
                    fields["title"] = fields["title"] or fields["os"] or fields["id"]
                    entries.append(Entry(**fields))
                fields = {}
    if not entries:
        raise ValueError("La lista de sistemas está vacía. Abre Ajustes y vuelve a activar el selector.")
    return entries


def check_icon():
    pixmap = QPixmap(48, 48)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#101b2b"))
    pen.setWidthF(2.5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawLines(QLineF(5.5, 12, 10, 16.5), QLineF(10, 16.5, 18.5, 7.5))
    painter.end()
    return QIcon(pixmap)


def group_id(group):
    entry = group[0]
    key = entry.group_key
    if key[0] == "entry":
        key = ("entry", entry.target)
    return json.dumps(key, ensure_ascii=False)


def variant_id(group_key, entry):
    return json.dumps(("variant", group_key, entry.target), ensure_ascii=False)


def entry_icon(entry):
    icon = QIcon(str(ICONS / f"{entry.icon_name}.svg"))
    if entry.icon_name == "windows":
        windows_png = QPixmap(str(ICONS / "windows.png"))
        if not windows_png.isNull():
            icon = QIcon(windows_png)
    return QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon) if icon.isNull() else icon


class BootSelector(QDialog):
    def __init__(self, entries, current="", store=None, preferences_path=None, *, preview=False):
        super().__init__()
        self.groups = group_entries(entries)
        self.group_ids = [group_id(group) for group in self.groups]
        self.preferences = Preferences(preferences_path if preferences_path is not None else config_path())
        self.chosen = [0] * len(self.groups)
        self.store = store
        self.wants_settings = False
        self.preview = preview
        self.setWindowTitle(f"Vista previa · {APP_TITLE}" if preview else APP_TITLE)
        self.setAccessibleName(APP_TITLE)
        self.setWindowIcon(QIcon.fromTheme("system-reboot", QIcon(str(ICONS / "selector.svg"))))
        self.setStyleSheet(STYLE)

        self.shell = window_shell(
            self, edit=None if preview else self.edit_entries,
            settings=self.open_settings if isinstance(store, HelperStore) else None,
        )
        self.body = None
        self.variant_menu = QMenu(self)
        self.variant_menu.triggered.connect(self.choose_variant)
        self.reboot_process = QProcess(self)
        self.reboot_program, reboot_arguments = reboot_command()
        if self.reboot_program:
            self.reboot_process.setProgram(self.reboot_program)
            self.reboot_process.setArguments(reboot_arguments)
        self.reboot_process.finished.connect(self.reboot_finished)
        self.reboot_process.errorOccurred.connect(self.reboot_error)
        self.tiles = QButtonGroup(self)
        self.tiles.idClicked.connect(self.show_variants)

        selected_group, selected_variant = next(
            (
                (row, index)
                for row, group in enumerate(self.groups)
                for index, entry in enumerate(group)
                if current in (entry.target, entry.id)
            ),
            (0, 0),
        )
        self.chosen[selected_group] = selected_variant
        self.rebuild_tiles(selected_group)

    def sections(self):
        main, secondary = [], []
        for index, group in enumerate(self.groups):
            default = "secondary" if group[0].os.casefold() in {"memtest", "uefi"} else "main"
            section = self.preferences.section(self.group_ids[index], default)
            (secondary if section == "secondary" else main).append(index)
        secondary.sort(key=lambda index: self.groups[index][0].os.casefold() == "uefi")
        return main, secondary

    def rebuild_tiles(self, selected_group):
        if self.body is not None:
            for tile in self.tiles.buttons():
                self.tiles.removeButton(tile)
            self.shell.removeWidget(self.body)
            self.body.hide()
            self.body.deleteLater()
        self.body = QWidget(self)
        self.shell.addWidget(self.body)
        layout = QVBoxLayout(self.body)
        layout.setSpacing(6)
        self.entry_rows = []

        main, secondary = self.sections()
        main = self.preferences.ordered("main", main, self.group_ids.__getitem__)
        compact = self.preferences.ordered("secondary", secondary, self.group_ids.__getitem__)
        layout.setContentsMargins(20, 14 if compact else 6, 20, 14)
        primary = self.build_primary_grid(main, bool(compact)) if main else None
        save = self.make_action("save", "Guardar", check_icon())
        save.setDefault(True)
        save.clicked.connect(lambda: self.save())
        restart = self.make_action("restart", "Guardar y reiniciar", QIcon(str(ICONS / "selector.svg")))
        restart.clicked.connect(lambda: self.save(reboot=True))

        footer = QHBoxLayout()
        footer.setSpacing(2 * PRIMARY_MARGIN)
        footer.addStretch()
        footer.addWidget(save)
        footer.addWidget(restart)
        footer.addStretch()
        content_width = max(220, primary.width() if primary else 0, footer.sizeHint().width())
        self.setFixedWidth(content_width + 40)
        if compact:
            layout.addWidget(self.build_secondary_row(compact, content_width), alignment=Qt.AlignmentFlag.AlignLeft)
        if primary:
            layout.addWidget(primary, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addLayout(footer)
        selected = self.tiles.button(selected_group)
        selected.setChecked(True)
        selected.setFocus()
        self.ensure_tile_visible(selected)

    def make_action(self, name, title, icon):
        button = QPushButton(icon, title, self.body)
        button.setObjectName(name)
        button.setIconSize(QSize(18, 18))
        button.setFixedSize(PRIMARY_WIDTH, SAVE_SIZE)
        button.setAutoDefault(False)
        return button

    def edit_entries(self):
        groups = []
        for key, group in zip(self.group_ids, self.groups):
            icon = entry_icon(group[0])
            variants = tuple(
                EditableEntry(variant_id(key, entry), entry.variant_label, entry.title, icon, details=entry.details)
                for entry in group
            ) if len(group) > 1 else ()
            entry = group[0]
            groups.append(EditableEntry(key, entry.label, entry.title, icon, variants, entry.details))
        main, secondary = self.sections()
        active = self.tiles.checkedId()
        editor = EntryEditor(
            self, self.preferences,
            [("main", "Principales", [groups[index] for index in main]),
             ("secondary", "Secundarias", [groups[index] for index in secondary])],
            self.group_ids[active],
        )
        if editor.exec() == QDialog.DialogCode.Accepted:
            self.preferences = editor.preferences
            self.rebuild_tiles(active)
        editor.deleteLater()

    def showEvent(self, event):
        super().showEvent(event)
        self.ensure_tile_visible(self.tiles.checkedButton())

    def build_primary_grid(self, indices, has_secondary):
        container = QWidget(self)
        grid = QVBoxLayout(container)
        grid.setContentsMargins(PRIMARY_MARGIN, PRIMARY_MARGIN, PRIMARY_MARGIN, PRIMARY_MARGIN)
        grid.setSpacing(2 * PRIMARY_MARGIN)

        rows = isqrt(len(indices))
        columns, remainder = divmod(len(indices), rows)
        ordered = iter(indices)
        for index in range(rows):
            row = QHBoxLayout()
            row.setSpacing(2 * PRIMARY_MARGIN)
            row.addStretch()
            for _ in range(columns + (index < remainder)):
                row.addWidget(self.make_tile(container, next(ordered), compact=False))
            row.addStretch()
            grid.addLayout(row)
        container.setFixedSize(grid.sizeHint())

        screen = self.screen().availableGeometry()
        max_width = max(220, screen.width() - 40)
        reserved_height = 110 + (SECONDARY_HEIGHT + SCROLL_SIZE + 6 if has_secondary else 0)
        max_height = max(PRIMARY_HEIGHT + 2 * PRIMARY_MARGIN, screen.height() - reserved_height)
        width, height = container.width(), container.height()
        horizontal = width > max_width
        vertical = height + (SCROLL_SIZE if horizontal else 0) > max_height
        horizontal = width + (SCROLL_SIZE if vertical else 0) > max_width

        scroll = self.make_scroll_area(container, "Opciones de arranque")
        scroll.setFixedSize(
            min(max_width, width + (SCROLL_SIZE if vertical else 0)),
            min(max_height, height + (SCROLL_SIZE if horizontal else 0)),
        )
        return scroll

    def build_secondary_row(self, indices, max_width):
        container = QWidget(self)
        row = QHBoxLayout(container)
        row.setContentsMargins(PRIMARY_MARGIN, 0, PRIMARY_MARGIN, 0)
        row.setSpacing(PRIMARY_MARGIN)
        for index in indices:
            row.addWidget(self.make_tile(container, index, compact=True))
        container.setFixedSize(row.sizeHint())

        scroll = self.make_scroll_area(container, "Opciones secundarias")
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedSize(
            min(container.width(), max_width),
            container.height() + (SCROLL_SIZE if container.width() > max_width else 0),
        )
        return scroll

    def make_scroll_area(self, container, name):
        container.setObjectName("tiles")
        scroll = QScrollArea()
        scroll.setObjectName("entries")
        scroll.setAccessibleName(name)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setWidget(container)
        self.entry_rows.append(scroll)
        return scroll

    def make_tile(self, parent, index, *, compact):
        group = self.groups[index]
        entry = group[0]
        key = self.group_ids[index]
        icon = self.preferences.icon(key, entry_icon(entry))
        title = self.preferences.title(key, entry.label)

        if compact:
            tile = QPushButton(parent)
            tile.setObjectName("compact")
            tile.setAutoDefault(False)
            tile.setIconSize(QSize(20, 20))
        else:
            tile = QToolButton(parent)
            tile.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            tile.setIconSize(QSize(64, 64))
        tile.setCheckable(True)
        tile.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        tile.setIcon(icon)
        tile.ensurePolished()
        suffix = " ▾" if len(group) > 1 else ""
        font = tile.fontMetrics()
        available = PRIMARY_WIDTH - (48 if compact else 8) - font.horizontalAdvance(suffix)
        label = font.elidedText(title, Qt.TextElideMode.ElideRight, available)
        tile.setText(f"{label.replace('&', '&&')}{suffix}")
        if compact:
            tile.setFixedSize(min(PRIMARY_WIDTH, tile.sizeHint().width()), SECONDARY_HEIGHT)
        else:
            tile.setFixedSize(PRIMARY_WIDTH, PRIMARY_HEIGHT)
        tile.setAccessibleName(title)
        tile.installEventFilter(self)
        self.tiles.addButton(tile, index)
        return tile

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                watched.setChecked(True)
                self.save()
                return True
            if event.key() in ARROW_KEYS:
                self.move_selection(watched, *ARROW_KEYS[event.key()])
                return True
        return super().eventFilter(watched, event)

    def move_selection(self, origin, horizontal, vertical):
        center = origin.mapTo(self, origin.rect().center())
        candidates = []
        for tile in self.tiles.buttons():
            delta = tile.mapTo(self, tile.rect().center()) - center
            forward = horizontal * delta.x() + vertical * delta.y()
            across = abs(vertical * delta.x() + horizontal * delta.y())
            if forward > 0 and (not horizontal or across == 0):
                candidates.append(((across, forward), tile))
        if candidates:
            _, target = min(candidates, key=lambda candidate: candidate[0])
            target.setChecked(True)
            target.setFocus()
            self.ensure_tile_visible(target)

    def ensure_tile_visible(self, tile):
        for row in self.entry_rows:
            if row.widget().isAncestorOf(tile):
                row.ensureWidgetVisible(tile, 0, 0)
                break

    def show_variants(self, row):
        if len(self.groups[row]) < 2:
            return
        self.variant_menu.clear()
        key = self.group_ids[row]
        variants = self.preferences.ordered(key, enumerate(self.groups[row]), lambda item: variant_id(key, item[1]))
        for index, entry in variants:
            item_key = variant_id(key, entry)
            title = self.preferences.title(item_key, entry.variant_label)
            action = self.variant_menu.addAction(self.preferences.icon(item_key, QIcon()), title.replace("&", "&&"))
            action.setCheckable(True)
            action.setChecked(index == self.chosen[row])
            action.setData((row, index))
        tile = self.tiles.button(row)
        self.variant_menu.popup(tile.mapToGlobal(QPoint(0, tile.height())))

    def open_settings(self):
        self.wants_settings = True
        self.reject()

    def choose_variant(self, action):
        row, index = action.data()
        self.chosen[row] = index
        self.tiles.button(row).setChecked(True)

    def save(self, *, reboot=False):
        if self.preview:
            self.accept()
            return
        row = self.tiles.checkedId()
        if row < 0:
            return
        entry = self.groups[row][self.chosen[row]]
        try:
            self.store.save(entry.target)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, APP_TITLE, f"No se pudo guardar la selección.\n\n{error}")
            return
        if reboot:
            if not self.reboot_program:
                self.show_reboot_failure("No se encontró un comando de reinicio en este sistema.")
                return
            self.setEnabled(False)
            self.reboot_process.start()
        else:
            self.accept()

    def reboot_finished(self, code, status):
        self.setEnabled(True)
        if status == QProcess.ExitStatus.NormalExit and code == 0:
            self.accept()
            return
        reason = bytes(self.reboot_process.readAllStandardError()).decode(errors="replace").strip()
        self.show_reboot_failure(reason or self.reboot_process.errorString())

    def reboot_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.setEnabled(True)
            self.show_reboot_failure(self.reboot_process.errorString())

    def show_reboot_failure(self, reason):
        QMessageBox.warning(self, APP_TITLE, f"La selección se guardó, pero no se pudo reiniciar.\n\n{reason}")


def demo_entries():
    return [
        Entry("demo-kubuntu", "Kubuntu GNU/Linux", "Linux"),
        Entry("demo-windows", "Windows Boot Manager", "Windows"),
        Entry("memtest86+", "Memory test", "Memtest"),
        Entry("uefi-firmware", "UEFI Firmware Settings", "UEFI"),
        Entry("demo-fedora", "Fedora", "Linux"),
    ]


def ask_after_error(error, with_settings):
    """Devuelve «retry», «settings» o None."""
    box = QMessageBox(QMessageBox.Icon.Warning, APP_TITLE, str(error))
    retry = box.addButton("Reintentar", QMessageBox.ButtonRole.AcceptRole)
    settings = box.addButton("Ajustes", QMessageBox.ButtonRole.ActionRole) if with_settings else None
    box.addButton("Cerrar", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is retry:
        return "retry"
    return "settings" if settings is not None and box.clickedButton() is settings else None


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--carpeta", type=Path, metavar="RUTA", help="usa los datos de esta carpeta")
    parser.add_argument("--vista-previa", action="store_true", help="muestra una entrada ficticia sin guardar")
    options, qt_args = parser.parse_known_args()
    app = QApplication([sys.argv[0], *qt_args])
    app.setDesktopFileName("selector-grub")
    if options.vista_previa:
        BootSelector(demo_entries(), preview=True).exec()
        return 0
    show_settings = options.carpeta is None and not is_active()
    while True:
        if show_settings:
            SettingsDialog(STYLE).exec()
            if not is_active():
                return 0
            show_settings = False
        try:
            store = FolderStore(options.carpeta) if options.carpeta else HelperStore()
            menu, current = store.load()
            dialog = BootSelector(read_entries(menu), current, store)
        except (OSError, ValueError) as error:
            answer = ask_after_error(error, options.carpeta is None)
            if answer is None:
                return 1
            show_settings = answer == "settings"
            continue
        dialog.exec()
        if not dialog.wants_settings:
            return 0
        show_settings = True


if __name__ == "__main__":
    sys.exit(main())
