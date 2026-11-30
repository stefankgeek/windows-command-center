"""Terminal intégré : exécution CMD / PowerShell / DISKPART en temps réel (QProcess), historique,
copie, effacement, arrêt, export TXT, ouverture dans une console externe."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QToolButton, QVBoxLayout, QWidget)

from src import paths
from src.elevation import open_console
from src.executor import CommandRunner, Shell
from src.logger import get_logger
from src.security import RiskLevel, classify_text
from ui import dialogs, theme

log = get_logger("terminal")
PLACEHOLDER = re.compile(r"<[^\s<>](?:[^<>\r\n]{0,60}[^\s<>])?>")
SHELLS = ((Shell.POWERSHELL, "PowerShell"), (Shell.CMD, "CMD"), (Shell.DISKPART, "DISKPART (script)"))


class CommandInput(QPlainTextEdit):
    """Zone de saisie : Entrée exécute, Maj+Entrée ajoute une ligne, Haut/Bas parcourent l'historique."""

    submitted = Signal()
    history_prev = Signal()
    history_next = Signal()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key, mods = event.key(), event.modifiers()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (mods & Qt.KeyboardModifier.ShiftModifier):
            self.submitted.emit()
            return
        cursor = self.textCursor()
        if key == Qt.Key.Key_Up and cursor.blockNumber() == 0:
            self.history_prev.emit()
            return
        if key == Qt.Key.Key_Down and cursor.blockNumber() == self.blockCount() - 1:
            self.history_next.emit()
            return
        super().keyPressEvent(event)


class TerminalWidget(QFrame):
    command_finished = Signal(str, str, int)   # commande, shell, code de sortie
    running_changed = Signal(bool)

    def __init__(self, store, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self.setObjectName("Terminal")
        self.runner = CommandRunner(self)
        self.runner.started.connect(lambda _c: self._set_running(True))
        self.runner.output.connect(lambda t: self._write(t, theme.TEXT))
        self.runner.error_output.connect(lambda t: self._write(t, theme.ERROR))
        self.runner.finished.connect(self._on_finished)
        self.runner.failed.connect(self._on_failed)
        self._current: tuple[str, str, str | None] | None = None   # commande, shell, id catalogue
        self._history_pos: int | None = None
        self._last_char_was_cr = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        title = QLabel("Terminal")
        title.setStyleSheet("font-weight: 600; background: transparent;")
        bar.addWidget(title)
        self.status = QLabel("Prêt")
        self.status.setStyleSheet(f"color: {theme.TEXT_DIM}; background: transparent;")
        bar.addWidget(self.status, 1)
        self.copy_button = self._tool("copy", "Copier la sortie (ou la sélection)", self.copy_output)
        self.clear_button = self._tool("clear", "Effacer la console", self.clear)
        self.export_button = self._tool("export", "Exporter la sortie dans un fichier TXT", self.export_txt)
        self.console_button = self._tool("open", "Ouvrir la commande saisie dans une console Windows séparée", self.open_in_console)
        for b in (self.copy_button, self.clear_button, self.export_button, self.console_button):
            bar.addWidget(b)
        lay.addLayout(bar)

        self.output = QPlainTextEdit()
        self.output.setObjectName("TerminalOutput")
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(20000)
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.output.setUndoRedoEnabled(False)
        self.output.setAccessibleName("Sortie du terminal")
        lay.addWidget(self.output, 1)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.shell_combo = QComboBox()
        for shell, text in SHELLS:
            self.shell_combo.addItem(text, shell.value)
        self.shell_combo.setToolTip("Interpréteur utilisé pour la commande saisie")
        self.shell_combo.setCurrentIndex(max(0, self.shell_combo.findData(store.get("default_shell"))))
        row.addWidget(self.shell_combo)
        self.input = CommandInput()
        self.input.setObjectName("TerminalInput")
        self.input.setPlaceholderText("Tapez une commande puis Entrée (Maj+Entrée : nouvelle ligne, ↑/↓ : historique)")
        self.input.setFixedHeight(40)
        self.input.setAccessibleName("Commande à exécuter")
        self.input.submitted.connect(self.run_input)
        self.input.history_prev.connect(lambda: self._browse_history(-1))
        self.input.history_next.connect(lambda: self._browse_history(1))
        row.addWidget(self.input, 1)
        self.run_button = QPushButton(theme.icon("run", "white"), "Exécuter")
        self.run_button.setObjectName("Primary")
        self.run_button.setToolTip("Exécuter la commande saisie (Entrée)")
        self.run_button.clicked.connect(self.run_input)
        self.stop_button = QPushButton(theme.icon("stop", theme.ERROR), "Arrêter")
        self.stop_button.setToolTip("Interrompre la commande en cours (et ses processus enfants)")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop)
        row.addWidget(self.run_button)
        row.addWidget(self.stop_button)
        lay.addLayout(row)
        self.apply_font_size(store.get("terminal_font_size"))
        self._write("Windows Command Center — terminal intégré. Les commandes sensibles et destructives "
                    "demandent toujours une confirmation.\n", theme.TEXT_DIM)

    # --- utilitaires ---------------------------------------------------------------
    def _tool(self, glyph: str, tip: str, slot) -> QToolButton:
        b = QToolButton()
        b.setIcon(theme.icon(glyph))
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.clicked.connect(slot)
        return b

    def apply_font_size(self, size: int) -> None:
        font = QFont(theme.mono_font_family())
        font.setPointSize(int(size or 10))
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.output.setFont(font)
        self.input.setFont(font)

    @property
    def shell(self) -> Shell:
        return Shell(self.shell_combo.currentData())

    def is_running(self) -> bool:
        return self.runner.is_running()

    def _set_running(self, running: bool) -> None:
        self.run_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self.status.setText("Exécution en cours…" if running else self.status.text())
        self.running_changed.emit(running)

    def _write(self, text: str, color: str) -> None:
        """Ajoute du texte en fin de console ; un « \\r » seul revient en début de ligne (progression)."""
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        text = text.replace("\r\n", "\n")
        if self._last_char_was_cr and text.startswith("\n"):
            text = text[1:]
        self._last_char_was_cr = text.endswith("\r")
        parts = text.split("\r")
        for i, part in enumerate(parts):
            if i > 0:   # retour chariot : on efface la ligne courante
                cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
            if part:
                cursor.insertText(part, fmt)
        self.output.setTextCursor(cursor)
        self.output.ensureCursorVisible()

    def _ensure_newline(self) -> None:
        if self.output.toPlainText() and not self.output.toPlainText().endswith("\n"):
            self._write("\n", theme.TEXT)

    # --- saisie et historique -----------------------------------------------------------
    def set_input(self, command: str, shell: Shell | str | None = None, select_placeholder: bool = True) -> None:
        if shell is not None:
            idx = self.shell_combo.findData(Shell(shell).value)
            if idx >= 0:
                self.shell_combo.setCurrentIndex(idx)
        self.input.setPlainText(command)
        self.input.setFixedHeight(40 if "\n" not in command else min(140, 24 + 18 * (command.count("\n") + 1)))
        self.input.setFocus()
        cursor = self.input.textCursor()
        m = PLACEHOLDER.search(command) if select_placeholder else None
        if m:
            cursor.setPosition(m.start())
            cursor.setPosition(m.end(), QTextCursor.MoveMode.KeepAnchor)
        else:
            cursor.movePosition(QTextCursor.MoveOperation.End)
        self.input.setTextCursor(cursor)

    def _browse_history(self, step: int) -> None:
        commands = [h["command"] for h in self.store.history]
        if not commands:
            return
        if self._history_pos is None:
            self._history_pos = len(commands)
        self._history_pos = max(0, min(len(commands), self._history_pos + step))
        text = commands[self._history_pos] if self._history_pos < len(commands) else ""
        entry = self.store.history[self._history_pos] if self._history_pos < len(commands) else None
        self.set_input(text, entry.get("shell") if entry else None, select_placeholder=False)

    # --- exécution ------------------------------------------------------------------
    def run_input(self) -> None:
        command = self.input.toPlainText().strip()
        if not command:
            return
        if PLACEHOLDER.search(command):
            dialogs.warn(self, "Paramètre à compléter",
                         "La commande contient encore un paramètre entre < > (par exemple <NomService>). "
                         "Remplacez-le par une valeur réelle avant d'exécuter.")
            self.set_input(command)
            return
        level = classify_text(command)
        if self.shell == Shell.DISKPART:
            level = max(level, RiskLevel.SENSITIVE)  # un script DISKPART est toujours confirmé
        word = "DISKPART" if self.shell == Shell.DISKPART else None
        if not dialogs.ask_confirmation(self, command, level, word=word):
            self._write(f"Exécution annulée : {command}\n", theme.TEXT_DIM)
            return
        if self.execute(command, self.shell, confirmed=True):
            self.input.clear()
            self.input.setFixedHeight(40)
            self._history_pos = None

    def execute(self, command: str, shell: Shell | str, *, confirmed: bool, declared_risk: RiskLevel = RiskLevel.INFORMATION,
                command_id: str | None = None) -> bool:
        """Lance une commande (la confirmation doit déjà avoir été obtenue). Retourne True si elle a démarré."""
        shell = Shell(shell)
        if self.is_running():
            dialogs.warn(self, "Commande en cours", "Une commande est déjà en cours d'exécution. "
                                                   "Attendez sa fin ou cliquez sur « Arrêter ».")
            return False
        self._ensure_newline()
        prompt = {"cmd": "C:\\>", "powershell": "PS>", "diskpart": "DISKPART>"}[shell.value]
        first, *rest = command.splitlines() or [command]
        self._write(f"{prompt} {first}\n" + "".join(f"{' ' * len(prompt)} {line}\n" for line in rest), theme.ACCENT)
        self._current = (command, shell.value, command_id)
        timeout = int(self.store.get("command_timeout_s") or 0) * 1000 or None
        started = self.runner.run(command, shell, confirmed=confirmed, declared_risk=declared_risk, timeout_ms=timeout)
        if not started:
            self._current = None
        return started

    def stop(self) -> None:
        if self.is_running():
            self.status.setText("Arrêt demandé…")
            self.runner.stop()

    def _on_finished(self, code: int, label: str) -> None:
        self._ensure_newline()
        color = theme.OK if code == 0 else theme.WARNING if "Interrompue" in label else theme.ERROR
        self._write(f"— {label}\n", color)
        self.status.setText(label)
        self._set_running(False)
        if self._current:
            command, shell, command_id = self._current
            self.store.add_history(command, shell, code, command_id)
            self.command_finished.emit(command, shell, code)
        self._current = None

    def _on_failed(self, message: str) -> None:
        self._ensure_newline()
        self._write(f"✖ {message}\n", theme.ERROR)
        self.status.setText(message)
        self._set_running(False)
        self._current = None

    # --- boutons ---------------------------------------------------------------------
    def copy_output(self) -> None:
        selected = self.output.textCursor().selectedText().replace("\u2029", "\n")
        QGuiApplication.clipboard().setText(selected or self.output.toPlainText())
        self.status.setText("Sortie copiée dans le Presse-papiers")

    def clear(self) -> None:
        self.output.clear()
        self._last_char_was_cr = False
        self.status.setText("Console effacée")

    def export_txt(self, path: str | None = None) -> Path | None:
        if path is None:
            default = paths.exports_dir() / f"terminal_{datetime.now():%Y%m%d_%H%M%S}.txt"
            path, _ = QFileDialog.getSaveFileName(self, "Exporter la sortie", str(default), "Fichier texte (*.txt)")
            if not path:
                return None
        target = Path(path)
        target.write_text(self.output.toPlainText(), encoding="utf-8")
        self.status.setText(f"Sortie exportée : {target}")
        log.info("Sortie du terminal exportée vers %s", target)
        return target

    def open_in_console(self) -> None:
        command = self.input.toPlainText().strip()
        if self.shell == Shell.DISKPART:
            dialogs.info(self, "Console", "Les scripts DISKPART s'exécutent dans le terminal intégré.")
            return
        if command and PLACEHOLDER.search(command):
            dialogs.warn(self, "Paramètre à compléter", "Remplacez d'abord les paramètres entre < >.")
            return
        if command and not dialogs.ask_confirmation(self, command, classify_text(command)):
            return
        if not open_console(command, self.shell):
            dialogs.warn(self, "Console", "Impossible d'ouvrir une console.")
