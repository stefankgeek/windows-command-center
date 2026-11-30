"""Emplacements des fichiers : un dossier protégé en écriture ne doit jamais bloquer le démarrage.

Bug 1.0.3 : tempfile réessaie à l'infini (100 % processeur) sur un dossier Windows protégé ;
l'EXE installé dans Program Files restait invisible, bloqué avant d'ouvrir sa fenêtre.
"""
import getpass
import subprocess
import threading
from pathlib import Path

import pytest

from src import paths


@pytest.fixture
def readonly_dir(tmp_path):
    """Dossier où l'utilisateur courant n'a pas le droit de créer de fichier (comme Program Files)."""
    folder = tmp_path / "protege"
    folder.mkdir()
    user = getpass.getuser()
    subprocess.run(["icacls", str(folder), "/deny", f"{user}:(W,AD,WD)"], check=True, capture_output=True)
    yield folder
    subprocess.run(["icacls", str(folder), "/remove:d", user], capture_output=True)


def call_with_timeout(fn, *args, timeout=10):
    result = {}
    t = threading.Thread(target=lambda: result.update(value=fn(*args)), daemon=True)
    t.start()
    t.join(timeout)
    assert not t.is_alive(), f"{fn.__name__} bloqué plus de {timeout} s"
    return result["value"]


def test_is_writable_on_protected_folder_returns_false_quickly(readonly_dir):
    assert call_with_timeout(paths._is_writable, readonly_dir) is False


def test_is_writable_on_normal_folder(tmp_path):
    assert paths._is_writable(tmp_path) is True
    assert list(tmp_path.iterdir()) == []      # aucun fichier de test laissé derrière


def test_logs_fall_back_to_localappdata_when_app_folder_protected(readonly_dir, monkeypatch, tmp_path):
    app = readonly_dir.parent
    (app / "logs").mkdir(exist_ok=True)
    subprocess.run(["icacls", str(app / "logs"), "/deny", f"{getpass.getuser()}:(W,AD,WD)"], check=True, capture_output=True)
    monkeypatch.setattr(paths, "app_root", lambda: app)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    try:
        folder = call_with_timeout(paths.logs_dir)
        assert folder == tmp_path / "local" / "WindowsCommandCenter" / "logs"
        assert folder.is_dir()
    finally:
        subprocess.run(["icacls", str(app / "logs"), "/remove:d", getpass.getuser()], capture_output=True)


def test_settings_write_fails_fast_on_protected_folder(readonly_dir):
    """Enregistrer les paramètres dans un dossier protégé : erreur immédiate, jamais de blocage."""
    from src.settings import write_json_atomic

    def attempt():
        try:
            write_json_atomic(readonly_dir / "settings.json", {"a": 1})
            return "écrit"
        except OSError:
            return "erreur"
    assert call_with_timeout(attempt) == "erreur"


def test_missing_protected_parent(readonly_dir):
    """Le dossier n'existe pas et ne peut pas être créé : réponse immédiate, pas d'exception."""
    assert call_with_timeout(paths._is_writable, readonly_dir / "logs") is False
