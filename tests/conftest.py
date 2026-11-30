import pytest


@pytest.fixture(autouse=True)
def isolated_user_dir(tmp_path, monkeypatch):
    """Les tests n'écrivent jamais dans le vrai %APPDATA%."""
    folder = tmp_path / "userdata"
    monkeypatch.setenv("WCC_USER_DIR", str(folder))
    return folder
