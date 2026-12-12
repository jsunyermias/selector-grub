"""Ventana para activar el selector con un pendrive, cambiarlo o desactivarlo."""

import json
from pathlib import Path

from PyQt6.QtCore import QProcess, Qt, QTimer
from PyQt6.QtWidgets import QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from almacen import data_volumes
from datos import HELPERS, helper_error
from marco import window_shell


SETTINGS = Path("/etc/selector-grub/ajustes.json")
INTRO = (
    "Conecta un pendrive y déjalo siempre puesto. Ahí se guarda qué sistema quieres arrancar.\n\n"
    "Solo se añade una carpeta pequeña. No se borra nada de lo que ya tengas."
)
NO_DRIVE = (
    "No veo ningún pendrive compatible. Si acabas de conectarlo, espera unos segundos.\n"
    "Si no aparece, tiene que estar en formato FAT32."
)


def active_uuid():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))["uuid"]
    except (OSError, ValueError, KeyError):
        return None


def is_active():
    return active_uuid() is not None


def volume_name(item):
    name = item["label"] or item["model"] or "Sin nombre"
    kind = "Pendrive" if item["external"] else "Partición de este ordenador"
    return f"{kind}: {name} ({item['size']})"


class SettingsDialog(QDialog):
    def __init__(self, style):
        super().__init__()
        self.setWindowTitle("Ajustes del selector" if is_active() else "Preparar el selector")
        self.setStyleSheet(style + """
            QLabel { font-size: 14px; color: #eef4ff; }
            QLabel#status { color: #ffd38a; font-size: 13px; }
            QComboBox {
                font-size: 14px; padding: 8px; color: #eef4ff; background: #1c273a;
                border: 1px solid #38465b; border-radius: 8px;
            }
            QComboBox QAbstractItemView { background: #1c273a; color: #eef4ff; }
            QPushButton#save, QPushButton#restart { font-size: 14px; padding: 0 22px; }
            QPushButton:disabled { background: #4a4848; color: #a5a1a1; }
        """)
        shell = window_shell(self)
        body = QVBoxLayout()
        body.setContentsMargins(24, 16, 24, 22)
        body.setSpacing(16)
        shell.addLayout(body)
        text = QLabel(INTRO)
        text.setWordWrap(True)
        text.setFixedWidth(430)
        body.addWidget(text)
        self.drives = QComboBox()
        self.drives.setAccessibleName("Pendrive")
        body.addWidget(self.drives)
        self.status = QLabel()
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        self.status.setFixedWidth(430)
        body.addWidget(self.status)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.disable_button = QPushButton("Desactivar")
        self.disable_button.setObjectName("restart")
        self.disable_button.setVisible(is_active())
        self.enable_button = QPushButton("Usar este pendrive" if is_active() else "Activar")
        self.enable_button.setObjectName("save")
        for button in (self.disable_button, self.enable_button):
            button.setFixedHeight(44)
            button.setAutoDefault(False)
            buttons.addWidget(button)
        buttons.addStretch()
        body.addLayout(buttons)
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
        self.show_status("" if volumes else NO_DRIVE)

    def show_status(self, text):
        self.status.setText(text)
        self.status.setVisible(bool(text))
        self.adjustSize()

    def disable(self):
        answer = QMessageBox.question(self, self.windowTitle(), "¿Desactivar el selector? El arranque volverá a ser el de antes.")
        if answer == QMessageBox.StandardButton.Yes:
            self.start("desactivar")

    def start(self, *args):
        self.set_busy(True)
        self.show_status("Escribe tu contraseña si te la pide. Puede tardar un minuto…")
        self.process.start("pkexec", [str(HELPERS / "configurar_arranque.py"), *args])

    def set_busy(self, busy):
        for widget in (self.drives, self.enable_button, self.disable_button):
            widget.setEnabled(not busy)
        if busy:
            QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        else:
            QApplication.restoreOverrideCursor()

    def finished(self, code, status):
        self.set_busy(False)
        self.show_status("")
        message = bytes(self.process.readAllStandardError()).decode(errors="replace").strip()
        if status == QProcess.ExitStatus.NormalExit and code == 0:
            if message:
                QMessageBox.information(self, self.windowTitle(), message)
            self.accept()
            return
        QMessageBox.warning(self, self.windowTitle(), helper_error(code, message))
        self.known = None
        self.refresh()

    def failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.set_busy(False)
            self.show_status("Falta el programa pkexec, que pide la contraseña. Instálalo y vuelve a intentarlo.")

    def reject(self):
        if self.process.state() == QProcess.ProcessState.NotRunning:
            super().reject()
