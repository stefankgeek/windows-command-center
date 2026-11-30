import base64

from src.catalog import Command
from src.elevation import console_arguments, relaunch_command
from src.executor import Shell
from src.security import RiskLevel


def test_console_arguments_cmd():
    program, params = console_arguments("ssh -V", Shell.CMD)
    assert program.lower().endswith("cmd.exe")
    assert params == '/s /k "ssh -V"'


def test_console_arguments_powershell():
    program, params = console_arguments("Get-Date", Shell.POWERSHELL)
    assert program.lower().endswith("powershell.exe")
    encoded = params.split()[-1]
    assert base64.b64decode(encoded).decode("utf-16-le") == "Get-Date"
    assert "-NoExit" in params


def test_relaunch_command_points_to_main():
    program, params = relaunch_command()
    assert program.lower().endswith(("python.exe", "pythonw.exe"))
    assert params.strip('"').endswith("main.py")


def test_custom_command_conversion():
    cmd = Command.from_custom({"id": "custom.x", "name": "Mon IP", "type": "cmd", "command": "ipconfig"})
    assert cmd.is_custom and cmd.category == "favorites" and cmd.risk == RiskLevel.STANDARD
    assert not cmd.needs_input
    assert Command.from_custom({"id": "custom.y", "name": "p", "type": "cmd", "command": "ping <hôte>"}).needs_input
