"""Tests réels de l'exécuteur, uniquement avec des commandes en lecture seule."""
import os

import pytest

from src.executor import CommandRunner, Shell, StreamDecoder, split_program


def run_and_collect(qtbot, command, shell, timeout=30000, **kwargs):
    runner = CommandRunner()
    out, err, done = [], [], {}
    runner.output.connect(out.append)
    runner.error_output.connect(err.append)
    runner.finished.connect(lambda code, label: done.update(code=code, label=label))
    with qtbot.waitSignal(runner.finished, timeout=timeout):
        assert runner.run(command, shell, **kwargs)
    return "".join(out), "".join(err), done


def test_cmd_hostname(qtbot):
    out, _, done = run_and_collect(qtbot, "hostname", Shell.CMD)
    assert done["code"] == 0
    assert out.strip().lower() == os.environ["COMPUTERNAME"].lower()


def test_cmd_accents_utf8(qtbot):
    out, _, _ = run_and_collect(qtbot, "echo éàü€", Shell.CMD)
    assert "éàü€" in out


def test_powershell_output_and_error(qtbot):
    out, err, done = run_and_collect(qtbot, "Write-Output 'Prêt'; Get-Item 'C:\\inexistant-wcc'", Shell.POWERSHELL)
    assert "Prêt" in out
    assert "inexistant-wcc" in err
    assert "Terminée" in done["label"]


def test_powershell_streams_are_plain_text(qtbot):
    out, err, done = run_and_collect(
        qtbot, "Write-Warning 'attention'; Write-Host 'hôte'; Get-Item 'C:\\inexistant-wcc'; Write-Output 'fin'",
        Shell.POWERSHELL)
    assert "CLIXML" not in err and "<Objs" not in err
    assert "Get-Item : " in err and "inexistant-wcc" in err
    assert "AVERTISSEMENT : attention" in out and "hôte" in out and "fin" in out
    assert done["code"] == 1                      # une erreur PowerShell -> code 1


def test_powershell_native_exit_code_and_tables(qtbot):
    _, _, done = run_and_collect(qtbot, "cmd /c exit 5", Shell.POWERSHELL)
    assert done["code"] == 5
    out, err, done = run_and_collect(qtbot, "Get-Service | Select-Object -First 3 Name, Status", Shell.POWERSHELL)
    assert done["code"] == 0 and not err and "Name" in out and "Status" in out


def test_powershell_terminating_error(qtbot):
    _, err, done = run_and_collect(qtbot, "throw 'arrêt volontaire'", Shell.POWERSHELL)
    assert "arrêt volontaire" in err and "CLIXML" not in err
    assert done["code"] == 1


def test_exit_code(qtbot):
    _, _, done = run_and_collect(qtbot, "exit /b 3", Shell.CMD)
    assert done["code"] == 3


def test_stop_long_command(qtbot):
    runner = CommandRunner()
    done = {}
    runner.finished.connect(lambda code, label: done.update(label=label))
    assert runner.run("ping -n 30 127.0.0.1", Shell.CMD)
    qtbot.wait(800)
    assert runner.is_running()
    with qtbot.waitSignal(runner.finished, timeout=10000):
        runner.stop()
    assert "Interrompue" in done["label"]


def test_timeout(qtbot):
    _, _, done = run_and_collect(qtbot, "ping -n 30 127.0.0.1", Shell.CMD, timeout_ms=1000)
    assert "Délai dépassé" in done["label"]


def test_sensitive_command_requires_confirmation(qtbot):
    runner = CommandRunner()
    with qtbot.waitSignal(runner.failed, timeout=2000) as blocker:
        assert not runner.run("reg delete HKCU\\Software\\WccTestInexistant /f", Shell.CMD)
    assert "confirmation" in blocker.args[0]
    assert not runner.is_running()


def test_decoder_fallbacks():
    d = StreamDecoder()
    data = "é".encode("utf-8")
    assert d.feed(data[:1]) == "" and d.feed(data[1:]) == "é"   # caractère coupé entre deux morceaux
    oem = StreamDecoder()
    assert oem.feed("Paramètres".encode("cp850")) == "Paramètres"
    u16 = StreamDecoder()
    assert u16.feed("Vérification".encode("utf-16-le")) == "Vérification"


@pytest.mark.parametrize("cmd,expected", [
    ("devmgmt.msc", ("devmgmt.msc", "")),
    ("control /name Microsoft.DeviceManager", ("control", "/name Microsoft.DeviceManager")),
    ('"C:\\Program Files\\x.exe" -a', ("C:\\Program Files\\x.exe", "-a")),
])
def test_split_program(cmd, expected):
    assert split_program(cmd) == expected
