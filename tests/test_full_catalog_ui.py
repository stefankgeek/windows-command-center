"""Étape 4 : contrôles exhaustifs sur tout le catalogue et robustesse de l'interface."""
from pathlib import Path

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

import ui.main_window as mw
from src import paths
from src.catalog import load_catalog
from src.executor import CommandRunner, Shell, split_program
from src.security import RiskLevel
from src.settings import UserStore
from src.system_info import find_executable
from ui import dialogs, theme
from ui.dialogs import ADMIN_ANYWAY, CommandDetailDialog
from ui.main_window import MainWindow
from tests.test_ui import FakeDetector

FIX = Path(__file__).parent / "fixtures"
URI_SCHEMES = ("ms-settings:", "windowsdefender:")


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(paths.data_dir())


@pytest.fixture
def recorder(monkeypatch):
    rec = {"confirm": [], "console": [], "gui": [], "warn": []}

    def confirm(parent, text, level, title="", risks="", word=None):
        rec["confirm"].append(level)
        return level < RiskLevel.SENSITIVE   # on refuse tout ce qui demande une confirmation

    monkeypatch.setattr(dialogs, "ask_confirmation", confirm)
    monkeypatch.setattr(dialogs, "ask_admin_choice", lambda p, n: ADMIN_ANYWAY)
    monkeypatch.setattr(dialogs, "warn", lambda p, t, m: rec["warn"].append(m))
    monkeypatch.setattr(dialogs, "info", lambda p, t, m: None)
    monkeypatch.setattr(mw, "open_console", lambda *a, **k: rec["console"].append(a) or True)
    monkeypatch.setattr(mw, "launch_gui", lambda c: rec["gui"].append(c) or (True, "ouvert"))
    return rec


@pytest.fixture
def window(qtbot, catalog, recorder):
    QApplication.instance().setStyleSheet(theme.stylesheet(10))
    w = MainWindow(UserStore(), catalog, FakeDetector())
    qtbot.addWidget(w)
    yield w
    if w.terminal.is_running():
        w.terminal.runner.stop()
        w.terminal.runner.wait(5000)


def test_every_command_has_card_and_detail(qtbot, window, catalog):
    for cmd in catalog.all():
        card = window.make_card(cmd)
        assert card.toolTip()
        dlg = CommandDetailDialog(cmd, window.availability(cmd), False, window)
        assert dlg.windowTitle().startswith(cmd.name)
        dlg.deleteLater()
        card.deleteLater()


def test_every_graphical_tool_resolves_to_a_program(catalog):
    missing = []
    for cmd in catalog.all():
        if cmd.type != "gui" or cmd.command.startswith(URI_SCHEMES) or cmd.editions:
            continue
        program, params = split_program(cmd.command)
        targets = [program] + [p for p in params.split() if p.lower().endswith((".cpl", ".msc"))]
        missing += [f"{cmd.id}: {t}" for t in targets if not find_executable(t)]
    assert not missing, missing


def test_quick_access_targets_exist_and_avoid_bare_cpl():
    """Un .cpl lancé directement échoue si son association est absente : toujours passer par control."""
    from ui.pages import QUICK_ACCESS
    for _name, target, _glyph in QUICK_ACCESS:
        if target.startswith("__"):
            continue
        program, params = split_program(target)
        assert not program.lower().endswith(".cpl"), target
        assert find_executable(program), target
        for p in params.split():
            if p.lower().endswith((".cpl", ".msc")):
                assert find_executable(p), target
    graphical = [c for c in load_catalog(paths.data_dir()).all() if c.type == "gui"]
    assert not [c.id for c in graphical if split_program(c.command)[0].lower().endswith(".cpl")]


def test_no_sensitive_command_runs_without_confirmation(window, catalog, recorder):
    risky = [c for c in catalog.all() if c.effective_risk >= RiskLevel.SENSITIVE and not c.needs_input]
    assert len(risky) > 40
    for cmd in risky:
        before = len(recorder["confirm"])
        result = window.execute_command(cmd)
        avail = window.availability(cmd)
        if not avail.available:
            assert result is False
            continue
        assert result is False, cmd.id
        assert len(recorder["confirm"]) == before + 1 and recorder["confirm"][-1] >= RiskLevel.SENSITIVE, cmd.id
        assert not window.terminal.is_running(), cmd.id
    assert recorder["console"] == [] and recorder["gui"] == []


def test_executor_refuses_every_unconfirmed_risky_command(qtbot, catalog):
    runner = CommandRunner()
    refused = []
    runner.failed.connect(refused.append)
    risky = [c for c in catalog.all() if c.effective_risk >= RiskLevel.SENSITIVE and c.type in ("cmd", "powershell", "diskpart")]
    for cmd in risky:
        shell = {"cmd": Shell.CMD, "powershell": Shell.POWERSHELL, "diskpart": Shell.DISKPART}[cmd.type]
        assert runner.run(cmd.command, shell, declared_risk=cmd.effective_risk) is False, cmd.id
        assert not runner.is_running()
    assert len(refused) == len(risky)


def test_information_commands_open_without_confirmation(window, catalog, recorder):
    assert window.execute_command(catalog.get("gui.compmgmt"))
    assert recorder["gui"] == ["compmgmt.msc"]
    assert window.execute_command(catalog.get("cmd.choice"))   # interactive : console externe
    assert recorder["console"] and recorder["console"][0][0] == catalog.get("cmd.choice").command
    assert all(level < RiskLevel.SENSITIVE for level in recorder["confirm"])  # aucune fenêtre de confirmation
    assert not window.terminal.is_running()


def test_app_starts_with_broken_catalog(qtbot, recorder):
    bad = load_catalog(FIX / "catalog_bad")
    w = MainWindow(UserStore(), bad, FakeDetector())
    qtbot.addWidget(w)
    assert "problème" in w.status_label.text()
    for row in range(w.sidebar.count()):
        w.sidebar.setCurrentRow(row)


def test_unknown_command_reports_error(qtbot, window):
    term = window.terminal
    with qtbot.waitSignal(term.runner.finished, timeout=20000) as blocker:
        assert term.execute("commande-inexistante-wcc", Shell.CMD, confirmed=True)
    assert blocker.args[0] != 0
    assert "commande-inexistante-wcc" in term.output.toPlainText()


def test_huge_output_does_not_freeze(qtbot, window):
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start(100)
    term = window.terminal
    with qtbot.waitSignal(term.runner.finished, timeout=120000):
        assert term.execute("1..40000 | ForEach-Object { \"ligne $_\" }", Shell.POWERSHELL, confirmed=True)
    timer.stop()
    assert term.output.document().blockCount() <= 20000          # limite mémoire respectée
    assert "ligne 40000" in term.output.toPlainText()
    assert len(ticks) >= 3, "la boucle d'événements a été bloquée"
