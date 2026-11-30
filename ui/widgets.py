"""Composants réutilisables : disposition fluide, badges, cartes de commande, tuiles."""
from __future__ import annotations

import html

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLayout, QMenu, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from ui import theme

CARD_WIDTH = 270


class FlowLayout(QLayout):
    """Disposition qui place les éléments en lignes et passe à la ligne selon la largeur."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 10) -> None:
        super().__init__(parent)
        self._items = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802 (API Qt)
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_height = area.x(), area.y(), 0
        visible = [i for i in self._items if not (i.widget() and i.widget().isHidden())]
        # Largeur des cartes ajustée pour remplir la ligne sans trou à droite.
        hint_w = visible[0].sizeHint().width() if visible else CARD_WIDTH
        cols = max(1, (area.width() + self._spacing) // (hint_w + self._spacing))
        item_w = max(hint_w, (area.width() - (cols - 1) * self._spacing) // cols) if area.width() > 0 else hint_w
        for item in visible:
            h = item.sizeHint().height()
            if x + item_w > area.right() + 1 and line_height > 0:
                x = area.x()
                y += line_height + self._spacing
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), QSize(item_w, h)))
            x += item_w + self._spacing
            line_height = max(line_height, h)
        return y + line_height - rect.y() + m.bottom()


def shorten(text: str, limit: int) -> str:
    """Coupe un texte trop long au dernier mot entier et ajoute « … »."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def rgba(hex_color: str, alpha: float) -> str:
    """« #rrggbb » + opacité → « rgba(r, g, b, a) » (Qt lit #aarrggbb, pas #rrggbbaa)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {int(alpha * 255)})"


def badge(text: str, color: str, tooltip: str = "") -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("Badge")
    lbl.setStyleSheet(f"color: {color}; background: {rgba(color, 0.15)}; border: 1px solid {rgba(color, 0.35)};")
    if tooltip:
        lbl.setToolTip(tooltip)
    lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return lbl


def risk_badge(level) -> QLabel:
    return badge(level.label, theme.RISK_COLORS[level], level.explanation)


class CommandCard(QFrame):
    """Carte cliquable représentant une commande (info-bulle = description courte)."""

    activated = Signal(object)              # clic : ouvrir la fiche
    action_requested = Signal(str, object)  # menu contextuel : "run", "copy", "favorite", "terminal"

    def __init__(self, cmd, availability=None, is_favorite: bool = False, description_override: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cmd = cmd
        self.availability = availability
        self.is_favorite = is_favorite
        self.setObjectName("Card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(118)
        self.setMinimumWidth(CARD_WIDTH)
        self.setAccessibleName(cmd.name)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.title = QLabel(cmd.name)
        self.title.setObjectName("CardTitle")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        top.addWidget(self.title, 1)
        if is_favorite:
            star = QLabel()
            star.setPixmap(theme.icon("star_filled", theme.WARNING).pixmap(14, 14))
            star.setToolTip("Dans vos favoris")
            top.addWidget(star)
        lay.addLayout(top)

        self.desc = QLabel(shorten(description_override or cmd.short_description, 95))
        self.desc.setObjectName("CardDesc")
        self.desc.setWordWrap(True)
        self.desc.setTextFormat(Qt.TextFormat.PlainText)
        self.desc.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(self.desc, 1)

        badges = QHBoxLayout()
        badges.setSpacing(5)
        badges.addWidget(badge(cmd.type_label, theme.TEXT_DIM))
        badges.addWidget(risk_badge(cmd.effective_risk))
        if cmd.privilege == "admin":
            badges.addWidget(badge("Admin", theme.WARNING, "Nécessite les droits administrateur"))
        if cmd.interactive:
            badges.addWidget(badge("Console", theme.ACCENT, "Demande une saisie : s'ouvre dans une console séparée"))
        badges.addStretch(1)
        lay.addLayout(badges)
        self.set_availability(availability)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(CARD_WIDTH, 118)

    def set_availability(self, availability) -> None:
        self.availability = availability
        unavailable = availability is not None and not availability.available
        self.setProperty("unavailable", "true" if unavailable else "false")
        tip = f"<b>{html.escape(self.cmd.name)}</b><br>{html.escape(self.cmd.short_description)}"
        if availability is not None and availability.reason:
            color = theme.ERROR if unavailable else theme.WARNING
            prefix = "Indisponible : " if unavailable else ""
            tip += f"<br><span style='color:{color}'>{prefix}{html.escape(availability.reason)}</span>"
        self.setToolTip(tip)
        self.style().unpolish(self)
        self.style().polish(self)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.activated.emit(self.cmd)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit(self.cmd)
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)
        unavailable = self.availability is not None and not self.availability.available
        act_open = menu.addAction(theme.icon("info"), "Afficher la fiche")
        act_run = menu.addAction(theme.icon("run"), "Exécuter")
        act_run.setEnabled(not unavailable)
        act_term = menu.addAction(theme.icon("terminal"), "Envoyer dans le terminal")
        act_copy = menu.addAction(theme.icon("copy"), "Copier la commande")
        act_fav = menu.addAction(theme.icon("star"), "Retirer des favoris" if self.is_favorite else "Ajouter aux favoris")
        chosen = menu.exec(event.globalPos())
        mapping = {act_open: "open", act_run: "run", act_term: "terminal", act_copy: "copy", act_fav: "favorite"}
        if chosen in mapping:
            if mapping[chosen] == "open":
                self.activated.emit(self.cmd)
            else:
                self.action_requested.emit(mapping[chosen], self.cmd)


class CardGrid(QScrollArea):
    """Zone défilante contenant des cartes en disposition fluide."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.container = QWidget()
        self.flow = FlowLayout(self.container, spacing=10)
        self.flow.setContentsMargins(2, 2, 8, 8)
        self.setWidget(self.container)
        self.cards: list[CommandCard] = []
        self.empty_label = QLabel("Aucune commande.")
        self.empty_label.setProperty("class", "dim")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def clear(self) -> None:
        while self.flow.count():
            item = self.flow.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.cards = []

    def add_card(self, card: CommandCard) -> None:
        self.flow.addWidget(card)
        self.cards.append(card)

    def relayout(self) -> None:
        self.flow.invalidate()
        self.container.updateGeometry()


class Tile(QFrame):
    """Tuile du tableau de bord : intitulé + valeur."""

    def __init__(self, label: str, glyph: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Tile")
        self.setMinimumHeight(96)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)
        head = QHBoxLayout()
        if glyph:
            ic = QLabel()
            ic.setPixmap(theme.category_icon(glyph, theme.ACCENT).pixmap(16, 16))
            head.addWidget(ic)
        self.label = QLabel(label)
        self.label.setObjectName("TileLabel")
        head.addWidget(self.label, 1)
        lay.addLayout(head)
        self.value = QLabel("Chargement…")
        self.value.setObjectName("TileValue")
        self.value.setWordWrap(True)
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.value, 1)

    def set_value(self, text: str, color: str | None = None, tooltip: str = "") -> None:
        self.value.setText(text)
        self.value.setStyleSheet(f"color: {color};" if color else "")
        self.setToolTip(tooltip or text)
