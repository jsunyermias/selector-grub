"""Marco compartido por el selector y sus diálogos."""

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget


ICONS = Path(__file__).resolve().parent / "iconos"


def window_shell(window, *, edit=None, settings=None):
    window.setWindowFlag(Qt.WindowType.FramelessWindowHint)
    layout = QVBoxLayout(window)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    layout.addWidget(TitleBar(window, edit, settings))
    return layout


class TitleBar(QWidget):
    def __init__(self, window, edit=None, settings=None):
        super().__init__(window)
        self.drag_offset = None
        self.setFixedHeight(32)
        self.setStyleSheet("""
            QLabel#windowTitle { color: #dedcdc; font-size: 12px; }
            QToolButton#titleButton { background: transparent; border: none; border-radius: 4px; }
            QToolButton#titleButton:hover, QToolButton#titleButton:focus { background: #535050; }
        """)
        layout = QGridLayout(self)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setHorizontalSpacing(0)
        left = QHBoxLayout()
        left.setSpacing(3)
        app_icon = QLabel()
        icon = window.windowIcon()
        if icon.isNull():
            icon = QIcon(str(ICONS / "selector.svg"))
        app_icon.setPixmap(icon.pixmap(18))
        app_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        left.addWidget(app_icon)
        if edit is not None:
            left.addWidget(self.make_button("Personalizar entradas", "lapiz.svg", edit))
        if settings is not None:
            left.addWidget(self.make_button("Ajustes", "ajustes.svg", settings))
        layout.addLayout(left, 0, 0, Qt.AlignmentFlag.AlignLeft)

        title = QLabel(window.windowTitle())
        title.setObjectName("windowTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(title, 0, 1)
        close = self.make_button("Cerrar", "cerrar.svg", window.reject)
        layout.addWidget(close, 0, 2, Qt.AlignmentFlag.AlignRight)
        layout.setColumnMinimumWidth(0, 45)
        layout.setColumnMinimumWidth(2, 45)

    def make_button(self, name, filename, callback):
        button = QToolButton()
        button.setObjectName("titleButton")
        button.setAccessibleName(name)
        button.setToolTip(name)
        button.setIcon(QIcon(str(ICONS / filename)))
        button.setIconSize(QSize(16, 16))
        button.setFixedSize(24, 24)
        button.clicked.connect(callback)
        return button

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            if not window.windowHandle().startSystemMove():
                self.drag_offset = event.globalPosition().toPoint() - window.pos()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self.drag_offset)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.drag_offset = None
        super().mouseReleaseEvent(event)
