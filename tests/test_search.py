import pytest

from src import paths
from src.catalog import load_catalog
from src.search import SearchIndex, matches_filter, normalize


@pytest.fixture(scope="module")
def index():
    return SearchIndex(load_catalog(paths.data_dir()).all())


def ids(results, n=10):
    return [r.command.id for r in results[:n]]


def test_normalize():
    assert normalize("Réparer Windows’") == "reparer windows'"


def test_repair_windows_proposes_expected_commands(index):
    top = ids(index.search("réparer Windows"), 8)
    for expected in ("rep.sfc", "rep.dism-restorehealth", "rep.dism-scanhealth"):
        assert expected in top, top
    assert any(i.startswith("disk.chkdsk") or i == "rep.chkdsk-spotfix" for i in ids(index.search("réparer Windows"), 15))


def test_exact_name_first(index):
    assert ids(index.search("ipconfig /all"), 1) == ["net.ipconfig-all"]
    assert ids(index.search("tasklist"), 1) == ["proc.tasklist"]


def test_search_in_aliases_and_parameters(index):
    assert "net.getmac" in ids(index.search("adresse mac"))
    assert "files.robocopy-mir" in ids(index.search("miroir"))


def test_filters(index):
    res = index.search("service", "powershell")
    assert res and all(r.command.type == "powershell" for r in res)
    res = index.search("disque", "admin")
    assert res and all(r.command.privilege == "admin" for r in res)
    assert all(matches_filter(r.command, "network") for r in index.search("dns", "network"))


def test_empty_and_unknown(index):
    assert index.search("   ") == []
    assert index.search("zzzqqq-inexistant") == []
