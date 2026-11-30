"""Emplacements des fichiers, en développement comme dans l'EXE PyInstaller.

- Catalogue : <dossier de l'EXE>/data s'il existe (catalogue modifiable par
  l'utilisateur), sinon le catalogue embarqué dans l'EXE.
- Données utilisateur (paramètres, favoris, historique) : %APPDATA%/WindowsCommandCenter
- Journaux et exports : à côté du programme si le dossier est accessible en
  écriture, sinon dans %LOCALAPPDATA%/WindowsCommandCenter.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from src.version import APP_NAME


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_root() -> Path:
    """Dossier du programme (dossier de l'EXE, ou racine du projet)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def bundle_root() -> Path:
    """Dossier des ressources embarquées (identique à app_root en développement)."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return app_root()


def data_dir() -> Path:
    external = app_root() / "data"
    if external.is_dir():
        return external
    return bundle_root() / "data"


def resource(*parts: str) -> Path:
    """Chemin d'une ressource (icons/, assets/...)."""
    return bundle_root().joinpath(*parts)


def _is_writable(folder: Path) -> bool:
    """Vrai si l'on peut créer un fichier dans le dossier. Une seule tentative.

    Ne pas utiliser tempfile ici : sous Windows, face à un dossier protégé (Program Files),
    tempfile réessaie indéfiniment et bloque le démarrage à 100 % du processeur.
    """
    probe = Path(folder) / f".wcc_test_ecriture_{os.getpid()}_{uuid.uuid4().hex}"
    try:
        Path(folder).mkdir(parents=True, exist_ok=True)
        fd = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        os.unlink(probe)
        return True
    except OSError:
        return False


def _local_fallback(name: str) -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_NAME / name


def _writable_dir(name: str) -> Path:
    preferred = app_root() / name
    if _is_writable(preferred):
        return preferred
    fallback = _local_fallback(name)
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def logs_dir() -> Path:
    return _writable_dir("logs")


def exports_dir() -> Path:
    return _writable_dir("exports")


def user_dir() -> Path:
    """Dossier des données utilisateur (%APPDATA%/WindowsCommandCenter)."""
    override = os.environ.get("WCC_USER_DIR")  # utilisé par les tests
    if override:
        folder = Path(override)
    else:
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        folder = Path(base) / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder
