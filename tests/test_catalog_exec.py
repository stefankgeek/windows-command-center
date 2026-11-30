"""Exécution réelle d'un échantillon de commandes du catalogue (lecture seule, sans droits administrateur)."""
import json

import pytest

from src import paths
from src.catalog import load_catalog
from src.executor import CommandRunner, Shell
from src.security import RiskLevel

SAMPLE = [
    "cmd.ver", "cmd.set", "files.dir", "net.ipconfig-all", "net.getmac", "proc.tasklist", "svc.sc-query",
    "reg.query-run", "sys.ps-hotfix", "sys.whoami", "disk.ps-volume", "hw.cpu", "hw.ram-usage",
    "diag.live-usage", "users.net-user", "wmi.logicaldisk", "fw.state", "net.ps-adapter", "ps.version",
    "drv.pnputil-enum", "netsh.int-show",
]


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(paths.data_dir())


@pytest.mark.parametrize("command_id", SAMPLE)
def test_sample_command_runs(qtbot, catalog, command_id):
    cmd = catalog.get(command_id)
    assert cmd is not None, command_id
    assert cmd.effective_risk == RiskLevel.INFORMATION and cmd.privilege == "user" and not cmd.needs_input
    runner = CommandRunner()
    out, err, done = [], [], {}
    runner.output.connect(out.append)
    runner.error_output.connect(err.append)
    runner.finished.connect(lambda code, label: done.update(code=code))
    shell = Shell.POWERSHELL if cmd.type == "powershell" else Shell.CMD
    with qtbot.waitSignal(runner.finished, timeout=60000):
        assert runner.run(cmd.command, shell)
    assert done["code"] == 0, "".join(err)
    assert "".join(out).strip(), "aucune sortie"
    assert not "".join(err).strip()


def test_synonyms_file_is_valid():
    with open(paths.data_dir() / "synonyms.json", encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["file_version"] == 1
    for key, values in data["synonyms"].items():
        assert key == key.lower() and values and all(isinstance(v, str) and v for v in values), key
