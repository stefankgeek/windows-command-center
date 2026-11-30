"""Thème sombre anthracite, polices et icônes (police Segoe MDL2 Assets intégrée à Windows)."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap

from src.security import RiskLevel

# --- Couleurs ------------------------------------------------------------------
BG = "#1e1f22"
PANEL = "#25272b"
SIDEBAR = "#1a1b1e"
CARD = "#2b2d31"
CARD_HOVER = "#33363c"
BORDER = "#3a3d43"
TEXT = "#e3e5e8"
TEXT_DIM = "#9aa0a6"
TEXT_DISABLED = "#6b6f76"
ACCENT = "#5b9bd5"
ACCENT_DARK = "#3f7ab3"
TERMINAL_BG = "#16171a"
OK = "#6fbf73"
ERROR = "#e5534b"
WARNING = "#e0a84f"

RISK_COLORS = {
    RiskLevel.INFORMATION: "#6aa0d8",
    RiskLevel.STANDARD: "#6fbf73",
    RiskLevel.SENSITIVE: "#e0a84f",
    RiskLevel.DESTRUCTIVE: "#e5534b",
}

# --- Icônes (codes de la police Segoe MDL2 Assets) ------------------------------
CATEGORY_GLYPHS = {
    "dashboard": 0xE80F, "cmd": 0xE756, "powershell": 0xE943, "system": 0xE770, "hardware": 0xE950,
    "network": 0xE774, "disks": 0xEDA2, "files": 0xE8B7, "processes": 0xE9F5, "services": 0xE912,
    "users": 0xE716, "registry": 0xE8F1, "security": 0xE72E, "firewall": 0xEA18, "repair": 0xE90F,
    "diagnostics": 0xE9D9, "drivers": 0xEA86, "automation": 0xE916, "gui_tools": 0xE737,
    "diskpart": 0xEB05, "netsh": 0xE839, "wmi": 0xEE94, "settings": 0xE713, "favorites": 0xE734,
}
GLYPH = {
    "search": 0xE721, "run": 0xE768, "stop": 0xE71A, "copy": 0xE8C8, "delete": 0xE74D, "save": 0xE74E,
    "clear": 0xE894, "refresh": 0xE72C, "add": 0xE710, "edit": 0xE70F, "import": 0xE8B5, "export": 0xE896,
    "warning": 0xE7BA, "error": 0xEA39, "admin": 0xE7EF, "console": 0xE756, "info": 0xE946,
    "open": 0xE8A7, "star": 0xE734, "star_filled": 0xE735, "terminal": 0xE756,
}
ICON_FONT = "Segoe MDL2 Assets"


def mono_font_family() -> str:
    families = set(QFontDatabase.families())
    for name in ("Cascadia Mono", "Consolas", "Lucida Console", "Courier New"):
        if name in families:
            return name
    return "Courier New"


@lru_cache(maxsize=256)
def glyph_icon(code: int, color: str = TEXT, disabled_color: str = TEXT_DISABLED) -> QIcon:
    icon = QIcon()
    for size in (16, 20, 24, 32, 48):
        for mode, col in ((QIcon.Mode.Normal, color), (QIcon.Mode.Disabled, disabled_color)):
            pix = QPixmap(size, size)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            font = QFont(ICON_FONT)
            font.setPixelSize(int(size * 0.8))
            p.setFont(font)
            p.setPen(QColor(col))
            p.drawText(QRect(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, chr(code))
            p.end()
            icon.addPixmap(pix, mode)
    return icon


def app_icon() -> QIcon:
    """Icône de l'application (icons/app.ico), ou icône de console si le fichier manque."""
    from src import paths
    path = paths.resource("icons", "app.ico")
    return QIcon(str(path)) if path.is_file() else glyph_icon(CATEGORY_GLYPHS["cmd"], ACCENT)


def icon(name: str, color: str = TEXT) -> QIcon:
    return glyph_icon(GLYPH[name], color)


def category_icon(category_id: str, color: str = TEXT) -> QIcon:
    return glyph_icon(CATEGORY_GLYPHS.get(category_id, 0xE946), color)


def stylesheet(font_size: int = 10) -> str:
    return f"""
* {{ font-family: "Segoe UI"; font-size: {font_size}pt; }}
QWidget {{ background: {BG}; color: {TEXT}; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; border-radius: 4px; }}
QMainWindow::separator {{ background: {BORDER}; width: 1px; height: 1px; }}
QSplitter::handle {{ background: {BORDER}; }}
QSplitter::handle:vertical {{ height: 4px; }}
QStatusBar {{ background: {SIDEBAR}; color: {TEXT_DIM}; border-top: 1px solid {BORDER}; }}
QStatusBar QLabel {{ background: transparent; color: {TEXT_DIM}; padding: 0 8px; }}

#Sidebar {{ background: {SIDEBAR}; border: none; border-right: 1px solid {BORDER}; outline: 0; padding: 6px 4px; }}
#Sidebar::item {{ padding: 5px 10px; margin: 0px 2px; border-radius: 6px; color: {TEXT_DIM}; }}
#Sidebar::item:hover {{ background: {CARD}; color: {TEXT}; }}
#Sidebar::item:selected {{ background: {CARD_HOVER}; color: {TEXT}; border-left: 3px solid {ACCENT}; }}

#TopBar {{ background: {PANEL}; border-bottom: 1px solid {BORDER}; }}
#TopBar QLabel, #PageHeader QLabel {{ background: transparent; }}
#AppTitle {{ font-size: {font_size + 3}pt; font-weight: 600; color: {TEXT}; }}
#PageTitle {{ font-size: {font_size + 6}pt; font-weight: 600; }}
#PageSubtitle, .dim {{ color: {TEXT_DIM}; }}
#AdminBadge {{ border-radius: 9px; padding: 2px 10px; font-weight: 600; }}
#AdminBadge[admin="true"] {{ background: #3a2f1c; color: {WARNING}; }}
#AdminBadge[admin="false"] {{ background: {CARD}; color: {TEXT_DIM}; }}

QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 8px;
    selection-background-color: {ACCENT_DARK};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER}; selection-background-color: {CARD_HOVER}; outline: 0; }}

QPushButton, QToolButton {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px 12px;
}}
QPushButton:hover, QToolButton:hover {{ background: {CARD_HOVER}; border-color: #4a4e55; }}
QPushButton:pressed, QToolButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {TEXT_DISABLED}; background: {PANEL}; border-color: {PANEL}; }}
QPushButton#Primary {{ background: {ACCENT_DARK}; border-color: {ACCENT_DARK}; color: white; font-weight: 600; }}
QPushButton#Primary:hover {{ background: {ACCENT}; }}
QPushButton#Primary:disabled {{ background: {PANEL}; color: {TEXT_DISABLED}; }}
QPushButton#Danger {{ background: #5a2522; border-color: #7a2f2b; color: #ffd9d6; font-weight: 600; }}
QPushButton#Danger:hover {{ background: #73302b; }}
QPushButton#Danger:disabled {{ background: {PANEL}; color: {TEXT_DISABLED}; border-color: {PANEL}; }}

QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #44474d; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #555960; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #44474d; border-radius: 5px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

#Card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; }}
#Card:hover {{ background: {CARD_HOVER}; border-color: #4a4e55; }}
#Card[unavailable="true"] {{ background: {PANEL}; border-style: dashed; }}
#Card QLabel {{ background: transparent; }}
#CardTitle {{ font-weight: 600; }}
#Card[unavailable="true"] #CardTitle, #Card[unavailable="true"] #CardDesc {{ color: {TEXT_DISABLED}; }}
#CardDesc {{ color: {TEXT_DIM}; }}
#Badge {{ border-radius: 4px; padding: 1px 6px; font-size: {max(font_size - 2, 7)}pt; font-weight: 600; }}

#Tile {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; }}
#Tile QLabel {{ background: transparent; }}
#TileLabel {{ color: {TEXT_DIM}; font-size: {max(font_size - 1, 7)}pt; }}
#TileValue {{ font-size: {font_size + 2}pt; font-weight: 600; }}

#Terminal {{ background: {PANEL}; border-top: 1px solid {BORDER}; }}
#TerminalOutput {{ background: {TERMINAL_BG}; border: 1px solid {BORDER}; border-radius: 6px; }}
#TerminalInput {{ background: {TERMINAL_BG}; }}

QListWidget {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 6px; outline: 0; }}
QListWidget::item {{ padding: 5px 8px; border-radius: 4px; }}
QListWidget::item:selected {{ background: {CARD_HOVER}; color: {TEXT}; }}
QListWidget::item:hover {{ background: {CARD_HOVER}; }}

QDialog {{ background: {BG}; }}
QMenu {{ background: {CARD}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px; border-radius: 4px; }}
QMenu::item:selected {{ background: {CARD_HOVER}; }}
QMenu::item:disabled {{ color: {TEXT_DISABLED}; }}
QCheckBox {{ background: transparent; spacing: 8px; }}
QGroupBox {{ border: 1px solid {BORDER}; border-radius: 8px; margin-top: 14px; padding: 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {TEXT_DIM}; }}
QMessageBox QLabel {{ background: transparent; }}
#FieldLabel {{ color: {TEXT_DIM}; font-weight: 600; }}
#CodeBlock {{ background: {TERMINAL_BG}; border: 1px solid {BORDER}; border-radius: 6px; padding: 8px; }}
#Section {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; }}
#Section QLabel {{ background: transparent; }}
"""
