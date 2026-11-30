"""Données utilisateur : paramètres, favoris (catégories et commandes personnelles), historique.

Fichiers JSON dans %APPDATA%/WindowsCommandCenter. Écriture atomique (fichier
temporaire puis remplacement) pour ne jamais corrompre les données.
Aucun mot de passe n'est stocké.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from src import paths
from src.logger import get_logger

log = get_logger("settings")

HISTORY_LIMIT = 500
FAVORITES_FORMAT = "wcc-favorites"
DEFAULT_SETTINGS: dict[str, Any] = {
    "default_shell": "powershell",   # shell du terminal intégré
    "font_size": 10,
    "terminal_font_size": 10,
    "show_unavailable": True,        # afficher les commandes indisponibles (grisées)
    "command_timeout_s": 0,          # 0 = pas de délai maximal
    "window_geometry": "",
    "last_category": "dashboard",
}

_CUSTOM_COMMAND_SCHEMA = {
    "type": "object",
    "required": ["id", "name", "type", "command"],
    "properties": {
        "id": {"type": "string", "pattern": "^custom\\.[a-z0-9._-]+$"},
        "name": {"type": "string", "minLength": 1},
        "type": {"enum": ["cmd", "powershell", "gui", "diskpart"]},
        "command": {"type": "string", "minLength": 1},
        "short_description": {"type": "string"},
        "description": {"type": "string"},
        "category": {"type": "string"},
        "risk": {"enum": ["information", "standard", "sensitive", "destructive"]},
    },
}

FAVORITES_SCHEMA = {
    "type": "object",
    "required": ["format", "version", "categories", "favorites", "custom_commands"],
    "properties": {
        "format": {"const": FAVORITES_FORMAT},
        "version": {"type": "integer"},
        "categories": {
            "type": "array",
            "items": {"type": "object", "required": ["id", "name"],
                      "properties": {"id": {"type": "string", "minLength": 1},
                                     "name": {"type": "string", "minLength": 1}}},
        },
        "favorites": {
            "type": "array",
            "items": {"type": "object", "required": ["command_id", "category"],
                      "properties": {"command_id": {"type": "string", "minLength": 1},
                                     "category": {"type": "string", "minLength": 1},
                                     "description": {"type": "string"}}},
        },
        "custom_commands": {"type": "array", "items": _CUSTOM_COMMAND_SCHEMA},
    },
}
_FAV_VALIDATOR = Draft202012Validator(FAVORITES_SCHEMA)


def _empty_favorites() -> dict[str, Any]:
    return {"format": FAVORITES_FORMAT, "version": 1,
            "categories": [{"id": "default", "name": "Mes favoris"}],
            "favorites": [], "custom_commands": []}


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Nom unique et une seule tentative (tempfile boucle indéfiniment sur un dossier protégé).
    tmp = str(path.parent / f"{path.stem}_{os.getpid()}_{uuid.uuid4().hex}.tmp")
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        # Fichier abîmé : on le met de côté au lieu de l'écraser silencieusement.
        backup = path.with_suffix(f".corrompu-{datetime.now():%Y%m%d%H%M%S}.json")
        try:
            path.replace(backup)
        except OSError:
            pass
        log.error("Fichier %s illisible (%s), mis de côté dans %s", path.name, exc, backup.name)
        return default


def _slug(text: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return base or "element"


class FavoritesError(ValueError):
    pass


class UserStore:
    def __init__(self, folder: Path | None = None) -> None:
        self.folder = Path(folder) if folder else paths.user_dir()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.settings_file = self.folder / "settings.json"
        self.favorites_file = self.folder / "favorites.json"
        self.history_file = self.folder / "history.json"
        self.settings: dict[str, Any] = {**DEFAULT_SETTINGS, **_read_json(self.settings_file, {})}
        fav = _read_json(self.favorites_file, None)
        if fav is None or list(_FAV_VALIDATOR.iter_errors(fav)):
            if fav is not None:
                log.error("favorites.json non conforme : réinitialisé")
            fav = _empty_favorites()
        self.favorites: dict[str, Any] = fav
        hist = _read_json(self.history_file, [])
        self.history: list[dict[str, Any]] = hist if isinstance(hist, list) else []

    # --- Paramètres -----------------------------------------------------------
    def get(self, key: str) -> Any:
        return self.settings.get(key, DEFAULT_SETTINGS.get(key))

    def set(self, key: str, value: Any) -> None:
        self.settings[key] = value
        write_json_atomic(self.settings_file, self.settings)

    # --- Catégories de favoris -------------------------------------------------
    def favorite_categories(self) -> list[dict[str, str]]:
        return list(self.favorites["categories"])

    def add_category(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise FavoritesError("Le nom de la catégorie est vide.")
        if any(c["name"].lower() == name.lower() for c in self.favorites["categories"]):
            raise FavoritesError(f"La catégorie « {name} » existe déjà.")
        cid = f"{_slug(name)}-{uuid.uuid4().hex[:6]}"
        self.favorites["categories"].append({"id": cid, "name": name})
        self._save_favorites()
        return cid

    def rename_category(self, category_id: str, name: str) -> None:
        name = name.strip()
        if not name:
            raise FavoritesError("Le nom de la catégorie est vide.")
        for c in self.favorites["categories"]:
            if c["id"] == category_id:
                c["name"] = name
                self._save_favorites()
                return
        raise FavoritesError("Catégorie introuvable.")

    def delete_category(self, category_id: str) -> None:
        """Supprime une catégorie ; ses favoris sont déplacés dans « Mes favoris »."""
        if category_id == "default":
            raise FavoritesError("La catégorie « Mes favoris » ne peut pas être supprimée.")
        self.favorites["categories"] = [c for c in self.favorites["categories"] if c["id"] != category_id]
        for f in self.favorites["favorites"]:
            if f["category"] == category_id:
                f["category"] = "default"
        self._save_favorites()

    # --- Favoris ---------------------------------------------------------------
    def is_favorite(self, command_id: str) -> bool:
        return any(f["command_id"] == command_id for f in self.favorites["favorites"])

    def add_favorite(self, command_id: str, category: str = "default", description: str = "") -> None:
        if not any(c["id"] == category for c in self.favorites["categories"]):
            raise FavoritesError("Catégorie de favoris introuvable.")
        if self.is_favorite(command_id):
            return
        entry: dict[str, Any] = {"command_id": command_id, "category": category}
        if description:
            entry["description"] = description
        self.favorites["favorites"].append(entry)
        self._save_favorites()

    def update_favorite(self, command_id: str, *, category: str | None = None,
                        description: str | None = None) -> None:
        for f in self.favorites["favorites"]:
            if f["command_id"] == command_id:
                if category is not None:
                    if not any(c["id"] == category for c in self.favorites["categories"]):
                        raise FavoritesError("Catégorie de favoris introuvable.")
                    f["category"] = category
                if description is not None:
                    if description:
                        f["description"] = description
                    else:
                        f.pop("description", None)
                self._save_favorites()
                return
        raise FavoritesError("Favori introuvable.")

    def remove_favorite(self, command_id: str) -> None:
        self.favorites["favorites"] = [f for f in self.favorites["favorites"] if f["command_id"] != command_id]
        self._save_favorites()

    def favorites_in(self, category_id: str) -> list[dict[str, Any]]:
        return [f for f in self.favorites["favorites"] if f["category"] == category_id]

    # --- Commandes personnelles ------------------------------------------------
    def custom_commands(self) -> list[dict[str, Any]]:
        return list(self.favorites["custom_commands"])

    def save_custom_command(self, data: dict[str, Any]) -> str:
        """Crée ou met à jour une commande personnelle. Retourne son identifiant."""
        data = dict(data)
        if not data.get("id"):
            data["id"] = f"custom.{_slug(data.get('name', ''))}-{uuid.uuid4().hex[:6]}"
        errors = list(Draft202012Validator(_CUSTOM_COMMAND_SCHEMA).iter_errors(data))
        if errors:
            raise FavoritesError(f"Commande personnelle invalide : {errors[0].message}")
        items = self.favorites["custom_commands"]
        for i, item in enumerate(items):
            if item["id"] == data["id"]:
                items[i] = data
                break
        else:
            items.append(data)
        self._save_favorites()
        return data["id"]

    def delete_custom_command(self, command_id: str) -> None:
        self.favorites["custom_commands"] = [c for c in self.favorites["custom_commands"] if c["id"] != command_id]
        self.favorites["favorites"] = [f for f in self.favorites["favorites"] if f["command_id"] != command_id]
        self._save_favorites()

    # --- Import / export ----------------------------------------------------------
    def export_favorites(self, path: Path) -> None:
        write_json_atomic(Path(path), self.favorites)
        log.info("Favoris exportés vers %s", path)

    def import_favorites(self, path: Path, *, replace: bool = False) -> int:
        """Importe un fichier de favoris. Fusionne par défaut. Retourne le nombre de favoris ajoutés."""
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            raise FavoritesError(f"Fichier illisible : {exc}") from exc
        errors = list(_FAV_VALIDATOR.iter_errors(data))
        if errors:
            raise FavoritesError(f"Fichier de favoris non conforme : {errors[0].message}")
        if replace:
            if not any(c["id"] == "default" for c in data["categories"]):
                data["categories"].insert(0, {"id": "default", "name": "Mes favoris"})
            self.favorites = data
            self._save_favorites()
            return len(data["favorites"])

        known_cats = {c["id"] for c in self.favorites["categories"]}
        for c in data["categories"]:
            if c["id"] not in known_cats:
                self.favorites["categories"].append(c)
                known_cats.add(c["id"])
        known_custom = {c["id"] for c in self.favorites["custom_commands"]}
        for c in data["custom_commands"]:
            if c["id"] not in known_custom:
                self.favorites["custom_commands"].append(c)
        added = 0
        for f in data["favorites"]:
            if not self.is_favorite(f["command_id"]):
                if f["category"] not in known_cats:
                    f = {**f, "category": "default"}
                self.favorites["favorites"].append(f)
                added += 1
        self._save_favorites()
        log.info("Favoris importés depuis %s : %d ajouté(s)", path, added)
        return added

    def _save_favorites(self) -> None:
        write_json_atomic(self.favorites_file, self.favorites)

    # --- Historique ------------------------------------------------------------
    def add_history(self, command: str, shell: str, exit_code: int | None = None,
                    command_id: str | None = None) -> None:
        entry: dict[str, Any] = {"time": datetime.now().isoformat(timespec="seconds"),
                                 "command": command, "shell": shell}
        if exit_code is not None:
            entry["exit_code"] = exit_code
        if command_id:
            entry["command_id"] = command_id
        self.history.append(entry)
        if len(self.history) > HISTORY_LIMIT:
            self.history = self.history[-HISTORY_LIMIT:]
        write_json_atomic(self.history_file, self.history)

    def recent_commands(self, limit: int = 50) -> list[dict[str, Any]]:
        """Dernières commandes, de la plus récente à la plus ancienne, sans doublon."""
        seen: set[tuple[str, str]] = set()
        result = []
        for entry in reversed(self.history):
            key = (entry.get("command", ""), entry.get("shell", ""))
            if key in seen:
                continue
            seen.add(key)
            result.append(entry)
            if len(result) >= limit:
                break
        return result

    def clear_history(self) -> None:
        self.history = []
        write_json_atomic(self.history_file, self.history)
