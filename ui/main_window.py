"""Fenêtre principale : barre latérale, recherche globale, pages, terminal intégré."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QPushButton, QSplitter, QStackedWidget, QVBoxLayout, QWidget)

from src import paths
from src.catalog import Command, load_catalog
from src.categories import CATEGORIES
from src.elevation import open_console, relaunch_as_admin
from src.executor import Shell, launch_gui
from src.logger import get_logger
from src.search import FILTERS, SearchIndex
from src.security import RiskLevel
from src.system_info import Availability, SystemDetector, check_availability
from src.version import APP_DISPLAY_NAME, __version__
from ui import dialogs, theme
from ui.dialogs import ADMIN_ANYWAY, ADMIN_CONSOLE, ADMIN_RELAUNCH, CommandDetailDialog
from ui.pages import CategoryPage, DashboardPage, FavoritesPage, SearchPage, SettingsPage
from ui.terminal import TerminalWidget
from ui.widgets import CommandCard

log = get_logger("ui")
SHELL_FOR_TYPE = {"cmd": Shell.CMD, "powershell": Shell.POWERSHELL, "diskpart": Shell.DISKPART}


class MainWindow(QMainWindow):
    def __init__(self, store, catalog=None, detector: SystemDetector | None = None) -> None:
        super().__init__()
        self.store = store
        self.catalog = catalog if catalog is not None else load_catalog(paths.data_dir())
        self.detector = detector or SystemDetector(self)
        self.sysinfo = self.detector.info
        self._index: SearchIndex | None = None
        self._pages: dict[str, QWidget] = {}
        self._detail: CommandDetailDialog | None = None
        self.setWindowTitle(f"{APP_DISPLAY_NAME} {__version__}" + (" — Administrateur" if self.sysinfo.is_admin else ""))
        self.setWindowIcon(theme.app_icon())
        self.setMinimumSize(QSize(980, 640))
        self._build()
        self._connect_detector()
        self._restore_geometry()
        self.sidebar.setCurrentRow(0)

    # ================================ construction ================================
    def _build(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = QListWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(230)
        self.sidebar.setIconSize(QSize(18, 18))
        counts = self.catalog.count_by_category()
        for cat in CATEGORIES:
            item = QListWidgetItem(theme.category_icon(cat.id), cat.label)
            item.setData(Qt.ItemDataRole.UserRole, cat.id)
            tip = f"{cat.label} — {counts.get(cat.id, 0)} commandes" if cat.holds_commands else cat.label
            item.setToolTip(tip)
            self.sidebar.addItem(item)
        self.sidebar.currentRowChanged.connect(self._on_sidebar)
        body.addWidget(self.sidebar)

        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.stack = QStackedWidget()
        self.splitter.addWidget(self.stack)
        self.terminal = TerminalWidget(self.store)
        self.terminal.command_finished.connect(lambda *_: self._refresh_recent())
        self.splitter.addWidget(self.terminal)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setCollapsible(0, False)
        self.splitter.setSizes([640, 230])
        body.addWidget(self.splitter, 1)
        root.addLayout(body, 1)
        self.setCentralWidget(central)

        self.search_page = SearchPage(self)
        self.stack.addWidget(self.search_page)

        sb = self.statusBar()
        self.status_label = QLabel()
        sb.addWidget(self.status_label, 1)
        self.ps_label = QLabel("Détection de PowerShell en cours…")
        sb.addPermanentWidget(self.ps_label)
        w = self.sysinfo.windows
        self.os_label = QLabel(f"{w.product_name} {w.display_version} (build {w.full_build}) — {self.sysinfo.architecture}")
        sb.addPermanentWidget(self.os_label)
        self.set_status(f"{len(self.catalog)} commandes chargées" +
                        (f" — {len(self.catalog.issues)} problème(s) dans le catalogue" if self.catalog.issues else ""))

        focus_search = QAction(self)
        focus_search.setShortcut(QKeySequence("Ctrl+F"))
        focus_search.triggered.connect(lambda: (self.search.setFocus(), self.search.selectAll()))
        self.addAction(focus_search)
        focus_term = QAction(self)
        focus_term.setShortcut(QKeySequence("Ctrl+T"))
        focus_term.triggered.connect(lambda: self.terminal.input.setFocus())
        self.addAction(focus_term)

    def _build_topbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("TopBar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(theme.category_icon("cmd", theme.ACCENT).pixmap(24, 24))
        lay.addWidget(logo)
        title = QLabel(APP_DISPLAY_NAME)
        title.setObjectName("AppTitle")
        lay.addWidget(title)
        lay.addSpacing(20)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher une commande, un besoin (ex. « réparer Windows », « adresse IP »)…  Ctrl+F")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(theme.icon("search", theme.TEXT_DIM), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setAccessibleName("Recherche globale")
        self.search.setMinimumWidth(320)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(250)
        self._search_timer.timeout.connect(self.run_search)
        self.search.textChanged.connect(lambda _t: self._search_timer.start())
        self.search.returnPressed.connect(self.run_search)
        lay.addWidget(self.search, 1)
        self.search_filter = QComboBox()
        for key, text in FILTERS.items():
            self.search_filter.addItem(text, key)
        self.search_filter.setToolTip("Afficher les commandes d'un type (CMD, PowerShell, Administration...).\n"
                                      "Combinable avec un mot dans la recherche.")
        self.search_filter.currentIndexChanged.connect(lambda _i: self.run_search())
        lay.addWidget(self.search_filter)
        self.admin_badge = QLabel("Administrateur" if self.sysinfo.is_admin else "Utilisateur standard")
        self.admin_badge.setObjectName("AdminBadge")
        self.admin_badge.setProperty("admin", "true" if self.sysinfo.is_admin else "false")
        self.admin_badge.setToolTip("Niveau de droits de Windows Command Center")
        lay.addWidget(self.admin_badge)
        self.admin_button = QPushButton(theme.icon("admin", theme.WARNING), "Relancer en administrateur")
        self.admin_button.setToolTip("Redémarrer Windows Command Center avec les droits administrateur (fenêtre UAC)")
        self.admin_button.clicked.connect(self.relaunch_admin)
        self.admin_button.setVisible(not self.sysinfo.is_admin)
        lay.addWidget(self.admin_button)
        return bar

    def _connect_detector(self) -> None:
        self.detector.powershell_ready.connect(self._on_powershell_ready)
        self.detector.dashboard_ready.connect(self._on_dashboard_ready)
        self.detector.error.connect(lambda msg: self.set_status(f"Détection : {msg}"))

    # ================================ navigation ================================
    def page(self, page_id: str) -> QWidget:
        if page_id not in self._pages:
            if page_id == "dashboard":
                p = DashboardPage(self)
            elif page_id == "favorites":
                p = FavoritesPage(self)
            elif page_id == "settings":
                p = SettingsPage(self)
                p.settings_changed.connect(self._on_setting_changed)
            else:
                p = CategoryPage(self, page_id)
            self._pages[page_id] = p
            self.stack.addWidget(p)
        return self._pages[page_id]

    def _on_sidebar(self, row: int) -> None:
        item = self.sidebar.item(row)
        if item is None:
            return
        if self.search_filter.currentData() != "all" and not self.search.text().strip():
            # Retour à une catégorie : le filtre seul n'est plus affiché, on le remet à « Toutes ».
            self.search_filter.blockSignals(True)
            self.search_filter.setCurrentIndex(0)
            self.search_filter.blockSignals(False)
        page_id = item.data(Qt.ItemDataRole.UserRole)
        p = self.page(page_id)
        if page_id == "favorites":
            p.reload()
        self.stack.setCurrentWidget(p)
        self.store.settings["last_category"] = page_id

    def show_category(self, page_id: str) -> None:
        for row in range(self.sidebar.count()):
            if self.sidebar.item(row).data(Qt.ItemDataRole.UserRole) == page_id:
                self.sidebar.setCurrentRow(row)
                return

    # ================================ recherche ================================
    def search_index(self) -> SearchIndex:
        if self._index is None:
            self._index = SearchIndex(self.all_commands())
        return self._index

    def run_search(self) -> None:
        self._search_timer.stop()
        text = self.search.text().strip()
        filter_id = self.search_filter.currentData()
        if not text:
            if filter_id != "all":
                # Filtre choisi sans texte : on affiche toutes les commandes de ce filtre.
                n = self.search_page.show_filter(filter_id)
                self.stack.setCurrentWidget(self.search_page)
                self.set_status(f"Filtre « {FILTERS[filter_id]} » : {n} commande(s)")
            elif self.stack.currentWidget() is self.search_page:
                self._on_sidebar(self.sidebar.currentRow())
            return
        n = self.search_page.show_results(text, filter_id)
        self.stack.setCurrentWidget(self.search_page)
        self.set_status(f"Recherche « {text} » : {n} résultat(s)")

    # ================================ commandes ================================
    def all_commands(self) -> list[Command]:
        return self.catalog.all() + self.custom_commands()

    def custom_commands(self) -> list[Command]:
        out = []
        for d in self.store.custom_commands():
            try:
                out.append(Command.from_custom(d))
            except (KeyError, ValueError) as exc:
                log.warning("Commande personnelle ignorée (%s) : %s", exc, d)
        return out

    def command_by_id(self, command_id: str) -> Command | None:
        cmd = self.catalog.get(command_id)
        if cmd is None and command_id.startswith("custom."):
            cmd = next((c for c in self.custom_commands() if c.id == command_id), None)
        return cmd

    def availability(self, cmd: Command) -> Availability:
        if cmd.is_custom:
            return Availability(True)
        return check_availability(cmd, self.sysinfo)

    def make_card(self, cmd: Command, description_override: str = "") -> CommandCard:
        card = CommandCard(cmd, self.availability(cmd), self.store.is_favorite(cmd.id), description_override)
        card.activated.connect(self.open_detail)
        card.action_requested.connect(self.handle_action)
        return card

    def open_detail(self, cmd: Command) -> None:
        dlg = CommandDetailDialog(cmd, self.availability(cmd), self.store.is_favorite(cmd.id), self)
        dlg.action_requested.connect(self.handle_action)
        self._detail = dlg
        dlg.exec()
        self._detail = None

    def handle_action(self, action: str, cmd: Command) -> None:
        if action == "run":
            self.execute_command(cmd)
        elif action == "terminal":
            self.send_to_terminal(cmd)
        elif action == "copy":
            QGuiApplication.clipboard().setText(cmd.command)
            self.set_status(f"Commande copiée : {cmd.command}")
        elif action == "favorite":
            self.toggle_favorite(cmd)

    def send_to_terminal(self, cmd: Command) -> None:
        if cmd.type == "gui":
            self.terminal.set_input(f'start "" {cmd.command}', Shell.CMD)
        else:
            self.terminal.set_input(cmd.command, SHELL_FOR_TYPE[cmd.type])
        self._ensure_terminal_visible()

    def toggle_favorite(self, cmd: Command) -> None:
        if self.store.is_favorite(cmd.id):
            self.store.remove_favorite(cmd.id)
            self.set_status(f"« {cmd.name} » retiré des favoris")
        else:
            self.store.add_favorite(cmd.id)
            self.set_status(f"« {cmd.name} » ajouté aux favoris")
        self.favorites_changed()

    def favorites_changed(self) -> None:
        """Les favoris ou commandes personnelles ont changé : on reconstruit ce qui en dépend."""
        self._index = None
        if "favorites" in self._pages:
            self._pages["favorites"].reload()
        for page_id, p in list(self._pages.items()):
            if isinstance(p, CategoryPage) and p is not self.stack.currentWidget():
                self._drop_page(page_id)   # sera reconstruite (étoiles à jour) à la prochaine visite
            elif isinstance(p, CategoryPage):
                for card in p.grid.cards:
                    if card.is_favorite != self.store.is_favorite(card.cmd.id):
                        self._drop_page(page_id)
                        self.stack.setCurrentWidget(self.page(page_id))
                        break

    def _drop_page(self, page_id: str) -> None:
        p = self._pages.pop(page_id, None)
        if p is not None:
            self.stack.removeWidget(p)
            p.deleteLater()

    def _ensure_terminal_visible(self) -> None:
        sizes = self.splitter.sizes()
        if len(sizes) == 2 and sizes[1] < 150:
            total = sum(sizes)
            self.splitter.setSizes([int(total * 0.6), int(total * 0.4)])
        self.terminal.input.setFocus()

    def execute_command(self, cmd: Command) -> bool:
        """Point d'entrée unique de l'exécution depuis le catalogue (disponibilité, droits, confirmation)."""
        avail = self.availability(cmd)
        if not avail.available:
            dialogs.warn(self, "Commande indisponible", f"« {cmd.name} » n'est pas disponible sur ce PC.\n\n{avail.reason}")
            return False
        if cmd.needs_input:
            self.send_to_terminal(cmd)
            self.set_status("Complétez les paramètres entre < > puis appuyez sur Entrée.")
            return False
        level = cmd.effective_risk
        if cmd.type == "diskpart":
            level = max(level, RiskLevel.SENSITIVE)
        shell = SHELL_FOR_TYPE.get(cmd.type, Shell.CMD)
        elevated_console = False
        if avail.needs_admin and cmd.type != "gui":
            choice = dialogs.ask_admin_choice(self, cmd.name)
            if choice == ADMIN_RELAUNCH:
                self.relaunch_admin()
                return False
            if choice == ADMIN_CONSOLE:
                if cmd.type == "diskpart":
                    dialogs.info(self, "DISKPART", "Les scripts DISKPART s'exécutent dans le terminal intégré : "
                                                   "relancez Windows Command Center en administrateur.")
                    return False
                elevated_console = True
            elif choice != ADMIN_ANYWAY:
                return False
        word = "DISKPART" if cmd.type == "diskpart" else None
        if not dialogs.ask_confirmation(self, cmd.command, level, cmd.name, cmd.risks, word):
            self.set_status(f"Exécution de « {cmd.name} » annulée")
            return False
        if cmd.type == "gui":
            ok, message = launch_gui(cmd.command)
            self.set_status(message)
            if ok:
                self.store.add_history(cmd.command, "gui", 0, cmd.id)
                self._refresh_recent()
            else:
                dialogs.warn(self, "Ouverture impossible", message)
            return ok
        if cmd.interactive or elevated_console:
            ok = open_console(cmd.command, shell, elevated=elevated_console)
            self.set_status(f"« {cmd.name} » ouverte dans une console séparée" if ok else "Ouverture de la console annulée ou impossible")
            if ok:
                self.store.add_history(cmd.command, shell.value, None, cmd.id)
                self._refresh_recent()
            return ok
        self._ensure_terminal_visible()
        return self.terminal.execute(cmd.command, shell, confirmed=True, declared_risk=level, command_id=cmd.id)

    def open_quick_access(self, target: str, name: str) -> None:
        if target in ("__powershell__", "__cmd__"):
            ok = open_console("", Shell.POWERSHELL if target == "__powershell__" else Shell.CMD)
            self.set_status(f"{name} ouvert" if ok else f"Impossible d'ouvrir {name}")
            return
        ok, message = launch_gui(target)
        self.set_status(message)
        if not ok:
            dialogs.warn(self, "Ouverture impossible", message)

    def relaunch_admin(self) -> None:
        if relaunch_as_admin():
            self.close()
        else:
            self.set_status("Relance en administrateur annulée")

    # ================================ détection ================================
    def _on_powershell_ready(self, info) -> None:
        self.sysinfo = info
        self.ps_label.setText(f"PowerShell {info.ps_version} — {len(info.ps_commands)} commandes détectées"
                              if info.ps_detected else "PowerShell : détection impossible")
        for p in self._pages.values():
            if hasattr(p, "refresh_availability"):
                p.refresh_availability()
        if "settings" in self._pages:
            self._pages["settings"].update_about()
        self.search_page.refresh_availability()

    def _on_dashboard_ready(self, data: dict) -> None:
        self.page("dashboard").update_dashboard(data)

    # ================================ divers ================================
    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _refresh_recent(self) -> None:
        if "favorites" in self._pages:
            self._pages["favorites"].reload_recent()

    def _on_setting_changed(self, key: str) -> None:
        if key == "font_size":
            QApplication.instance().setStyleSheet(theme.stylesheet(int(self.store.get("font_size"))))
        elif key == "terminal_font_size":
            self.terminal.apply_font_size(int(self.store.get("terminal_font_size")))
        elif key == "show_unavailable":
            for p in self._pages.values():
                if hasattr(p, "refresh_availability"):
                    p.refresh_availability()
            self.search_page.refresh_availability()

    def reload_catalog(self) -> None:
        self.catalog = load_catalog(paths.data_dir())
        self._index = None
        current = self.sidebar.currentRow()
        for page_id in [k for k, p in self._pages.items() if isinstance(p, CategoryPage)]:
            self._drop_page(page_id)
        self._on_sidebar(current)
        self.set_status(f"Catalogue rechargé : {len(self.catalog)} commandes"
                        + (f", {len(self.catalog.issues)} problème(s)" if self.catalog.issues else ""))

    def _restore_geometry(self) -> None:
        geo = self.store.get("window_geometry")
        if geo:
            try:
                self.restoreGeometry(QByteArray.fromBase64(geo.encode("ascii")))
                return
            except (ValueError, TypeError):
                pass
        self.resize(1360, 860)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.terminal.is_running():
            if not dialogs.ask_yes_no(self, "Commande en cours", "Une commande est en cours d'exécution. "
                                                                  "L'arrêter et quitter ?"):
                event.ignore()
                return
            self.terminal.stop()
        try:
            self.store.settings["window_geometry"] = bytes(self.saveGeometry().toBase64()).decode("ascii")
            self.store.set("last_category", self.store.settings.get("last_category", "dashboard"))
        except OSError as exc:
            log.error("Enregistrement des paramètres impossible : %s", exc)
        super().closeEvent(event)
