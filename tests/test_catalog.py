from pathlib import Path

from src.catalog import load_catalog, main
from src.security import RiskLevel

FIX = Path(__file__).parent / "fixtures"


def test_valid_catalog_loads():
    cat = load_catalog(FIX / "catalog_ok")
    assert cat.ok, [str(i) for i in cat.issues]
    assert len(cat) == 3
    host = cat.get("cmd.hostname")
    assert host.risk == RiskLevel.INFORMATION
    assert host.categories == ["system", "cmd", "network"]
    assert {c.id for c in cat.by_category("network")} == {"cmd.hostname"}
    assert cat.get("ps.get-date").parameters[0].name == "-Format"
    assert cat.count_by_category()["gui_tools"] == 1


def test_invalid_entries_are_reported_and_skipped():
    cat = load_catalog(FIX / "catalog_bad")
    messages = " | ".join(str(i) for i in cat.issues)
    assert "JSON invalide" in messages                # broken.json
    assert "déjà utilisé" in messages                 # doublon d'identifiant
    assert "cmd.incomplete" in messages               # champs manquants / catégorie inconnue
    assert list(cat.commands) == ["cmd.ver"]          # la commande valide reste utilisable


def test_cli_validation_exit_codes(capsys):
    assert main([str(FIX / "catalog_ok")]) == 0
    assert main([str(FIX / "catalog_bad")]) == 1
    assert "problème" in capsys.readouterr().out
