"""Fenêtres : confirmation d'exécution, fiche détaillée, édition de commande personnelle, droits administrateur."""
from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from src.categories import label as category_label
from src.security import Confirmation, RiskLevel, confirmation_for, confirmation_word
from ui import theme
from ui.widgets import badge, rgba, risk_badge

# Réponses possibles de la fenêtre « droits administrateur »
ADMIN_RELAUNCH, ADMIN_CONSOLE, ADMIN_ANYWAY, ADMIN_CANCEL = "relaunch", "console", "anyway", "cancel"


class ConfirmDialog(QDialog):
    """Confirmation avant exécution. Destructif : il faut taper le mot demandé."""

    def __init__(self, command_text: str, level: RiskLevel, title: str = "", risks: str = "",
                 parent: QWidget | None = None, word: str | None = None) -> None:
        super().__init__(parent)
        self.level = level
        self.word = (word or confirmation_word(command_text)).upper()
        self.setWindowTitle("Confirmation requise")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        head = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(theme.icon("warning", theme.RISK_COLORS[level]).pixmap(32, 32))
        head.addWidget(ic)
        heading = QLabel(f"<b>Commande classée « {level.label} »</b>" + (f" — {html.escape(title)}" if title else ""))
        heading.setStyleSheet(f"font-size: 13pt; color: {theme.RISK_COLORS[level]};")
        head.addWidget(heading, 1)
        lay.addLayout(head)

        lay.addWidget(QLabel(level.explanation))
        code = QLabel(html.escape(command_text).replace("\n", "<br>"))
        code.setObjectName("CodeBlock")
        code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        code.setWordWrap(True)
        code.setStyleSheet(f"font-family: '{theme.mono_font_family()}';")
        lay.addWidget(code)
        if risks:
            r = QLabel(f"<b>Risques :</b> {html.escape(risks)}")
            r.setWordWrap(True)
            lay.addWidget(r)

        self.input = None
        if confirmation_for(level) == Confirmation.TYPE_NAME:
            lay.addWidget(QLabel(f"Pour confirmer, tapez <b>{self.word}</b> ci-dessous :"))
            self.input = QLineEdit()
            self.input.setPlaceholderText(self.word)
            self.input.setAccessibleName("Mot de confirmation")
            lay.addWidget(self.input)

        buttons = QDialogButtonBox()
        self.ok_button = QPushButton("Exécuter")
        self.ok_button.setObjectName("Danger" if level >= RiskLevel.DESTRUCTIVE else "Primary")
        cancel = QPushButton("Annuler")
        buttons.addButton(self.ok_button, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(cancel, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        cancel.setDefault(True)
        lay.addWidget(buttons)
        if self.input is not None:
            self.ok_button.setEnabled(False)
            self.input.textChanged.connect(self._check_word)
            self.input.setFocus()
        else:
            cancel.setFocus()

    def _check_word(self, text: str) -> None:
        self.ok_button.setEnabled(text.strip().upper() == self.word)


def ask_confirmation(parent, command_text: str, level: RiskLevel, title: str = "", risks: str = "",
                     word: str | None = None) -> bool:
    """True si l'exécution est autorisée. Aucune fenêtre pour Information et Standard."""
    if confirmation_for(level) == Confirmation.NONE:
        return True
    return ConfirmDialog(command_text, level, title, risks, parent, word).exec() == QDialog.DialogCode.Accepted


def ask_admin_choice(parent, cmd_name: str) -> str:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Droits administrateur nécessaires")
    box.setText(f"« {cmd_name} » nécessite les droits administrateur.")
    box.setInformativeText("Windows Command Center n'est pas lancé en tant qu'administrateur : la commande "
                           "risque d'échouer avec « Accès refusé ». Que voulez-vous faire ?")
    relaunch = box.addButton("Relancer en administrateur", QMessageBox.ButtonRole.AcceptRole)
    console = box.addButton("Console administrateur", QMessageBox.ButtonRole.ActionRole)
    anyway = box.addButton("Exécuter quand même", QMessageBox.ButtonRole.ActionRole)
    cancel = box.addButton("Annuler", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel)
    box.exec()
    return {relaunch: ADMIN_RELAUNCH, console: ADMIN_CONSOLE, anyway: ADMIN_ANYWAY}.get(box.clickedButton(), ADMIN_CANCEL)


def info(parent, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)


def warn(parent, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


def ask_yes_no(parent, title: str, text: str) -> bool:
    return QMessageBox.question(parent, title, text) == QMessageBox.StandardButton.Yes


class CommandDetailDialog(QDialog):
    """Fiche détaillée d'une commande (les 15 éléments du cahier des charges)."""

    action_requested = Signal(str, object)  # "run", "terminal", "favorite", "console"

    def __init__(self, cmd, availability=None, is_favorite: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cmd = cmd
        self.is_favorite = is_favorite
        self.setWindowTitle(f"{cmd.name} — Fiche")
        self.resize(760, 720)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(22, 18, 22, 10)
        lay.setSpacing(10)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        title = QLabel(cmd.name)                                                    # 1. nom
        title.setObjectName("PageTitle")
        title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(title)
        badges = QHBoxLayout()
        badges.addWidget(badge(cmd.type_label, theme.TEXT_DIM, "Type de commande"))     # 13. type
        badges.addWidget(risk_badge(cmd.effective_risk))
        badges.addWidget(badge(category_label(cmd.category), theme.ACCENT, "Catégorie"))  # 12. catégorie
        if cmd.interactive:
            badges.addWidget(badge("Console séparée", theme.ACCENT, "Demande une saisie au clavier"))
        badges.addStretch(1)
        lay.addLayout(badges)

        short = QLabel(cmd.short_description)                                        # 2. description courte
        short.setWordWrap(True)
        short.setStyleSheet("font-size: 11pt;")
        lay.addWidget(short)

        if availability is not None and availability.reason:
            color = theme.ERROR if not availability.available else theme.WARNING
            msg = QLabel(("<b>Indisponible sur ce PC :</b> " if not availability.available else "") +
                         html.escape(availability.reason))
            msg.setWordWrap(True)
            msg.setStyleSheet(f"color: {color}; background: {rgba(color, 0.12)}; border: 1px solid {rgba(color, 0.35)}; "
                              "border-radius: 6px; padding: 8px;")
            lay.addWidget(msg)

        self._section(lay, "Description", cmd.description)                           # 3. description technique
        self._code(lay, "Syntaxe", cmd.syntax)                                        # 4. syntaxe
        if cmd.parameters:                                                            # 5-6. paramètres
            rows = "".join(f"<tr><td style='padding:3px 14px 3px 0; white-space:nowrap; font-family:\"{theme.mono_font_family()}\";'>"
                           f"<b>{html.escape(p.name)}</b></td><td style='padding:3px 0;'>{html.escape(p.description)}</td></tr>"
                           for p in cmd.parameters)
            self._section(lay, "Paramètres", f"<table>{rows}</table>", rich=True)
        self._code(lay, "Exemple", cmd.example)                                       # 7. exemple
        self._section(lay, "Résultat attendu", cmd.expected_result)                   # 8. résultat attendu

        form = QFormLayout()
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(6)
        priv = QLabel(cmd.privilege_label)                                            # 9. privilège
        if cmd.privilege == "admin":
            priv.setStyleSheet(f"color: {theme.WARNING};")
        form.addRow(self._field("Privilège requis"), priv)
        compat = cmd.compatibility_label + (f" — {cmd.compatibility_notes}" if cmd.compatibility_notes else "")
        form.addRow(self._field("Compatibilité"), self._wrap(compat))                 # 10. compatibilité
        if cmd.editions:
            form.addRow(self._field("Éditions"), self._wrap(", ".join(cmd.editions)))
        if cmd.optional_feature:
            form.addRow(self._field("Fonctionnalité"), self._wrap(cmd.optional_feature))
        if cmd.environment == "winre":
            form.addRow(self._field("Environnement"), self._wrap("Environnement de récupération Windows (WinRE)"))
        form.addRow(self._field("Niveau de risque"), self._wrap(f"{cmd.effective_risk.label} — {cmd.effective_risk.explanation}"))
        others = [category_label(c) for c in cmd.categories[1:]]
        if others:
            form.addRow(self._field("Aussi dans"), self._wrap(", ".join(others)))
        lay.addLayout(form)
        self._section(lay, "Risques et précautions", cmd.risks)                       # 11. risques
        if cmd.needs_input:
            note = QLabel("Cette commande contient des paramètres entre &lt; &gt; à remplacer : "
                          "« Exécuter » la place dans le terminal pour que vous la complétiez.")
            note.setWordWrap(True)
            note.setStyleSheet(f"color: {theme.ACCENT};")
            lay.addWidget(note)
        lay.addStretch(1)

        # Boutons : 14. Copier, 15. Exécuter, + Favoris, Terminal
        bar = QHBoxLayout()
        bar.setContentsMargins(22, 10, 22, 16)
        unavailable = availability is not None and not availability.available
        run_text = "Compléter dans le terminal" if cmd.needs_input else (
            "Ouvrir dans une console" if cmd.interactive else ("Ouvrir" if cmd.type == "gui" else "Exécuter"))
        self.run_button = QPushButton(theme.icon("run", "white"), run_text)
        self.run_button.setObjectName("Danger" if cmd.effective_risk >= RiskLevel.DESTRUCTIVE else "Primary")
        self.run_button.setEnabled(not unavailable)
        self.run_button.setToolTip("Indisponible sur ce PC" if unavailable else "Exécuter la commande")
        self.run_button.clicked.connect(lambda: self._emit("run"))
        self.copy_button = QPushButton(theme.icon("copy"), "Copier")
        self.copy_button.setToolTip("Copier la commande dans le Presse-papiers")
        self.copy_button.clicked.connect(self._copy)
        self.term_button = QPushButton(theme.icon("terminal"), "Envoyer au terminal")
        self.term_button.setToolTip("Placer la commande dans le terminal intégré pour la modifier")
        self.term_button.clicked.connect(lambda: self._emit("terminal"))
        self.fav_button = QPushButton()
        self._update_fav_button()
        self.fav_button.clicked.connect(self._toggle_fav)
        close = QPushButton("Fermer")
        close.clicked.connect(self.reject)
        for b in (self.run_button, self.copy_button, self.term_button, self.fav_button):
            bar.addWidget(b)
        bar.addStretch(1)
        bar.addWidget(close)
        outer.addLayout(bar)

    # -- construction --
    @staticmethod
    def _field(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    @staticmethod
    def _wrap(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return lbl

    def _section(self, lay, title: str, text: str, rich: bool = False) -> None:
        lay.addWidget(self._field(title))
        lbl = QLabel(text if rich else html.escape(text).replace("\n", "<br>"))
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(lbl)

    def _code(self, lay, title: str, text: str) -> None:
        lay.addWidget(self._field(title))
        lbl = QLabel(html.escape(text).replace("\n", "<br>"))
        lbl.setObjectName("CodeBlock")
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lbl.setStyleSheet(f"font-family: '{theme.mono_font_family()}';")
        lay.addWidget(lbl)

    # -- actions --
    def _emit(self, action: str) -> None:
        self.action_requested.emit(action, self.cmd)
        if action in ("run", "terminal"):
            self.accept()

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.cmd.command)
        self.copy_button.setText("Copié !")

    def _toggle_fav(self) -> None:
        self.action_requested.emit("favorite", self.cmd)
        self.is_favorite = not self.is_favorite
        self._update_fav_button()

    def _update_fav_button(self) -> None:
        if self.is_favorite:
            self.fav_button.setIcon(theme.icon("star_filled", theme.WARNING))
            self.fav_button.setText("Retirer des favoris")
        else:
            self.fav_button.setIcon(theme.icon("star"))
            self.fav_button.setText("Ajouter aux favoris")


class CustomCommandDialog(QDialog):
    """Création / modification d'une commande personnelle."""

    def __init__(self, categories: list[dict], data: dict | None = None, current_category: str = "default",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        data = data or {}
        self.setWindowTitle("Modifier la commande personnelle" if data else "Nouvelle commande personnelle")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(data.get("name", ""))
        self.name.setPlaceholderText("Nom affiché sur la carte")
        self.type = QComboBox()
        for key, text in (("cmd", "CMD"), ("powershell", "PowerShell"), ("gui", "Outil Windows (ouvrir)"),
                          ("diskpart", "Script DISKPART")):
            self.type.addItem(text, key)
        self.type.setCurrentIndex(max(0, self.type.findData(data.get("type", "cmd"))))
        self.command = QPlainTextEdit(data.get("command", ""))
        self.command.setPlaceholderText("Commande exacte (utilisez <paramètre> pour une valeur à compléter)")
        self.command.setFixedHeight(80)
        self.command.setStyleSheet(f"font-family: '{theme.mono_font_family()}';")
        self.short = QLineEdit(data.get("short_description", ""))
        self.short.setPlaceholderText("Info-bulle")
        self.description = QPlainTextEdit(data.get("description", ""))
        self.description.setFixedHeight(80)
        self.risk = QComboBox()
        for level in RiskLevel:
            self.risk.addItem(level.label, level.key)
        self.risk.setCurrentIndex(max(0, self.risk.findData(data.get("risk", "standard"))))
        self.category = QComboBox()
        for c in categories:
            self.category.addItem(c["name"], c["id"])
        self.category.setCurrentIndex(max(0, self.category.findData(current_category)))
        form.addRow("Nom", self.name)
        form.addRow("Type", self.type)
        form.addRow("Commande", self.command)
        form.addRow("Description courte", self.short)
        form.addRow("Description", self.description)
        form.addRow("Niveau de risque", self.risk)
        form.addRow("Catégorie de favoris", self.category)
        lay.addLayout(form)
        note = QLabel("Le niveau de risque effectif ne sera jamais inférieur à celui détecté automatiquement.")
        note.setProperty("class", "dim")
        note.setWordWrap(True)
        lay.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Enregistrer")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Annuler")
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self._id = data.get("id")

    def _validate(self) -> None:
        if not self.name.text().strip() or not self.command.toPlainText().strip():
            warn(self, "Champs obligatoires", "Le nom et la commande sont obligatoires.")
            return
        self.accept()

    def result_data(self) -> tuple[dict, str]:
        data = {
            "name": self.name.text().strip(),
            "type": self.type.currentData(),
            "command": self.command.toPlainText().strip(),
            "short_description": self.short.text().strip(),
            "description": self.description.toPlainText().strip(),
            "risk": self.risk.currentData(),
        }
        if self._id:
            data["id"] = self._id
        return data, self.category.currentData()


class Separator(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setFrameShape(QFrame.Shape.HLine)
        self.setStyleSheet(f"color: {theme.BORDER};")
