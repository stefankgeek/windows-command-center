"""Contrôles du vrai catalogue (data/*.json) sur cette machine."""
import pytest

from src import paths
from src.catalog import load_catalog
from src.categories import COMMAND_CATEGORY_IDS
from src.security import classify_text
from src.system_info import detect_basic, detect_powershell, find_executable

MIN_COMMANDS = 400


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(paths.data_dir())


@pytest.fixture(scope="module")
def sysinfo():
    return detect_powershell(detect_basic())


def _verifiable_here(cmd, info) -> bool:
    """Faux pour les commandes qu'on ne peut pas vérifier sur ce PC (WinRE, Windows 11 seul, option...)."""
    w = info.windows
    if cmd.environment != "windows" or cmd.optional_feature or cmd.editions:
        return False
    if w.is_windows11 and not cmd.windows11 or not w.is_windows11 and not cmd.windows10:
        return False
    return not (cmd.min_build and w.build < cmd.min_build)


def test_catalog_is_valid(catalog):
    assert catalog.ok, "\n".join(str(i) for i in catalog.issues)


def test_catalog_size_and_categories(catalog):
    assert len(catalog) >= MIN_COMMANDS
    counts = catalog.count_by_category()
    empty = [cid for cid in COMMAND_CATEGORY_IDS if counts.get(cid, 0) == 0]
    assert not empty, f"catégories vides : {empty}"


def test_declared_risk_not_lower_than_detected(catalog):
    wrong = [f"{c.id}: déclaré {c.risk.label}, détecté {classify_text(c.command).label}"
             for c in catalog.all() if classify_text(c.command) > c.risk]
    assert not wrong, "\n".join(wrong)


def test_placeholders_require_input(catalog):
    wrong = [c.id for c in catalog.all() if "<" in c.command and not c.needs_input]
    assert not wrong, wrong


def test_required_executables_exist(catalog, sysinfo):
    missing = [f"{c.id}: {exe}" for c in catalog.all() if _verifiable_here(c, sysinfo)
               for exe in c.requires_executables if not find_executable(exe)]
    assert not missing, "\n".join(missing)


def test_required_powershell_commands_exist(catalog, sysinfo):
    assert sysinfo.ps_detected
    missing = [f"{c.id}: {name}" for c in catalog.all() if _verifiable_here(c, sysinfo)
               for name in c.requires_ps_commands if name.lower() not in sysinfo.ps_commands]
    missing += [f"{c.id}: module {m}" for c in catalog.all() if _verifiable_here(c, sysinfo)
                for m in c.requires_ps_modules if m.lower() not in sysinfo.ps_modules]
    assert not missing, "\n".join(missing)
