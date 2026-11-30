import json

import pytest

from src.settings import FavoritesError, UserStore


def test_settings_persist(isolated_user_dir):
    store = UserStore()
    store.set("font_size", 12)
    assert UserStore().get("font_size") == 12
    assert UserStore().get("default_shell") == "powershell"


def test_favorites_lifecycle(isolated_user_dir):
    store = UserStore()
    cid = store.add_category("Réseau perso")
    store.add_favorite("cmd.hostname", cid, "Nom du PC")
    store.add_favorite("cmd.hostname", cid)  # pas de doublon
    assert store.is_favorite("cmd.hostname")
    assert len(store.favorites_in(cid)) == 1
    store.update_favorite("cmd.hostname", description="Nouveau texte")
    assert store.favorites_in(cid)[0]["description"] == "Nouveau texte"
    store.delete_category(cid)
    assert store.favorites_in("default")[0]["command_id"] == "cmd.hostname"
    store.remove_favorite("cmd.hostname")
    assert not UserStore().is_favorite("cmd.hostname")
    with pytest.raises(FavoritesError):
        store.delete_category("default")


def test_custom_command_and_export_import(isolated_user_dir, tmp_path):
    store = UserStore()
    cid = store.save_custom_command({"name": "Mon IP", "type": "cmd", "command": "ipconfig"})
    store.add_favorite(cid)
    export = tmp_path / "fav.json"
    store.export_favorites(export)

    other = UserStore(tmp_path / "autre")
    assert other.import_favorites(export) == 1
    assert other.custom_commands()[0]["command"] == "ipconfig"
    assert other.import_favorites(export) == 0  # fusion sans doublon

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"format": "autre"}), encoding="utf-8")
    with pytest.raises(FavoritesError):
        other.import_favorites(bad)
    with pytest.raises(FavoritesError):
        store.save_custom_command({"name": "", "type": "cmd", "command": "x"})


def test_history_limit_and_recent(isolated_user_dir):
    store = UserStore()
    for i in range(510):
        store.add_history(f"echo {i % 3}", "cmd", 0)
    assert len(store.history) == 500
    recent = store.recent_commands()
    assert [r["command"] for r in recent] == ["echo 2", "echo 1", "echo 0"]


def test_corrupted_file_is_set_aside(isolated_user_dir):
    isolated_user_dir.mkdir(parents=True, exist_ok=True)
    (isolated_user_dir / "favorites.json").write_text("{ pas du json", encoding="utf-8")
    store = UserStore()
    assert store.favorites["favorites"] == []
    assert list(isolated_user_dir.glob("favorites.corrompu-*.json"))
