"""Ajustes del selector y configuración de la unidad de arranque."""

import json
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QEvent, QProcess, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QTabBar, QVBoxLayout, QWidget

import localizacion as locale
from almacen import data_volumes
from apariencia import AppearanceSettings
from datos import HELPERS, helper_error
from estilos import ComboBox
from localizacion import tr
from marco import window_shell


SETTINGS = Path("/etc/selector-grub/ajustes.json")


def active_uuid():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))["uuid"]
    except (OSError, ValueError, KeyError):
        return None


def is_active():
    return active_uuid() is not None


def volume_name(item):
    name = item["label"] or item["model"] or tr("unnamed")
    kind = tr("external_partition") if item["external"] else tr("local_partition")
    return f"{kind}: {name} ({item['size']})"


class SettingsDialog(QDialog):
    def __init__(self, parent=None, *, editor=None, allow_boot=True):
        super().__init__(parent)
        self.setWindowTitle(tr("settings"))
        self.tabs = QTabBar()
        self.tabs.setAccessibleName(tr("settings"))
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.shell = window_shell(self, title_content=self.tabs)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("settingsScroll")
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        body = QWidget()
        body.setObjectName("settingsPages")
        self.page_layout = QVBoxLayout(body)
        self.page_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll.setWidget(body)
        self.shell.addWidget(self.scroll)

        self.pages = []
        self.boot_changed = False
        self.boot = BootSettings() if allow_boot else None
        if self.boot is not None:
            self.add_page(self.boot, tr("boot_options"), 560)
            self.boot.changed.connect(self.accept_boot_change)
        has_entries = editor is not None
        if has_entries:
            editor.saved.connect(self.accept)
        else:
            editor = QLabel(tr("no_entries"))
            editor.setAlignment(Qt.AlignmentFlag.AlignCenter)
            editor.setContentsMargins(20, 22, 20, 22)
        editor_tab = self.add_page(editor, tr("edit_entries"), 640 if has_entries else 410)
        appearance = AppearanceSettings()
        appearance.saved.connect(self.finish_appearance_save)
        appearance_tab = self.add_page(appearance, tr("appearance"), 410)
        if self.boot is not None:
            def set_boot_busy(busy):
                self.tabs.setTabEnabled(editor_tab, not busy)
                self.tabs.setTabEnabled(appearance_tab, not busy)

            self.boot.busy_changed.connect(set_boot_busy)
        if self.boot is None and not has_entries:
            self.tabs.setCurrentIndex(appearance_tab)
        self.tabs.currentChanged.connect(self.show_page)
        self.show_page(self.tabs.currentIndex())

    def add_page(self, page, title, width):
        self.pages.append((page, width))
        self.page_layout.addWidget(page)
        page.hide()
        page.installEventFilter(self)
        return self.tabs.addTab(title)

    def show_page(self, index):
        for position, (page, _) in enumerate(self.pages):
            page.setVisible(position == index)
        self.fit_current_page()

    def fit_current_page(self):
        index = self.tabs.currentIndex()
        if index < 0 or index >= len(self.pages):
            return
        page, preferred_width = self.pages[index]
        margins = self.shell.contentsMargins()
        reserve = margins.left() + margins.right()
        screen = self.screen().availableGeometry()
        width = max(preferred_width, page.minimumSizeHint().width() + reserve, self.tabs.sizeHint().width() + 108)
        width = min(width, screen.width())
        layout = page.layout()
        page_height = page.sizeHint().height()
        if layout is not None and layout.hasHeightForWidth():
            page_height = layout.totalHeightForWidth(width - reserve)
        title_height = self.shell.itemAt(0).widget().height()
        height = min(max(page.minimumHeight(), page_height) + title_height + margins.top() + margins.bottom(),
                     screen.height())
        if width == self.width() and height == self.height():
            return
        old = self.geometry()
        self.resize(width, height)
        if self.isVisible():
            x = max(screen.left(), min(old.center().x() - self.width() // 2, screen.right() - self.width() + 1))
            y = max(screen.top(), min(old.top(), screen.bottom() - self.height() + 1))
            self.move(x, y)

    def showEvent(self, event):
        super().showEvent(event)
        self.fit_current_page()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.LayoutRequest:
            index = self.tabs.currentIndex()
            if 0 <= index < len(self.pages) and self.pages[index][0] is watched:
                self.fit_current_page()
        return super().eventFilter(watched, event)

    def finish_appearance_save(self, restart):
        if not restart:
            self.accept()
            return
        try:
            os.execv(sys.executable, getattr(sys, "orig_argv", [sys.executable, *sys.argv]))
        except OSError as error:
            QMessageBox.warning(self, self.windowTitle(), f"{tr('restart_app_failed')}\n\n{error}")

    def accept_boot_change(self):
        self.boot_changed = True
        self.accept()

    def reject(self):
        if self.boot is None or self.boot.process.state() == QProcess.ProcessState.NotRunning:
            super().reject()


class BootSettings(QWidget):
    changed = pyqtSignal()
    busy_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("bootPage")
        body = QVBoxLayout(self)
        body.setContentsMargins(20, 18, 20, 18)
        body.setSpacing(12)
        text = QLabel(tr("setup_intro"))
        text.setWordWrap(True)
        body.addWidget(text)
        self.drives = ComboBox()
        self.drives.setAccessibleName(tr("fat32_partition"))
        body.addWidget(self.drives)
        self.status = QLabel()
        self.status.setObjectName("bootStatus")
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.disable_button = QPushButton(tr("deactivate"))
        self.disable_button.setProperty("role", "danger")
        self.disable_button.setVisible(is_active())
        self.enable_button = QPushButton(tr("use_partition"))
        self.enable_button.setProperty("role", "primary")
        for button in (self.disable_button, self.enable_button):
            button.setAutoDefault(False)
            buttons.addWidget(button)
        body.addLayout(buttons)
        body.addStretch()
        self.disable_button.clicked.connect(self.disable)
        self.enable_button.clicked.connect(lambda: self.start("activar", self.drives.currentData()))

        self.process = QProcess(self)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.failed)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.known = None
        self.refresh()

    def refresh(self):
        if self.process.state() != QProcess.ProcessState.NotRunning or self.drives.view().isVisible():
            return
        try:
            volumes = data_volumes()
        except (OSError, ValueError):
            volumes = []
        if volumes == self.known:
            return
        self.known = volumes
        chosen = self.drives.currentData() or active_uuid()
        self.drives.clear()
        for item in volumes:
            self.drives.addItem(volume_name(item), item["uuid"])
        self.drives.setCurrentIndex(max(0, self.drives.findData(chosen)) if volumes else -1)
        self.drives.setVisible(bool(volumes))
        self.enable_button.setEnabled(bool(volumes))
        self.show_status("" if volumes else tr("no_compatible_drive"))

    def show_status(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def disable(self):
        box = QMessageBox(QMessageBox.Icon.Question, self.window().windowTitle(), tr("confirm_deactivate"), parent=self)
        yes = box.addButton(tr("yes"), QMessageBox.ButtonRole.YesRole)
        no = box.addButton(tr("no"), QMessageBox.ButtonRole.NoRole)
        box.setDefaultButton(no)
        box.exec()
        if box.clickedButton() is yes:
            self.start("desactivar")

    def start(self, *args):
        self.set_busy(True)
        self.show_status(tr("password_prompt"))
        self.process.start("pkexec", [str(HELPERS / "configurar_arranque.py"), "--language", locale.language, *args])

    def set_busy(self, busy):
        for widget in (self.drives, self.enable_button, self.disable_button):
            widget.setEnabled(not busy)
        if busy:
            QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        else:
            QApplication.restoreOverrideCursor()
        self.busy_changed.emit(busy)

    def finished(self, code, status):
        self.set_busy(False)
        self.show_status("")
        message = bytes(self.process.readAllStandardError()).decode(errors="replace").strip()
        if status == QProcess.ExitStatus.NormalExit and code == 0:
            if message:
                QMessageBox.information(self, self.window().windowTitle(), message)
            self.changed.emit()
            return
        QMessageBox.warning(self, self.window().windowTitle(), helper_error(code, message))
        self.known = None
        self.refresh()

    def failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.set_busy(False)
            self.show_status(tr("missing_pkexec"))
