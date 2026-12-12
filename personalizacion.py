"""Preferencias locales del selector. El editor solo escribe su archivo JSON."""

import base64
import json
from copy import deepcopy
from dataclasses import dataclass
from html import escape
from pathlib import Path

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QSaveFile, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap, QTextOption
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTextBrowser, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from apariencia import foreground_icon, save_button
from localizacion import tr
from preferencias_app import preferences_dir
from marco import window_shell


ICONS = Path(__file__).resolve().parent / "iconos"
SECTION_ROLE = Qt.ItemDataRole.UserRole + 1


def config_path():
    return preferences_dir() / "entradas.json"


@dataclass(frozen=True)
class EditableEntry:
    key: str
    title: str
    grub_title: str
    icon: QIcon
    children: tuple = ()
    details: tuple = ()


def custom_icon(data, default):
    if isinstance(data, str):
        image = QPixmap()
        if image.loadFromData(QByteArray.fromBase64(data.encode("utf-8")), "PNG"):
            return QIcon(image)
    return default


class Preferences:
    def __init__(self, path):
        self.path = path
        self.entries = {}
        self.order = {}
        self.load_error = None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (ValueError, OSError) as error:
            self.load_error = error
            return
        if not isinstance(data, dict):
            self.load_error = ValueError(tr("preferences_object"))
            return
        if isinstance(data.get("entries"), dict):
            self.entries = {key: value for key, value in data["entries"].items() if isinstance(value, dict)}
        if isinstance(data.get("order"), dict):
            self.order = {
                key: list(dict.fromkeys(value)) for key, value in data["order"].items()
                if isinstance(value, list) and all(isinstance(item, str) for item in value)
            }

    def title(self, key, default):
        value = self.entries.get(key, {}).get("title")
        return value.strip() if isinstance(value, str) and value.strip() else default

    def icon(self, key, default):
        return custom_icon(self.entries.get(key, {}).get("icon"), default)

    def section(self, key, default):
        value = self.entries.get(key, {}).get("section")
        return value if value in ("main", "secondary") else default

    def ordered(self, scope, items, key):
        positions = {entry: index for index, entry in enumerate(self.order.get(scope, ()))}
        return sorted(items, key=lambda item: positions.get(key(item), len(positions)))

    def set_order(self, scope, keys):
        # Las entradas ausentes retienen su posición para cuando vuelvan a aparecer.
        remaining = iter(keys)
        visible = set(keys)
        previous = self.order.get(scope, ())
        self.order[scope] = [next(remaining) if key in visible else key for key in previous]
        self.order[scope].extend(remaining)

    def write(self):
        if self.load_error:
            raise OSError(f"{tr('preferences_read_failed')}\n{self.path}\n{self.load_error}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps({"entries": self.entries, "order": self.order}, ensure_ascii=False, indent=2)
        output = QSaveFile(str(self.path))
        encoded = (data + "\n").encode("utf-8")
        if not output.open(QIODevice.OpenModeFlag.WriteOnly):
            raise OSError(output.errorString())
        if output.write(encoded) != len(encoded):
            output.cancelWriting()
            raise OSError(output.errorString())
        if not output.commit():
            raise OSError(output.errorString())


class EntryDetails(QDialog):
    def __init__(self, parent, entry, settings):
        super().__init__(parent)
        self.entry = entry
        self.icon_data = settings.get("icon")
        self.setWindowTitle(tr("edit_entry"))
        self.setMinimumWidth(340)

        self.title = QLineEdit()
        self.title.setAccessibleName(tr("title"))
        self.title.setPlaceholderText(entry.title)
        title = settings.get("title")
        self.title.setText(title if isinstance(title, str) else "")
        self.preview = QLabel()
        self.preview.setAccessibleName(tr("entry_icon"))
        self.update_preview()
        button_height = 34
        icon = QPushButton(tr("change_icon"))
        icon.setFixedHeight(button_height)
        icon.clicked.connect(self.choose_icon)
        restore = QPushButton(tr("restore"))
        restore.setFixedHeight(button_height)
        restore.clicked.connect(self.restore)
        row = QHBoxLayout()
        row.addWidget(self.preview)
        row.addWidget(icon)
        row.addWidget(restore)
        row.addStretch()
        accept = QPushButton(foreground_icon(ICONS / "aceptar.svg", "accent_text"), "")
        accept.setProperty("role", "primary")
        accept.setProperty("iconOnly", True)
        accept.setAccessibleName(tr("ok"))
        accept.setToolTip(tr("ok"))
        accept.setIconSize(QSize(21, 21))
        accept.setFixedSize(button_height, button_height)
        accept.setDefault(True)
        accept.clicked.connect(self.accept)
        row.addWidget(accept)

        shell = window_shell(self)
        layout = QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)
        layout.addWidget(self.title)
        layout.addLayout(row)
        shell.addLayout(layout)
        self.title.setFocus()
        self.title.selectAll()

    def values(self):
        values = {}
        if title := self.title.text().strip():
            values["title"] = title
        if isinstance(self.icon_data, str):
            values["icon"] = self.icon_data
        return values

    def update_preview(self):
        self.preview.setPixmap(custom_icon(self.icon_data, self.entry.icon).pixmap(28))

    def choose_icon(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("choose_icon"), "", f"{tr('images')} (*.png *.svg *.webp *.jpg *.jpeg *.ico *.xpm)")
        if not path:
            return
        pixmap = QIcon(path).pixmap(QSize(128, 128))
        if pixmap.isNull():
            QMessageBox.warning(self, self.windowTitle(), tr("image_failed"))
            return
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not pixmap.save(buffer, "PNG"):
            QMessageBox.warning(self, self.windowTitle(), tr("icon_failed"))
            return
        self.icon_data = base64.b64encode(buffer.data()).decode("ascii")
        self.update_preview()

    def restore(self):
        self.title.clear()
        self.icon_data = None
        self.update_preview()


class EntryInfo(QDialog):
    def __init__(self, parent, entry, preferences):
        super().__init__(parent)
        self.setWindowTitle(tr("entry_info"))
        self.resize(480, 460)

        fields = [
            (tr("display_title"), preferences.title(entry.key, entry.title)),
            (tr("original_title"), entry.grub_title),
            *entry.details,
            (tr("icon"), tr("default") if preferences.icon(entry.key, QIcon()).isNull() else tr("custom")),
        ]
        content = [
            f'<p><strong>{escape(label)}</strong><br>{escape(value)}</p>'
            for label, value in fields
        ]
        if entry.children:
            children = preferences.ordered(entry.key, entry.children, lambda child: child.key)
            items = "".join(f"<li>{escape(preferences.title(child.key, child.title))}</li>" for child in children)
            caption = escape(tr("variants", len(children)))
            content.append(f'<p><strong>{caption}</strong></p><ul>{items}</ul>')

        info = QTextBrowser()
        info.setAccessibleName(tr("entry_info"))
        info.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        info.setHtml("".join(content))
        shell = window_shell(self)
        layout = QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(info)
        shell.addLayout(layout)


class EntryEditor(QWidget):
    saved = pyqtSignal(object)

    def __init__(self, preferences, sections, selected_key, *, preview=False):
        super().__init__()
        self.preferences = deepcopy(preferences)
        self.preview = preview
        self.setMinimumHeight(345)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        header = self.tree.header()
        header.setStretchLastSection(True)
        header.setMinimumSectionSize(217)
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tree.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.tree.setIndentation(17)
        self.tree.setAccessibleName(tr("boot_entries"))
        self.items = {}
        self.parents = []
        self.headers = {}
        for scope, label, entries in sections:
            section = QTreeWidgetItem(self.tree, [label])
            section.setFlags(section.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            section.setData(0, SECTION_ROLE, scope)
            self.headers[scope] = section
            self.add_entries(section, scope, entries)
            section.setExpanded(True)
            section.setHidden(not entries)

        self.up = self.arrow_button(tr("move_up"), "subir.svg", -1)
        self.down = self.arrow_button(tr("move_down"), "bajar.svg", 1)
        self.edit_button = QPushButton(foreground_icon(ICONS / "lapiz.svg"), tr("edit_entry"))
        self.edit_button.setIconSize(QSize(16, 16))
        self.edit_button.clicked.connect(self.edit_entry)
        self.more_button = QPushButton(foreground_icon(ICONS / "informacion.svg"), tr("info"))
        self.more_button.setIconSize(QSize(16, 16))
        self.more_button.clicked.connect(self.show_entry_info)
        self.section_button = QPushButton(tr("change_section"), self)
        self.section_button.setMinimumWidth(self.section_button.sizeHint().width())
        self.section_button.clicked.connect(self.change_section)
        save = save_button()
        save.setObjectName("editorSave")
        save.clicked.connect(self.save)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)
        layout.addWidget(self.tree)
        footer = QHBoxLayout()
        footer.addWidget(self.up)
        footer.addWidget(self.down)
        footer.addWidget(self.edit_button)
        footer.addWidget(self.more_button)
        footer.addWidget(self.section_button)
        footer.addStretch()
        footer.addWidget(save)
        layout.addLayout(footer)
        self.tree.currentItemChanged.connect(self.sync_buttons)
        self.tree.setCurrentItem(self.items[selected_key][0] if selected_key in self.items else next(iter(self.items.values()))[0])

    def arrow_button(self, name, filename, direction):
        button = QPushButton()
        button.setObjectName("reorder")
        button.setAccessibleName(name)
        button.setToolTip(name)
        button.setIcon(foreground_icon(ICONS / filename))
        button.setIconSize(QSize(23, 23))
        button.setFixedSize(34, 34)
        button.clicked.connect(lambda: self.move(direction))
        return button

    def add_entries(self, parent, scope, entries):
        self.parents.append((parent, scope))
        for entry in self.preferences.ordered(scope, entries, key=lambda item: item.key):
            item = QTreeWidgetItem(parent)
            item.setData(0, Qt.ItemDataRole.UserRole, entry.key)
            item.setText(1, entry.grub_title)
            item.setToolTip(1, entry.grub_title)
            self.items[entry.key] = (item, entry)
            self.update_item(item, entry)
            if entry.children:
                self.add_entries(item, entry.key, entry.children)

    def current_entry(self):
        item = self.tree.currentItem()
        return self.items.get(item.data(0, Qt.ItemDataRole.UserRole)) if item else None

    def update_item(self, item, entry):
        title = self.preferences.title(entry.key, entry.title)
        item.setText(0, title)
        item.setToolTip(0, title)
        item.setIcon(0, self.preferences.icon(entry.key, entry.icon))

    def sync_buttons(self):
        current = self.current_entry()
        self.edit_button.setEnabled(current is not None)
        self.more_button.setEnabled(current is not None)
        self.section_button.setEnabled(False)
        self.section_button.setText(tr("change_section"))
        self.up.setEnabled(False)
        self.down.setEnabled(False)
        if current:
            item, _ = current
            parent = item.parent()
            position = parent.indexOfChild(item)
            self.up.setEnabled(position > 0)
            self.down.setEnabled(position + 1 < parent.childCount())
            scope = parent.data(0, SECTION_ROLE)
            if scope in ("main", "secondary") and len(self.headers) == 2:
                self.section_button.setEnabled(True)
                self.section_button.setText(tr("make_secondary") if scope == "main" else tr("make_primary"))

    def edit_entry(self):
        item, entry = self.current_entry()
        dialog = EntryDetails(self, entry, self.preferences.entries.get(entry.key, {}))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            values = self.preferences.entries.get(entry.key, {}).copy()
            values.pop("title", None)
            values.pop("icon", None)
            values.update(dialog.values())
            if values:
                self.preferences.entries[entry.key] = values
            else:
                self.preferences.entries.pop(entry.key, None)
            self.update_item(item, entry)
        dialog.deleteLater()

    def show_entry_info(self):
        _, entry = self.current_entry()
        dialog = EntryInfo(self, entry, self.preferences)
        dialog.exec()
        dialog.deleteLater()

    def change_section(self):
        item, entry = self.current_entry()
        parent = item.parent()
        scope = parent.data(0, SECTION_ROLE)
        target = "secondary" if scope == "main" else "main"
        destination = self.headers[target]
        expanded = item.isExpanded()
        destination.addChild(parent.takeChild(parent.indexOfChild(item)))
        destination.setHidden(False)
        destination.setExpanded(True)
        item.setExpanded(expanded)
        parent.setHidden(parent.childCount() == 0)

        self.preferences.entries.setdefault(entry.key, {})["section"] = target
        if entry.key in self.preferences.order.get(scope, ()):
            self.preferences.order[scope].remove(entry.key)
        self.tree.setCurrentItem(item)
        self.sync_buttons()

    def move(self, direction):
        item, _ = self.current_entry()
        parent = item.parent()
        source = parent.indexOfChild(item)
        target = source + direction
        if 0 <= target < parent.childCount():
            expanded = item.isExpanded()
            parent.insertChild(target, parent.takeChild(source))
            item.setExpanded(expanded)
            self.tree.setCurrentItem(item)
            self.sync_buttons()

    def save(self):
        for parent, scope in self.parents:
            keys = [parent.child(index).data(0, Qt.ItemDataRole.UserRole) for index in range(parent.childCount())]
            self.preferences.set_order(scope, keys)
        try:
            if not self.preview:
                self.preferences.write()
        except OSError as error:
            QMessageBox.critical(self, tr("edit_entries"), f"{tr('preferences_save_failed')}\n\n{error}")
            return
        self.saved.emit(deepcopy(self.preferences))
