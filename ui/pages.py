"""Pages de l'interface : catégorie, recherche, tableau de bord, favoris, paramètres."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QPushButton,
                               QScrollArea, QSpinBox, QSplitter, QVBoxLayout, QWidget)

from src import paths
from src.categories import BY_ID
from src.catalog import load_catalog
from src.executor import Shell
from src.search import FILTERS, normalize
from src.settings import FavoritesError
from src.system_info import format_bytes, format_uptime
from src.version import APP_DISPLAY_NAME, __version__
from ui import dialogs, theme
from ui.widgets import CardGrid, Tile


def page_header(title: str, subtitle: str = "", category_id: str | None = None) -> tuple[QWidget, QLabel]:
    w = QWidget()
    w.setObjectName("PageHeader")
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 6)
    if category_id:
        ic = QLabel()
        ic.setPixmap(theme.category_icon(category_id, theme.ACCENT).pixmap(30, 30))
        ic.setStyleSheet("background: transparent;")
        lay.addWidget(ic)
    box = QVBoxLayout()
    box.setSpacing(0)
    t = QLabel(title)
    t.setObjectName("PageTitle")
    box.addWidget(t)
    sub = QLabel(subtitle)
    sub.setObjectName("PageSubtitle")
    box.addWidget(sub)
    lay.addLayout(box, 1)
    return w, sub


class BasePage(QWidget):
    def __init__(self, controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctl = controller
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(20, 16, 20, 10)
        self.layout_.setSpacing(10)

    def refresh_availability(self) -> None:
        """Met à jour l'état disponible/indisponible des cartes (après détection PowerShell)."""
        for grid in self.findChildren(CardGrid):
            for card in grid.cards:
                card.set_availability(self.ctl.availability(card.cmd))
            self._apply_visibility(grid)

    def _apply_visibility(self, grid: CardGrid) -> None:
        show_unavailable = self.ctl.store.get("show_unavailable")
        for card in grid.cards:
            hidden = not show_unavailable and card.availability is not None and not card.availability.available
            card.setVisible(not hidden and getattr(card, "_match", True))
        grid.relayout()


# ================================== CATÉGORIE =====================================
class CategoryPage(BasePage):
    def __init__(self, controller, category_id: str, parent: QWidget | None = None) -> None:
        super().__init__(controller, parent)
        self.category_id = category_id
        cat = BY_ID[category_id]
        commands = sorted(controller.catalog.by_category(category_id), key=lambda c: (c.type == "gui", c.name.lower()))
        header, self.subtitle = page_header(cat.label, "", category_id)
        self.layout_.addWidget(header)
        bar = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(f"Filtrer les commandes « {cat.label} »…")
        self.filter.setClearButtonEnabled(True)
        self.filter.addAction(theme.icon("search", theme.TEXT_DIM), QLineEdit.ActionPosition.LeadingPosition)
        self.filter.textChanged.connect(self._filter)
        bar.addWidget(self.filter, 1)
        self.type_filter = QComboBox()
        self.type_filter.addItem("Tous les types", "")
        for key, text in (("cmd", "CMD"), ("powershell", "PowerShell"), ("gui", "Outils graphiques"), ("diskpart", "DISKPART")):
            if any(c.type == key for c in commands):
                self.type_filter.addItem(text, key)
        self.type_filter.currentIndexChanged.connect(lambda _i: self._filter(self.filter.text()))
        bar.addWidget(self.type_filter)
        self.layout_.addLayout(bar)
        self.grid = CardGrid()
        for cmd in commands:
            self.grid.add_card(controller.make_card(cmd))
        self.layout_.addWidget(self.grid, 1)
        self._filter("")

    def _filter(self, text: str) -> None:
        q = normalize(text).strip()
        wanted_type = self.type_filter.currentData()
        shown = 0
        for card in self.grid.cards:
            c = card.cmd
            hay = normalize(" ".join([c.name, c.command, c.short_description, " ".join(c.aliases)]))
            card._match = (not q or q in hay) and (not wanted_type or c.type == wanted_type)
        self._apply_visibility(self.grid)
        shown = sum(1 for card in self.grid.cards if not card.isHidden())
        unavailable = sum(1 for card in self.grid.cards if card.availability and not card.availability.available)
        text = f"{shown} commande(s) affichée(s) sur {len(self.grid.cards)}"
        if unavailable:
            text += f" — {unavailable} indisponible(s) sur ce PC"
        self.subtitle.setText(text)

    def refresh_availability(self) -> None:
        super().refresh_availability()
        self._filter(self.filter.text())


# =================================== RECHERCHE =====================================
class SearchPage(BasePage):
    def __init__(self, controller, parent: QWidget | None = None) -> None:
        super().__init__(controller, parent)
        header, self.subtitle = page_header("Recherche", "", "dashboard")
        header.findChild(QLabel).setPixmap(theme.icon("search", theme.ACCENT).pixmap(30, 30))
        self.layout_.addWidget(header)
        self.grid = CardGrid()
        self.layout_.addWidget(self.grid, 1)
        self.query = ""
        self.filter_id = "all"

    def show_results(self, query: str, filter_id: str) -> int:
        self.query, self.filter_id = query, filter_id
        self.grid.clear()
        results = self.ctl.search_index().search(query, filter_id)
        for r in results:
            self.grid.add_card(self.ctl.make_card(r.command))
        self._apply_visibility(self.grid)
        filt = "" if filter_id == "all" else f" — filtre : {FILTERS[filter_id]}"
        self.subtitle.setText(f"{len(results)} résultat(s) pour « {query} »{filt}" if results
                              else f"Aucun résultat pour « {query} »{filt}. Essayez un autre mot ou le filtre « Toutes les commandes ».")
        return len(results)

    def show_filter(self, filter_id: str) -> int:
        """Affiche toutes les commandes d'un filtre (choix dans le menu, sans texte de recherche)."""
        self.query, self.filter_id = "", filter_id
        self.grid.clear()
        commands = self.ctl.search_index().filter_only(filter_id)
        for cmd in commands:
            self.grid.add_card(self.ctl.make_card(cmd))
        self._apply_visibility(self.grid)
        self.subtitle.setText(f"{len(commands)} commande(s) — filtre : {FILTERS[filter_id]}. "
                              "Tapez un mot dans la recherche pour affiner.")
        return len(commands)


# ================================ TABLEAU DE BORD ==================================
QUICK_ACCESS = (
    ("Informations système", "msinfo32", "system"),
    ("Gestionnaire de périphériques", "devmgmt.msc", "drivers"),
    ("Gestion des disques", "diskmgmt.msc", "disks"),
    ("Gestionnaire des tâches", "taskmgr", "processes"),
    ("Observateur d'événements", "eventvwr.msc", "diagnostics"),
    ("Services Windows", "services.msc", "services"),
    # Les .cpl passent par control.exe : sur certains PC, l'association des fichiers .cpl est absente.
    ("Gestion du réseau", "control ncpa.cpl", "network"),
    ("PowerShell", "__powershell__", "powershell"),
    ("CMD", "__cmd__", "cmd"),
)


class DashboardPage(BasePage):
    def __init__(self, controller, parent: QWidget | None = None) -> None:
        super().__init__(controller, parent)
        # Contenu dans une zone défilante : les tuiles gardent leur hauteur quand la fenêtre est petite.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        self.layout_.addWidget(scroll)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_ = QVBoxLayout(inner)
        self.layout_.setContentsMargins(20, 16, 20, 10)
        self.layout_.setSpacing(10)
        scroll.setWidget(inner)
        header, self.subtitle = page_header("Tableau de bord", "Informations collectées en lecture seule sur ce PC", "dashboard")
        self.refresh_button = QPushButton(theme.icon("refresh"), "Actualiser")
        self.refresh_button.setToolTip("Collecter à nouveau les informations du système")
        self.refresh_button.clicked.connect(self.refresh)
        header.layout().addWidget(self.refresh_button)
        self.layout_.addWidget(header)

        grid = QGridLayout()
        grid.setSpacing(10)
        specs = [("computer", "Nom du PC", "system"), ("windows", "Version de Windows", "system"),
                 ("arch", "Architecture", "hardware"), ("cpu", "Processeur", "hardware"), ("ram", "Mémoire RAM", "hardware"),
                 ("gpu", "Carte graphique", "hardware"), ("disks", "Disques installés", "disks"), ("ip", "Adresse IP", "network"),
                 ("user", "Utilisateur", "users"), ("firewall", "Pare-feu", "firewall"), ("defender", "Windows Defender", "security"),
                 ("uptime", "Temps de fonctionnement", "diagnostics")]
        self.tiles: dict[str, Tile] = {}
        for i, (key, label, glyph) in enumerate(specs):
            tile = Tile(label, glyph)
            self.tiles[key] = tile
            grid.addWidget(tile, i // 3, i % 3)
        for col in range(3):
            grid.setColumnStretch(col, 1)
        self.layout_.addLayout(grid)

        quick = QGroupBox("Accès rapides")
        ql = QGridLayout(quick)
        ql.setSpacing(8)
        self.quick_buttons = []
        for i, (text, target, glyph) in enumerate(QUICK_ACCESS):
            b = QPushButton(theme.category_icon(glyph), text)
            b.setToolTip(f"Ouvrir : {text}")
            b.setMinimumHeight(36)
            b.clicked.connect(lambda _c=False, t=target, n=text: self.ctl.open_quick_access(t, n))
            ql.addWidget(b, i // 3, i % 3)
            self.quick_buttons.append(b)
        self.layout_.addWidget(quick)

        self.catalog_label = QLabel()
        self.catalog_label.setProperty("class", "dim")
        self.layout_.addWidget(self.catalog_label)
        self.layout_.addStretch(1)
        self.update_basic()

    def update_basic(self) -> None:
        info = self.ctl.sysinfo
        w = info.windows
        version = f"{w.product_name} {w.display_version}".strip()
        self.tiles["windows"].set_value(f"{version}\nBuild {w.full_build}", tooltip=f"Édition : {w.edition_id}")
        self.tiles["arch"].set_value(info.architecture)
        user = f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}"
        self.tiles["user"].set_value(user + ("\n(administrateur)" if info.is_admin else "\n(session standard)"),
                                     theme.WARNING if info.is_admin else None)
        self.tiles["computer"].set_value(os.environ.get("COMPUTERNAME", "—"))
        cat = self.ctl.catalog
        self.catalog_label.setText(f"Catalogue : {len(cat)} commandes dans {len(cat.files)} fichiers"
                                   + (f" — {len(cat.issues)} problème(s) détecté(s), voir Paramètres" if cat.issues else ""))

    def refresh(self) -> None:
        for key in ("cpu", "ram", "gpu", "disks", "ip", "firewall", "defender", "uptime"):
            self.tiles[key].set_value("Chargement…")
        self.refresh_button.setEnabled(False)
        self.ctl.detector.refresh_dashboard()

    def update_dashboard(self, d: dict) -> None:
        self.refresh_button.setEnabled(True)
        self.update_basic()
        if d.get("computer"):
            self.tiles["computer"].set_value(d["computer"])
        cpu = d.get("cpu") or "Indisponible"
        if d.get("cpu_cores"):
            cpu += f"\n{d['cpu_cores']} cœurs / {d.get('cpu_threads')} threads"
        self.tiles["cpu"].set_value(cpu)
        if d.get("ram_total"):
            free = d.get("ram_free")
            used = f" — {100 - free * 100 / d['ram_total']:.0f} % utilisée" if free else ""
            self.tiles["ram"].set_value(f"{format_bytes(d['ram_total'])}{used}")
        else:
            self.tiles["ram"].set_value("Indisponible")
        self.tiles["gpu"].set_value("\n".join(d.get("gpus") or []) or "Indisponible")
        disks = d.get("disks") or []
        lines = [f"{x.get('drive')} {format_bytes(x.get('free'))} libres / {format_bytes(x.get('size'))}" for x in disks]
        phys = d.get("physical_disks") or []
        self.tiles["disks"].set_value("\n".join(lines[:4]) + (f"\n+ {len(lines) - 4} autre(s)" if len(lines) > 4 else "") or "Indisponible",
                                      tooltip="\n".join(lines + [""] + [f"{p.get('model')} ({format_bytes(p.get('size'))}, {p.get('interface')})" for p in phys]))
        ips = d.get("ips") or []
        self.tiles["ip"].set_value("\n".join(f"{x.get('address')} ({x.get('interface')})" for x in ips[:3]) or "Aucune adresse IPv4")
        fw = d.get("firewall") or []
        if fw:
            off = [p["profile"] for p in fw if not p.get("enabled")]
            self.tiles["firewall"].set_value("Activé sur tous les profils" if not off else f"Désactivé : {', '.join(off)}",
                                             theme.OK if not off else theme.ERROR,
                                             "\n".join(f"{p['profile']} : {'activé' if p.get('enabled') else 'désactivé'}" for p in fw))
        else:
            self.tiles["firewall"].set_value("État indisponible")
        df = d.get("defender")
        if df:
            ok = df.get("antivirus") and df.get("realtime")
            self.tiles["defender"].set_value("Protection en temps réel active" if ok else "Protection en temps réel inactive",
                                             theme.OK if ok else theme.WARNING,
                                             f"Signatures : {df.get('signatures')}")
        else:
            self.tiles["defender"].set_value("Non disponible (autre antivirus ou accès refusé)")
        self.tiles["uptime"].set_value(format_uptime(d.get("uptime_seconds")))
        self.subtitle.setText(f"Informations collectées en lecture seule — mises à jour à {datetime.now():%H:%M:%S}")


# ==================================== FAVORIS ======================================
class FavoritesPage(BasePage):
    def __init__(self, controller, parent: QWidget | None = None) -> None:
        super().__init__(controller, parent)
        header, self.subtitle = page_header("Favoris", "Vos commandes préférées, vos catégories et vos commandes personnelles", "favorites")
        self.layout_.addWidget(header)
        actions = QHBoxLayout()
        self.new_cmd_button = QPushButton(theme.icon("add"), "Nouvelle commande")
        self.new_cmd_button.setToolTip("Créer une commande personnelle")
        self.new_cmd_button.clicked.connect(self.new_custom_command)
        self.import_button = QPushButton(theme.icon("import"), "Importer")
        self.import_button.setToolTip("Importer des favoris depuis un fichier JSON (fusion)")
        self.import_button.clicked.connect(self.import_favorites)
        self.export_button = QPushButton(theme.icon("export"), "Exporter")
        self.export_button.setToolTip("Exporter favoris, catégories et commandes personnelles en JSON")
        self.export_button.clicked.connect(self.export_favorites)
        for b in (self.new_cmd_button, self.import_button, self.export_button):
            actions.addWidget(b)
        actions.addStretch(1)
        self.layout_.addLayout(actions)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel("Catégories")
        lbl.setObjectName("FieldLabel")
        ll.addWidget(lbl)
        self.cat_list = QListWidget()
        self.cat_list.setToolTip("Clic droit : renommer ou supprimer")
        self.cat_list.currentRowChanged.connect(lambda _r: self.reload_cards())
        self.cat_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.cat_list.customContextMenuRequested.connect(self._category_menu)
        ll.addWidget(self.cat_list, 2)
        cat_buttons = QHBoxLayout()
        self.add_cat_button = QPushButton(theme.icon("add"), "")
        self.add_cat_button.setToolTip("Nouvelle catégorie")
        self.add_cat_button.clicked.connect(self.add_category)
        self.rename_cat_button = QPushButton(theme.icon("edit"), "")
        self.rename_cat_button.setToolTip("Renommer la catégorie sélectionnée")
        self.rename_cat_button.clicked.connect(self.rename_category)
        self.del_cat_button = QPushButton(theme.icon("delete"), "")
        self.del_cat_button.setToolTip("Supprimer la catégorie (ses favoris vont dans « Mes favoris »)")
        self.del_cat_button.clicked.connect(self.delete_category)
        for b in (self.add_cat_button, self.rename_cat_button, self.del_cat_button):
            cat_buttons.addWidget(b)
        ll.addLayout(cat_buttons)
        lbl2 = QLabel("Dernières commandes")
        lbl2.setObjectName("FieldLabel")
        ll.addWidget(lbl2)
        self.recent_list = QListWidget()
        self.recent_list.setToolTip("Double-clic : placer la commande dans le terminal")
        self.recent_list.itemDoubleClicked.connect(self._recent_to_terminal)
        ll.addWidget(self.recent_list, 3)
        self.clear_history_button = QPushButton(theme.icon("delete"), "Effacer l'historique")
        self.clear_history_button.setToolTip("Supprimer l'historique des commandes exécutées")
        self.clear_history_button.clicked.connect(self.clear_history)
        ll.addWidget(self.clear_history_button)
        split.addWidget(left)
        self.grid = CardGrid()
        split.addWidget(self.grid)
        split.setStretchFactor(1, 1)
        split.setSizes([260, 900])
        self.layout_.addWidget(split, 1)
        self.reload()

    @property
    def store(self):
        return self.ctl.store

    def current_category(self) -> str:
        item = self.cat_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else "default"

    def reload(self) -> None:
        current = self.current_category() if self.cat_list.count() else "default"
        self.cat_list.blockSignals(True)
        self.cat_list.clear()
        for c in self.store.favorite_categories():
            n = len(self.store.favorites_in(c["id"]))
            item = QListWidgetItem(theme.icon("star"), f"{c['name']}  ({n})")
            item.setData(Qt.ItemDataRole.UserRole, c["id"])
            self.cat_list.addItem(item)
            if c["id"] == current:
                self.cat_list.setCurrentItem(item)
        if self.cat_list.currentRow() < 0 and self.cat_list.count():
            self.cat_list.setCurrentRow(0)
        self.cat_list.blockSignals(False)
        self.reload_cards()
        self.reload_recent()

    def reload_cards(self) -> None:
        self.grid.clear()
        cat_id = self.current_category()
        missing = 0
        for fav in self.store.favorites_in(cat_id):
            cmd = self.ctl.command_by_id(fav["command_id"])
            if cmd is None:
                missing += 1
                continue
            card = self.ctl.make_card(cmd, fav.get("description", ""))
            card.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            card.customContextMenuRequested.connect(lambda _p, c=card: self._favorite_menu(c))
            self.grid.add_card(card)
        self._apply_visibility(self.grid)
        n = len(self.grid.cards)
        self.subtitle.setText(f"{n} favori(s) dans cette catégorie" + (f" — {missing} commande(s) introuvable(s) dans le catalogue" if missing else "")
                              + ". Clic droit sur une carte pour la modifier.")

    def reload_recent(self) -> None:
        self.recent_list.clear()
        for entry in self.store.recent_commands(50):
            code = entry.get("exit_code")
            mark = "" if code is None else (" ✓" if code == 0 else f" ✗{code}")
            item = QListWidgetItem(f"[{entry.get('shell', '?')}] {entry['command'].splitlines()[0]}{mark}")
            item.setToolTip(f"{entry.get('time', '')}\n{entry['command']}")
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.recent_list.addItem(item)

    # -- catégories --
    def add_category(self) -> None:
        name, ok = QInputDialog.getText(self, "Nouvelle catégorie", "Nom de la catégorie :")
        if ok and name.strip():
            try:
                self.store.add_category(name)
            except FavoritesError as exc:
                dialogs.warn(self, "Favoris", str(exc))
            self.reload()

    def rename_category(self) -> None:
        cat_id = self.current_category()
        item = self.cat_list.currentItem()
        if not item:
            return
        current = next((c["name"] for c in self.store.favorite_categories() if c["id"] == cat_id), "")
        name, ok = QInputDialog.getText(self, "Renommer", "Nouveau nom :", text=current)
        if ok and name.strip():
            try:
                self.store.rename_category(cat_id, name)
            except FavoritesError as exc:
                dialogs.warn(self, "Favoris", str(exc))
            self.reload()

    def delete_category(self) -> None:
        cat_id = self.current_category()
        if cat_id == "default":
            dialogs.info(self, "Favoris", "La catégorie « Mes favoris » ne peut pas être supprimée.")
            return
        if dialogs.ask_yes_no(self, "Supprimer la catégorie", "Supprimer cette catégorie ? Ses favoris seront déplacés dans « Mes favoris »."):
            self.store.delete_category(cat_id)
            self.cat_list.setCurrentRow(0)
            self.reload()

    def _category_menu(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction(theme.icon("add"), "Nouvelle catégorie", self.add_category)
        menu.addAction(theme.icon("edit"), "Renommer", self.rename_category)
        menu.addAction(theme.icon("delete"), "Supprimer", self.delete_category)
        menu.exec(self.cat_list.mapToGlobal(pos))

    # -- favoris --
    def _favorite_menu(self, card) -> None:
        cmd = card.cmd
        menu = QMenu(self)
        menu.addAction(theme.icon("info"), "Afficher la fiche", lambda: self.ctl.open_detail(cmd))
        menu.addAction(theme.icon("run"), "Exécuter", lambda: self.ctl.handle_action("run", cmd))
        menu.addAction(theme.icon("edit"), "Modifier la description…", lambda: self.edit_description(cmd))
        move = menu.addMenu(theme.icon("open"), "Déplacer vers")
        for c in self.store.favorite_categories():
            if c["id"] != self.current_category():
                move.addAction(c["name"], lambda cid=c["id"]: self._move(cmd, cid))
        move.setEnabled(not move.isEmpty())
        if cmd.is_custom:
            menu.addAction(theme.icon("edit"), "Modifier la commande personnelle…", lambda: self.edit_custom_command(cmd))
            menu.addAction(theme.icon("delete"), "Supprimer la commande personnelle", lambda: self.delete_custom_command(cmd))
        else:
            menu.addAction(theme.icon("delete"), "Retirer des favoris", lambda: self._remove(cmd))
        menu.exec(card.cursor().pos())

    def edit_description(self, cmd) -> None:
        fav = next((f for f in self.store.favorites["favorites"] if f["command_id"] == cmd.id), {})
        text, ok = QInputDialog.getMultiLineText(self, "Description personnalisée",
                                                 "Description affichée sur la carte (vide = description d'origine) :",
                                                 fav.get("description", cmd.short_description))
        if ok:
            self.store.update_favorite(cmd.id, description=text.strip() if text.strip() != cmd.short_description else "")
            self.reload_cards()

    def _move(self, cmd, category_id: str) -> None:
        self.store.update_favorite(cmd.id, category=category_id)
        self.reload()

    def _remove(self, cmd) -> None:
        self.store.remove_favorite(cmd.id)
        self.ctl.favorites_changed()

    # -- commandes personnelles --
    def new_custom_command(self) -> None:
        dlg = dialogs.CustomCommandDialog(self.store.favorite_categories(), current_category=self.current_category(), parent=self)
        if dlg.exec():
            data, cat = dlg.result_data()
            try:
                cid = self.store.save_custom_command(data)
                self.store.add_favorite(cid, cat)
            except FavoritesError as exc:
                dialogs.warn(self, "Commande personnelle", str(exc))
            self.ctl.favorites_changed()

    def edit_custom_command(self, cmd) -> None:
        data = next((c for c in self.store.custom_commands() if c["id"] == cmd.id), None)
        if data is None:
            return
        fav = next((f for f in self.store.favorites["favorites"] if f["command_id"] == cmd.id), {"category": "default"})
        dlg = dialogs.CustomCommandDialog(self.store.favorite_categories(), data, fav["category"], self)
        if dlg.exec():
            new, cat = dlg.result_data()
            try:
                self.store.save_custom_command(new)
                if self.store.is_favorite(cmd.id):
                    self.store.update_favorite(cmd.id, category=cat)
                else:
                    self.store.add_favorite(cmd.id, cat)
            except FavoritesError as exc:
                dialogs.warn(self, "Commande personnelle", str(exc))
            self.ctl.favorites_changed()

    def delete_custom_command(self, cmd) -> None:
        if dialogs.ask_yes_no(self, "Supprimer", f"Supprimer définitivement la commande personnelle « {cmd.name} » ?"):
            self.store.delete_custom_command(cmd.id)
            self.ctl.favorites_changed()

    # -- import / export / historique --
    def export_favorites(self, path: str | None = None) -> None:
        if path is None:
            default = paths.exports_dir() / f"favoris_{datetime.now():%Y%m%d}.json"
            path, _ = QFileDialog.getSaveFileName(self, "Exporter les favoris", str(default), "JSON (*.json)")
            if not path:
                return
        self.store.export_favorites(Path(path))
        self.ctl.set_status(f"Favoris exportés : {path}")

    def import_favorites(self, path: str | None = None) -> None:
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, "Importer des favoris", str(paths.exports_dir()), "JSON (*.json)")
            if not path:
                return
        try:
            added = self.store.import_favorites(Path(path))
        except FavoritesError as exc:
            dialogs.warn(self, "Import impossible", str(exc))
            return
        self.ctl.favorites_changed()
        dialogs.info(self, "Import terminé", f"{added} favori(s) ajouté(s).")

    def _recent_to_terminal(self, item: QListWidgetItem) -> None:
        entry = item.data(Qt.ItemDataRole.UserRole)
        self.ctl.terminal.set_input(entry["command"], entry.get("shell"), select_placeholder=False)

    def clear_history(self) -> None:
        if dialogs.ask_yes_no(self, "Historique", "Effacer tout l'historique des commandes ?"):
            self.store.clear_history()
            self.reload_recent()


# =================================== PARAMÈTRES ====================================
class SettingsPage(BasePage):
    settings_changed = Signal(str)

    def __init__(self, controller, parent: QWidget | None = None) -> None:
        super().__init__(controller, parent)
        header, _ = page_header("Paramètres", f"{APP_DISPLAY_NAME} {__version__}", "settings")
        self.layout_.addWidget(header)
        store = controller.store

        general = QGroupBox("Affichage et exécution")
        form = QFormLayout(general)
        self.shell = QComboBox()
        for value, text in ((Shell.POWERSHELL.value, "PowerShell"), (Shell.CMD.value, "CMD")):
            self.shell.addItem(text, value)
        self.shell.setCurrentIndex(max(0, self.shell.findData(store.get("default_shell"))))
        self.shell.currentIndexChanged.connect(lambda _i: self._set("default_shell", self.shell.currentData()))
        form.addRow("Interpréteur par défaut du terminal", self.shell)
        self.font_size = QSpinBox()
        self.font_size.setRange(8, 18)
        self.font_size.setValue(int(store.get("font_size")))
        self.font_size.valueChanged.connect(lambda v: self._set("font_size", v))
        form.addRow("Taille du texte de l'interface", self.font_size)
        self.term_font = QSpinBox()
        self.term_font.setRange(7, 20)
        self.term_font.setValue(int(store.get("terminal_font_size")))
        self.term_font.valueChanged.connect(lambda v: self._set("terminal_font_size", v))
        form.addRow("Taille du texte du terminal", self.term_font)
        self.show_unavailable = QCheckBox("Afficher les commandes indisponibles (grisées) sur ce PC")
        self.show_unavailable.setChecked(bool(store.get("show_unavailable")))
        self.show_unavailable.toggled.connect(lambda v: self._set("show_unavailable", v))
        form.addRow("", self.show_unavailable)
        self.timeout = QSpinBox()
        self.timeout.setRange(0, 86400)
        self.timeout.setSuffix(" s")
        self.timeout.setSpecialValueText("Aucun")
        self.timeout.setValue(int(store.get("command_timeout_s") or 0))
        self.timeout.valueChanged.connect(lambda v: self._set("command_timeout_s", v))
        form.addRow("Délai maximal d'une commande", self.timeout)
        self.layout_.addWidget(general)

        tools = QGroupBox("Données et diagnostic")
        tl = QGridLayout(tools)
        buttons = (
            ("Ouvrir le dossier des journaux", "open", lambda: self._open_folder(paths.logs_dir())),
            ("Ouvrir le dossier des exports", "open", lambda: self._open_folder(paths.exports_dir())),
            ("Ouvrir le dossier des données utilisateur", "open", lambda: self._open_folder(paths.user_dir())),
            ("Ouvrir le dossier du catalogue", "open", lambda: self._open_folder(paths.data_dir())),
            ("Valider le catalogue JSON", "info", self.validate_catalog),
            ("Recharger le catalogue", "refresh", controller.reload_catalog),
        )
        self.tool_buttons = []
        for i, (text, glyph, slot) in enumerate(buttons):
            b = QPushButton(theme.icon(glyph), text)
            b.setToolTip(text)
            b.clicked.connect(slot)
            tl.addWidget(b, i // 2, i % 2)
            self.tool_buttons.append(b)
        self.layout_.addWidget(tools)

        about = QGroupBox("À propos")
        al = QVBoxLayout(about)
        self.about_label = QLabel()
        self.about_label.setWordWrap(True)
        self.about_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        al.addWidget(self.about_label)
        self.layout_.addWidget(about)
        self.layout_.addStretch(1)
        self.update_about()

    def update_about(self) -> None:
        info = self.ctl.sysinfo
        self.about_label.setText(
            f"<b>{APP_DISPLAY_NAME}</b> version {__version__}<br>"
            f"Catalogue : {len(self.ctl.catalog)} commandes ({paths.data_dir()})<br>"
            f"Données utilisateur : {paths.user_dir()}<br>"
            f"Journal : {paths.logs_dir() / 'wcc.log'}<br>"
            f"PowerShell détecté : {info.ps_version or 'détection en cours…'} — "
            f"{len(info.ps_modules)} modules, {len(info.ps_commands)} commandes<br>"
            "Aucun mot de passe n'est enregistré. Aucune connexion Internet n'est nécessaire.")

    def _set(self, key: str, value) -> None:
        self.ctl.store.set(key, value)
        self.settings_changed.emit(key)

    def _open_folder(self, folder: Path) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def validate_catalog(self) -> None:
        cat = load_catalog(paths.data_dir())
        if cat.ok:
            dialogs.info(self, "Catalogue valide", f"{len(cat)} commandes valides dans {len(cat.files)} fichiers.")
        else:
            details = "\n".join(f"• {i}" for i in cat.issues[:30])
            more = f"\n… et {len(cat.issues) - 30} autre(s)" if len(cat.issues) > 30 else ""
            dialogs.warn(self, "Problèmes dans le catalogue", f"{len(cat.issues)} problème(s) :\n{details}{more}")
