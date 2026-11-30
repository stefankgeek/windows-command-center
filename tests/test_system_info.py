from pathlib import Path

from src.catalog import load_catalog
from src.system_info import (SystemInfo, WindowsVersion, check_availability, detect_basic,
                             detect_powershell, find_executable, format_bytes, format_uptime)

FIX = Path(__file__).parent / "fixtures"


def test_detect_basic_reads_real_system():
    info = detect_basic()
    assert info.windows.build >= 10240
    assert info.windows.product_name.startswith("Windows")
    assert info.architecture
    assert isinstance(info.is_admin, bool)


def test_find_executable():
    assert find_executable("ipconfig.exe")
    assert find_executable("dir")            # commande interne de cmd
    assert find_executable("devmgmt.msc")
    assert not find_executable("programme-inexistant-wcc.exe")


def test_powershell_inventory():
    info = detect_powershell(detect_basic())
    assert info.ps_detected
    assert "get-date" in info.ps_commands
    assert "microsoft.powershell.management" in info.ps_modules


def test_availability_rules():
    cat = load_catalog(FIX / "catalog_ok")
    host = cat.get("cmd.hostname")
    win10 = SystemInfo(windows=WindowsVersion(build=19045, edition_id="Professional"))
    assert check_availability(host, win10).available

    host.environment = "winre"
    assert "WinRE" in check_availability(host, win10).reason
    host.environment = "windows"

    host.windows10 = False
    assert check_availability(host, win10).reason == "Cette commande nécessite Windows 11."
    host.windows10 = True

    host.editions = ["Enterprise"]
    assert not check_availability(host, win10).available
    host.editions = []

    host.requires_executables = ["inexistant-wcc.exe"]
    host.optional_feature = "Outils RSAT"
    res = check_availability(host, win10)
    assert not res.available and "RSAT" in res.reason
    host.requires_executables = []

    host.privilege = "admin"
    res = check_availability(host, win10)
    assert res.available and res.needs_admin


def test_dashboard_lists_are_normalized():
    from src.system_info import collect_dashboard
    data = collect_dashboard()
    for key in ("gpus", "disks", "physical_disks", "ips", "firewall"):
        assert isinstance(data[key], list), key
    assert data["computer"]


def test_formatting():
    assert format_bytes(512) == "512 o"
    assert format_bytes(16 * 1024**3) == "16,0 Go"
    assert format_uptime(90061) == "1 j 1 h 01 min"
