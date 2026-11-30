"""Tests de l'interface (pytest-qt). Les fenêtres modales sont remplacées par des fonctions de test."""
import random

import pytest
from PySide6.QtCore import QObject, QTimer, SIGNAL, Signal
from PySide6.QtWidgets import QAbstractButton, QApplication

from src import paths
from src.catalog import load_catalog
from src.categories import CATEGORIES
from src.security import RiskLevel
from src.settings import UserStore
from src.system_info import detect_basic
from ui import dialogs, theme
from ui.dialogs import ADMIN_CANCEL, CommandDetailDialog, ConfirmDialog
from ui.main_window import MainWindow
from ui.pages import CategoryPage
from ui.widgets import CommandCard


class FakeDetector(QObject):
    basic_ready = Signal(object)
    powershell_ready = Signal(object)
    dashboard_ready = Signal(dict)
    error = Signal(str)

    def __init__(self):
        super().__init__()
        self.info = detect_basic()
        self.refreshes = 0

    def start(self):
        self.basic_ready.emit(self.info)

    def refresh_dashboard(self):
        self.refreshes += 1


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(paths.data_dir())


@pytest.fixture
def calls(monkeypatch):
    """Enregistre les appels aux fenêtres modales ; par défaut on refuse tout."""
    log = {"confirm": [], "warn": [], "info": [], "admin": []}
    answer = {"confirm": False, "admin": ADMIN_CANCEL, "yes_no": False}

    def fake_confirm(parent, command_text, level, title="", risks="", word=None):
        log["confirm"].append((command_text, level))
        return answer["confirm"] if level >= RiskLevel.SENSITIVE else True

    monkeypatch.setattr(dialogs, "ask_confirmation", fake_confirm)
    monkeypatch.setattr(dialogs, "warn", lambda p, t, m: log["warn"].append(m))
    monkeypatch.setattr(dialogs, "info", lambda p, t, m: log["info"].append(m))
    monkeypatch.setattr(dialogs, "ask_admin_choice", lambda p, n: (log["admin"].append(n), answer["admin"])[1])
    monkeypatch.setattr(dialogs, "ask_yes_no", lambda p, t, m: answer["yes_no"])
    log["answer"] = answer
    return log


@pytest.fixture
def window(qtbot, catalog, calls):
    QApplication.instance().setStyleSheet(theme.stylesheet(10))
    w = MainWindow(UserStore(), catalog, FakeDetector())
    qtbot.addWidget(w)
    w.show()
    yield w
    if w.terminal.is_running():
        w.terminal.runner.stop()
        w.terminal.runner.wait(5000)


def run_and_wait(qtbot, window, fn):
    with qtbot.waitSignal(window.terminal.runner.finished, timeout=30000):
        assert fn()


def test_all_pages_open_and_cards_match_catalog(window, catalog):
    for row, cat in enumerate(CATEGORIES):
        window.sidebar.setCurrentRow(row)
        page = window.stack.currentWidget()
        assert page is window.page(cat.id)
        if isinstance(page, CategoryPage):
            assert len(page.grid.cards) == len(catalog.by_category(cat.id)) > 0


def test_every_button_is_wired(window):
    for row in range(window.sidebar.count()):
        window.sidebar.setCurrentRow(row)
    unwired = []
    for btn in window.findChildren(QAbstractButton):
        if btn.objectName().startswith("qt_") or not btn.isVisibleTo(window) and btn is not window.admin_button:
            continue
        receivers = btn.receivers(SIGNAL("clicked()")) + btn.receivers(SIGNAL("clicked(bool)")) + btn.receivers(SIGNAL("toggled(bool)"))
        if receivers == 0 and btn.text() not in ("",) or (receivers == 0 and btn.toolTip()):
            unwired.append(btn.text() or btn.toolTip())
    assert not unwired, unwired


def test_every_card_has_tooltip(window):
    for cat in CATEGORIES:
        page = window.page(cat.id)
        if isinstance(page, CategoryPage):
            for card in page.grid.cards:
                assert card.cmd.short_description in card.toolTip().replace("&#x27;", "'").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def test_detail_dialog_for_many_commands(qtbot, window, catalog):
    sample = random.Random(1).sample(catalog.all(), 60) + [catalog.get("rep.bootrec-fixmbr")]
    for cmd in sample:
        avail = window.availability(cmd)
        dlg = CommandDetailDialog(cmd, avail, False, window)
        qtbot.addWidget(dlg)
        assert dlg.run_button.isEnabled() == avail.available
        dlg.close()


def test_search_repair_windows(window):
    window.search.setText("réparer Windows")
    window.run_search()
    assert window.stack.currentWidget() is window.search_page
    ids = [c.cmd.id for c in window.search_page.grid.cards[:8]]
    assert "rep.sfc" in ids and "rep.dism-restorehealth" in ids
    window.search_filter.setCurrentIndex(window.search_filter.findData("powershell"))
    assert all(c.cmd.type == "powershell" for c in window.search_page.grid.cards)
    window.search.clear()
    window.run_search()                       # filtre PowerShell seul : toutes les commandes PowerShell
    assert window.stack.currentWidget() is window.search_page
    assert len(window.search_page.grid.cards) > 100
    window.search_filter.setCurrentIndex(window.search_filter.findData("all"))
    assert window.stack.currentWidget() is not window.search_page


def test_filter_menu_without_search_text(window, catalog):
    """Choisir CMD / PowerShell / Administration... dans le menu affiche les commandes, même sans texte."""
    window.show_category("network")
    assert window.search.text() == ""
    expected = {"cmd": lambda c: c.type in ("cmd", "diskpart"), "powershell": lambda c: c.type == "powershell",
                "admin": lambda c: c.privilege == "admin"}
    for filter_id, check in expected.items():
        window.search_filter.setCurrentIndex(window.search_filter.findData(filter_id))
        assert window.stack.currentWidget() is window.search_page
        cards = window.search_page.grid.cards
        assert len(cards) == sum(1 for c in catalog.all() if check(c)) > 0
        assert all(check(c.cmd) for c in cards)
    window.search_filter.setCurrentIndex(window.search_filter.findData("all"))   # retour à la page
    assert window.stack.currentWidget() is window.page("network")
    window.search_filter.setCurrentIndex(window.search_filter.findData("security"))
    window.show_category("disks")                                                # clic dans la barre latérale
    assert window.stack.currentWidget() is window.page("disks")
    assert window.search_filter.currentData() == "all"


def test_execute_information_command(qtbot, window, catalog, calls):
    run_and_wait(qtbot, window, lambda: window.execute_command(catalog.get("cmd.ver")))
    assert "Windows" in window.terminal.output.toPlainText()
    assert window.store.history[-1]["command_id"] == "cmd.ver"


def test_destructive_command_never_runs_without_confirmation(qtbot, window, catalog, calls):
    cmd = catalog.get("users.cmdkey-delete")  # destructive mais avec paramètre -> terminal
    assert window.execute_command(cmd) is False
    assert window.terminal.input.toPlainText() == cmd.command
    cmd = catalog.get("rep.bcdedit-normal")    # destructive, admin
    calls["answer"]["admin"] = "anyway"
    assert window.execute_command(cmd) is False
    assert calls["confirm"][-1][1] == RiskLevel.DESTRUCTIVE
    assert not window.terminal.is_running()


def test_needs_input_goes_to_terminal(window, catalog):
    cmd = catalog.get("svc.sc-qc")
    assert window.execute_command(cmd) is False
    assert window.terminal.input.toPlainText() == "sc qc <NomService>"
    assert window.terminal.input.textCursor().selectedText() == "<NomService>"
    assert not window.terminal.is_running()


def test_unavailable_command_is_refused(window, catalog, calls):
    assert window.execute_command(catalog.get("rep.bootrec-scanos")) is False
    assert "WinRE" in calls["warn"][-1]


def test_admin_command_asks_before_running(window, catalog, calls):
    if window.sysinfo.is_admin:
        pytest.skip("session administrateur")
    assert window.execute_command(catalog.get("rep.sfc-verify")) is False
    assert calls["admin"] == ["sfc /verifyonly"]
    assert not window.terminal.is_running()


def test_confirm_dialog_requires_typed_word(qtbot):
    dlg = ConfirmDialog("reg delete HKCU\\Software\\X /f", RiskLevel.DESTRUCTIVE)
    qtbot.addWidget(dlg)
    assert not dlg.ok_button.isEnabled()
    dlg.input.setText("re")
    assert not dlg.ok_button.isEnabled()
    dlg.input.setText("reg")
    assert dlg.ok_button.isEnabled()
    sensitive = ConfirmDialog("sc stop Spooler", RiskLevel.SENSITIVE)
    qtbot.addWidget(sensitive)
    assert sensitive.input is None and sensitive.ok_button.isEnabled()


def test_terminal_typed_commands(qtbot, window, calls, tmp_path):
    term = window.terminal
    term.shell_combo.setCurrentIndex(term.shell_combo.findData("cmd"))
    term.set_input("rd /s /q C:\\wcc-inexistant")
    term.run_input()                                  # destructif refusé par la confirmation
    assert not term.is_running() and calls["confirm"][-1][1] == RiskLevel.DESTRUCTIVE
    assert "annulée" in term.output.toPlainText()
    term.set_input("echo bonjour-wcc")
    with qtbot.waitSignal(term.runner.finished, timeout=20000):
        term.run_input()
    assert "bonjour-wcc" in term.output.toPlainText()
    term.input.clear()
    term._browse_history(-1)
    assert term.input.toPlainText() == "echo bonjour-wcc"
    out = term.export_txt(str(tmp_path / "sortie.txt"))
    assert "bonjour-wcc" in out.read_text(encoding="utf-8")
    term.clear()
    assert term.output.toPlainText() == ""
    term.set_input("ping <hôte>")
    term.run_input()
    assert "paramètre" in calls["warn"][-1]


def test_ui_stays_responsive_and_stop_works(qtbot, window):
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start(50)
    assert window.terminal.execute("ping -n 20 127.0.0.1", "cmd", confirmed=True)
    qtbot.wait(1500)
    assert window.terminal.is_running() and window.terminal.stop_button.isEnabled()
    assert len(ticks) >= 15, "la boucle d'événements a été bloquée"
    with qtbot.waitSignal(window.terminal.runner.finished, timeout=10000):
        window.terminal.stop_button.click()
    assert "Interrompue" in window.terminal.output.toPlainText()
    timer.stop()


def test_favorites_flow(qtbot, window, catalog, calls, tmp_path):
    cmd = catalog.get("net.ipconfig-all")
    window.toggle_favorite(cmd)
    assert window.store.is_favorite(cmd.id)
    window.show_category("favorites")
    fav = window.page("favorites")
    assert [c.cmd.id for c in fav.grid.cards] == [cmd.id]
    cid = window.store.save_custom_command({"name": "Mon test", "type": "cmd", "command": "echo perso-wcc", "risk": "information"})
    window.store.add_favorite(cid)
    window.favorites_changed()
    custom_card = next(c for c in fav.grid.cards if c.cmd.id == cid)
    assert custom_card.cmd.is_custom
    run_and_wait(qtbot, window, lambda: window.execute_command(custom_card.cmd))
    assert "perso-wcc" in window.terminal.output.toPlainText()
    export = tmp_path / "fav.json"
    fav.export_favorites(str(export))
    window.toggle_favorite(cmd)
    assert not window.store.is_favorite(cmd.id)
    fav.import_favorites(str(export))
    assert window.store.is_favorite(cmd.id) and "1 favori" in calls["info"][-1]
    assert window.search_index().search("Mon test")[0].command.id == cid


def test_settings_and_unavailable_visibility(window):
    window.show_category("repair")
    page = window.page("repair")
    bootrec = [c for c in page.grid.cards if c.cmd.environment == "winre"]
    assert bootrec and all(not c.isHidden() for c in bootrec)
    settings = window.page("settings")
    settings.show_unavailable.setChecked(False)
    assert all(c.isHidden() for c in bootrec)
    settings.show_unavailable.setChecked(True)
    settings.font_size.setValue(11)
    assert "font-size: 11pt" in QApplication.instance().styleSheet()
    settings.font_size.setValue(10)


def test_dashboard_fills_tiles(window):
    dash = window.page("dashboard")
    dash.refresh_button.click()
    assert window.detector.refreshes == 1
    window.detector.dashboard_ready.emit({
        "computer": "PC-TEST", "cpu": "CPU test", "cpu_cores": 4, "cpu_threads": 8, "ram_total": 16 * 1024**3,
        "ram_free": 8 * 1024**3, "gpus": ["GPU test"], "disks": [{"drive": "C:", "size": 100 * 1024**3, "free": 50 * 1024**3}],
        "physical_disks": [], "ips": [{"address": "10.0.0.2", "interface": "Ethernet"}],
        "firewall": [{"profile": "Public", "enabled": False}], "defender": None, "uptime_seconds": 3700})
    assert dash.tiles["cpu"].value.text().startswith("CPU test")
    assert "50,0 Go libres" in dash.tiles["disks"].value.text()
    assert "Public" in dash.tiles["firewall"].value.text()
    assert dash.tiles["uptime"].value.text() == "1 h 01 min"
    assert dash.refresh_button.isEnabled()


def test_close_saves_geometry_and_restores(qtbot, window, catalog):
    window.resize(1111, 777)
    window.show_category("network")
    window.close()
    store = UserStore()
    assert store.get("window_geometry") and store.get("last_category") == "network"
    w2 = MainWindow(store, catalog, FakeDetector())
    qtbot.addWidget(w2)
    assert w2.width() == 1111


def test_card_context_actions(window, catalog):
    cmd = catalog.get("net.getmac")
    card = window.make_card(cmd)
    assert isinstance(card, CommandCard)
    card.action_requested.emit("copy", cmd)
    assert QApplication.clipboard().text() == cmd.command
    card.action_requested.emit("terminal", cmd)
    assert window.terminal.input.toPlainText() == cmd.command
