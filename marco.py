"""Marco compartido por el selector y sus diálogos."""

from pathlib import Path

from PyQt6.QtCore import QLineF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from apariencia import foreground_icon
from estilos import theme_colors
from localizacion import tr


ICONS = Path(__file__).resolve().parent / "iconos"


TITLE_HEIGHT = 36
CORNER_RADIUS = 12


def window_shell(window, *, settings=None, title_content=None):
    window.setWindowFlag(Qt.WindowType.FramelessWindowHint)
    window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    window.setProperty("roundedFrame", True)
    outer = QVBoxLayout(window)
    outer.setContentsMargins(0, 0, 0, 0)
    frame = WindowFrame(window)
    outer.addWidget(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(1, 1, 1, CORNER_RADIUS - 4)
    layout.setSpacing(0)
    layout.addWidget(TitleBar(window, settings, title_content))
    return layout


class WindowFrame(QWidget):
    def paintEvent(self, event):
        colors = theme_colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        body_top = TITLE_HEIGHT + 1
        fill = QLinearGradient(0, body_top - 0.5, 0, body_top + 0.5)
        fill.setColorAt(0, QColor(colors["surface"]))
        fill.setColorAt(1, QColor(colors["canvas"]))
        border = QPen(QColor(colors["divider"]))
        painter.setBrush(fill)
        painter.setPen(border)
        painter.drawRoundedRect(bounds, CORNER_RADIUS, CORNER_RADIUS)
        painter.drawLine(QLineF(bounds.left() + 0.5, body_top + 0.5, bounds.right() - 0.5, body_top + 0.5))
        painter.end()


class TitleIcon(QLabel):
    def __init__(self):
        super().__init__()
        self.setFixedSize(24, 24)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.icon = foreground_icon(ICONS / "selector.svg")

    def paintEvent(self, event):
        painter = QPainter(self)
        self.icon.paint(painter, self.rect().adjusted(2, 2, -2, -2))
        painter.end()


class TitleBar(QWidget):
    def __init__(self, window, settings, title_content):
        super().__init__(window)
        self.drag_offset = None
        self.setFixedHeight(TITLE_HEIGHT)
        layout = QGridLayout(self)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setHorizontalSpacing(0)
        left = QHBoxLayout()
        left.setSpacing(3)
        left.addWidget(TitleIcon())
        if settings is not None:
            left.addWidget(self.make_button(tr("settings"), "ajustes.svg", settings))
        layout.addLayout(left, 0, 0, Qt.AlignmentFlag.AlignLeft)

        if title_content is None:
            title_content = QLabel(window.windowTitle())
            title_content.setObjectName("windowTitle")
            title_content.setAlignment(Qt.AlignmentFlag.AlignCenter)
            title_content.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(title_content, 0, 1, Qt.AlignmentFlag.AlignHCenter)
        close = self.make_button(tr("close"), "cerrar.svg", window.reject)
        layout.addWidget(close, 0, 2, Qt.AlignmentFlag.AlignRight)
        side_width = max(45, left.sizeHint().width())
        layout.setColumnMinimumWidth(0, side_width)
        layout.setColumnMinimumWidth(2, side_width)

    def make_button(self, name, filename, callback):
        button = QToolButton()
        button.setObjectName("titleButton")
        button.setAccessibleName(name)
        button.setToolTip(name)
        button.setIcon(foreground_icon(ICONS / filename))
        button.setIconSize(QSize(18, 18))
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
