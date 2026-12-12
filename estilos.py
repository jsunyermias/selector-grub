"""Colores y estilos compartidos por las ventanas Qt."""

from string import Template

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QComboBox, QStyle, QStyleOptionComboBox

from preferencias_app import SYSTEM


LIGHT = {
    "canvas": "#f4f6fa",
    "surface": "#ffffff",
    "hover": "#e7edf6",
    "pressed": "#d9e4f2",
    "border": "#b9c6d6",
    "divider": "#d7e0eb",
    "text": "#17263c",
    "muted": "#435772",
    "disabled": "#66758a",
    "selection": "#d8eaff",
    "accent": "#205d9e",
    "accent_text": "#ffffff",
    "accent_hover": "#174e89",
    "accent_pressed": "#123f71",
    "danger": "#a32c3e",
    "danger_hover": "#882335",
    "danger_pressed": "#6c1828",
    "danger_text": "#ffffff",
    "warning_panel": "#fff1d6",
    "warning_text": "#694500",
    "thumb": "#718399",
}

DARK = {
    "canvas": "#222830",
    "surface": "#293340",
    "hover": "#354457",
    "pressed": "#3d5068",
    "border": "#54657c",
    "divider": "#3e4c5e",
    "text": "#ecf3ff",
    "muted": "#b6c6db",
    "disabled": "#9aabc1",
    "selection": "#324f73",
    "accent": "#a2ceff",
    "accent_text": "#13283f",
    "accent_hover": "#c4e1ff",
    "accent_pressed": "#83b9f3",
    "danger": "#a32c3e",
    "danger_hover": "#b43b4b",
    "danger_pressed": "#852436",
    "danger_text": "#ffffff",
    "warning_panel": "#463719",
    "warning_text": "#ffdfa0",
    "thumb": "#8195af",
}


STYLES = Template("""
QDialog, QWidget#bootPage { background: $canvas; color: $text; }
QDialog[roundedFrame="true"] { background: transparent; border: none; }
QLabel { color: $text; background: transparent; }
QLabel[muted="true"] { color: $muted; }
QLabel#bootStatus {
    color: $warning_text; background: $warning_panel;
    border-radius: 8px; padding: 9px 12px;
}
QToolTip { color: $text; background: $surface; border: 1px solid $border; padding: 5px; }

QLabel#windowTitle { font-size: 12px; font-weight: 600; }
QToolButton#titleButton {
    background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0;
}
QToolButton#titleButton:hover { background: $hover; }
QToolButton#titleButton:pressed { background: $pressed; }
QToolButton#titleButton:focus { border-color: $accent; }

QPushButton, QComboBox, QLineEdit {
    color: $text; background: $surface; border: 1px solid $border;
    border-radius: 8px; min-height: 20px; padding: 6px 11px;
}
QPushButton:hover, QComboBox:hover { background: $hover; }
QPushButton:pressed { background: $pressed; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QTreeWidget:focus { border-color: $accent; }
QPushButton:disabled, QComboBox:disabled {
    color: $disabled; background: $canvas; border-color: $divider;
}
QPushButton[role="primary"], QPushButton[role="danger"] {
    font-weight: 600; border: 2px solid transparent; padding: 5px 15px;
}
QPushButton[role="primary"] { color: $accent_text; background: $accent; }
QPushButton[role="primary"]:hover { background: $accent_hover; }
QPushButton[role="primary"]:pressed { background: $accent_pressed; }
QPushButton[role="primary"]:focus { border-color: $accent_text; }
QPushButton[role="danger"] { color: $danger_text; background: $danger; }
QPushButton[role="danger"]:hover { background: $danger_hover; }
QPushButton[role="danger"]:pressed { background: $danger_pressed; }
QPushButton[role="danger"]:focus { border-color: $danger_text; }
QPushButton[role="primary"]:disabled, QPushButton[role="danger"]:disabled {
    color: $disabled; background: $canvas; border-color: $border;
}
QPushButton#reorder, QPushButton[iconOnly="true"] { padding: 2px; }

QComboBox { padding-right: 30px; }
QComboBox::drop-down {
    subcontrol-origin: padding; subcontrol-position: top right;
    width: 28px; background: transparent; border: none;
}
QComboBox QAbstractItemView, QMenu {
    color: $text; background: $surface; border: 1px solid $border;
    border-radius: 8px; padding: 4px;
    selection-background-color: $selection; selection-color: $text;
}
QComboBox QAbstractItemView::item { padding: 5px 9px; }
QComboBox QAbstractItemView::item:selected, QComboBox QAbstractItemView::item:hover {
    background: $selection; color: $text;
}
QMenu::item { padding: 7px 18px 7px 25px; border-radius: 4px; }
QMenu::item:selected { background: $selection; color: $text; }
QMenu::item:disabled { color: $disabled; }

QTabBar::tab {
    background: transparent; color: $muted; font-weight: 600;
    border: 1px solid transparent; border-bottom: 2px solid transparent;
    border-radius: 6px; padding: 5px 9px; margin: 2px;
}
QTabBar::tab:hover { background: $hover; color: $text; }
QTabBar::tab:selected { background: $selection; border-bottom-color: $accent; color: $text; }
QTabBar::tab:focus { border-color: $accent; }
QTabBar::tab:disabled { background: transparent; color: $disabled; }

QTreeWidget, QTextBrowser {
    color: $text; background: $surface; border: 1px solid $border;
    border-radius: 8px; selection-background-color: $selection; selection-color: $text;
}
QTreeWidget::item { min-height: 27px; }
QTreeWidget::item:selected { background: $selection; color: $text; }
QTextBrowser { padding: 9px; }

QScrollArea#entries, QScrollArea#settingsScroll, QWidget#settingsPages, QWidget#tiles { background: $canvas; border: none; }
QScrollBar:horizontal { height: 8px; }
QScrollBar:vertical { width: 8px; }
QScrollBar:horizontal, QScrollBar:vertical { background: $canvas; border: none; border-radius: 4px; }
QScrollBar::handle:horizontal, QScrollBar::handle:vertical { background: $thumb; border-radius: 4px; }
QScrollBar::handle:horizontal { min-width: 24px; }
QScrollBar::handle:vertical { min-height: 24px; }
QScrollBar::handle:hover { background: $muted; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QToolButton#systemTile, QPushButton#compact {
    color: $text; background: $surface; border: 2px solid $divider;
    font-size: 15px; font-weight: 600; border-radius: 14px;
}
QPushButton#compact { font-size: 12px; border-radius: 8px; padding: 0 7px; min-height: 0; }
QToolButton#systemTile:hover, QPushButton#compact:hover { background: $hover; border-color: $border; }
QToolButton#systemTile:checked, QPushButton#compact:checked { background: $selection; border-color: $accent; }
QToolButton#systemTile:pressed, QPushButton#compact:pressed { background: $pressed; border-color: $accent; }
QToolButton#systemTile:focus, QPushButton#compact:focus { border-color: $accent; }
QToolButton#systemTile:checked:focus, QPushButton#compact:checked:focus { border-color: $text; }
""")


def theme_colors():
    app = QApplication.instance()
    theme = app.property("selectorTheme") or SYSTEM
    if theme != SYSTEM:
        return DARK if theme == "dark" else LIGHT
    hints = app.styleHints()
    if hasattr(hints, "colorScheme"):
        scheme = hints.colorScheme()
        if scheme != Qt.ColorScheme.Unknown:
            return DARK if scheme == Qt.ColorScheme.Dark else LIGHT
    return DARK if app.palette().window().color().lightness() < 128 else LIGHT


def apply_styles():
    app = QApplication.instance()
    stylesheet = STYLES.substitute(theme_colors())
    if app.styleSheet() != stylesheet:
        app.setStyleSheet(stylesheet)


class ComboBox(QComboBox):
    """Mantiene visible el indicador al personalizar el marco del desplegable."""

    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        arrow = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                            QStyle.SubControl.SC_ComboBoxArrow, self)
        center = arrow.center()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = theme_colors()["muted" if self.isEnabled() else "disabled"]
        pen = QPen(QColor(color), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        x, y = center.x(), center.y()
        painter.drawPolyline(QPolygonF([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)]))
        painter.end()
