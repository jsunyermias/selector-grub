"""Paleta y opciones de apariencia de la aplicación Qt."""

import json
from dataclasses import asdict
from pathlib import Path

from PyQt6.QtCore import QIODevice, QLibraryInfo, QLocale, QSaveFile, QSize, QTranslator, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPalette
from PyQt6.QtWidgets import (
    QApplication, QFormLayout, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

import localizacion as locale
from estilos import DARK, LIGHT, ComboBox, apply_styles, theme_colors
from localizacion import tr
from preferencias_app import AppSettings, SYSTEM, THEMES


ASSETS = Path(__file__).resolve().parent


def apply_theme(theme):
    app = QApplication.instance()
    app.setProperty("selectorTheme", theme)
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme"):
        schemes = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark, SYSTEM: Qt.ColorScheme.Unknown}
        hints.setColorScheme(schemes[theme])
    if theme == SYSTEM:
        app.setPalette(QPalette())
    else:
        colors = DARK if theme == "dark" else LIGHT
        palette = QPalette(QColor(colors["surface"]), QColor(colors["canvas"]))
        bindings = {
            QPalette.ColorRole.WindowText: "text",
            QPalette.ColorRole.Text: "text",
            QPalette.ColorRole.ButtonText: "text",
            QPalette.ColorRole.ToolTipText: "text",
            QPalette.ColorRole.PlaceholderText: "muted",
            QPalette.ColorRole.Base: "surface",
            QPalette.ColorRole.AlternateBase: "hover",
            QPalette.ColorRole.ToolTipBase: "surface",
            QPalette.ColorRole.Highlight: "selection",
            QPalette.ColorRole.HighlightedText: "text",
            QPalette.ColorRole.Link: "accent",
        }
        for role, color in bindings.items():
            palette.setColor(role, QColor(colors[color]))
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors["disabled"]))
        app.setPalette(palette)
    apply_styles()


def prepare_appearance(app):
    app.paletteChanged.connect(apply_styles, Qt.ConnectionType.QueuedConnection)
    hints = app.styleHints()
    if hasattr(hints, "colorSchemeChanged"):
        hints.colorSchemeChanged.connect(apply_styles, Qt.ConnectionType.QueuedConnection)
    settings = AppSettings.load()
    system_languages = QLocale.system().uiLanguages()
    locale.set_language(locale.resolve_language(settings.language, system_languages))
    QLocale.setDefault(QLocale(locale.language))
    translator = QTranslator(app)
    translations = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if locale.language != locale.DEFAULT_LANGUAGE and translator.load(
        QLocale(locale.language), "qtbase", "_", translations,
    ):
        app.installTranslator(translator)
    apply_theme(settings.theme)


class ForegroundIcon(QIconEngine):
    """Dibuja iconos monocromos con el color de texto de la paleta activa."""

    def __init__(self, source, color):
        super().__init__()
        self.source = source
        self.color = color

    def clone(self):
        return ForegroundIcon(self.source, self.color)

    def pixmap(self, size, mode, state):
        pixmap = self.source.pixmap(size, QIcon.Mode.Normal, state)
        if not pixmap.isNull():
            color = "disabled" if mode == QIcon.Mode.Disabled else self.color
            painter = QPainter(pixmap)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(pixmap.rect(), QColor(theme_colors()[color]))
            painter.end()
        return pixmap

    def paint(self, painter, rect, mode, state):
        painter.drawPixmap(rect, self.pixmap(rect.size(), mode, state))


def foreground_icon(path, color="text"):
    return QIcon(ForegroundIcon(QIcon(str(path)), color))


def save_button():
    button = QPushButton(foreground_icon(ASSETS / "iconos/guardar.svg", "accent_text"), tr("save"))
    button.setIconSize(QSize(16, 16))
    button.setProperty("role", "primary")
    return button


class AppearanceSettings(QWidget):
    saved = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        settings = AppSettings.load()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        form = QFormLayout()
        form.setSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.languages = ComboBox()
        self.languages.setIconSize(QSize(20, 15))
        self.languages.addItem(tr("follow_system"), SYSTEM)
        for code, name in locale.LANGUAGES.items():
            self.languages.addItem(QIcon(str(ASSETS / "banderas" / f"{code}.png")), name, code)
        self.languages.setCurrentIndex(self.languages.findData(settings.language))
        self.themes = ComboBox()
        for code, key in zip(THEMES, ("follow_system", "theme_light", "theme_dark")):
            self.themes.addItem(tr(key), code)
        self.themes.setCurrentIndex(self.themes.findData(settings.theme))
        form.addRow(tr("language"), self.languages)
        form.addRow(tr("theme"), self.themes)
        layout.addLayout(form)
        save = save_button()
        save.setObjectName("appearanceSave")
        save.clicked.connect(self.save)
        layout.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)

    def save(self):
        settings = AppSettings(self.languages.currentData(), self.themes.currentData())
        path = settings.path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            output = QSaveFile(str(path))
            data = (json.dumps(asdict(settings)) + "\n").encode("utf-8")
            if not output.open(QIODevice.OpenModeFlag.WriteOnly):
                raise OSError(output.errorString())
            if output.write(data) != len(data):
                output.cancelWriting()
                raise OSError(output.errorString())
            if not output.commit():
                raise OSError(output.errorString())
        except OSError as error:
            QMessageBox.warning(self, tr("appearance"), f"{tr('preferences_save_failed')}\n\n{error}")
            return
        apply_theme(settings.theme)
        effective = locale.resolve_language(settings.language, QLocale.system().uiLanguages())
        self.saved.emit(effective != locale.language)
