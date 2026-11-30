"""Consoles externes (commandes interactives) et relance du programme en administrateur."""
from __future__ import annotations

import base64
import ctypes
import subprocess
import sys
from pathlib import Path

from src import paths
from src.executor import Shell, cmd_exe, powershell_exe
from src.logger import get_logger

log = get_logger("elevation")
CREATE_NEW_CONSOLE = 0x00000010


def _shell_execute(verb: str, program: str, params: str, cwd: str | None = None) -> bool:
    try:
        result = ctypes.windll.shell32.ShellExecuteW(None, verb, program, params, cwd, 1)  # type: ignore[attr-defined]
    except (AttributeError, OSError) as exc:
        log.error("ShellExecute impossible : %s", exc)
        return False
    return result > 32  # <= 32 : erreur, ou élévation refusée par l'utilisateur


def console_arguments(command: str, shell: Shell | str) -> tuple[str, str]:
    """Programme et paramètres pour exécuter la commande dans une console qui reste ouverte."""
    shell = Shell(shell)
    if shell == Shell.POWERSHELL:
        encoded = base64.b64encode(command.encode("utf-16-le")).decode("ascii")
        return powershell_exe(), f"-NoExit -NoProfile -ExecutionPolicy Bypass -EncodedCommand {encoded}"
    # cmd /s /k "..." : les guillemets extérieurs sont retirés, le reste est exécuté tel quel.
    return cmd_exe(), f'/s /k "{command}"'


def open_console(command: str = "", shell: Shell | str = Shell.CMD, *, elevated: bool = False) -> bool:
    """Ouvre une nouvelle fenêtre de console (éventuellement administrateur) qui exécute la commande."""
    shell = Shell(shell)
    if not command:
        program = powershell_exe() if shell == Shell.POWERSHELL else cmd_exe()
        params = "-NoExit -NoProfile" if shell == Shell.POWERSHELL else ""
    else:
        program, params = console_arguments(command, shell)
    log.info("Console externe (%s, administrateur=%s) : %s", shell.value, elevated, command)
    if elevated:
        return _shell_execute("runas", program, params)
    try:
        subprocess.Popen(f'"{program}" {params}', creationflags=CREATE_NEW_CONSOLE)
        return True
    except OSError as exc:
        log.error("Ouverture de la console impossible : %s", exc)
        return False


def relaunch_command() -> tuple[str, str]:
    """Programme et paramètres pour relancer Windows Command Center."""
    if paths.is_frozen():
        return sys.executable, ""
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    program = str(pythonw if pythonw.exists() else exe)
    return program, f'"{paths.app_root() / "main.py"}"'


def relaunch_as_admin() -> bool:
    """Relance le programme avec élévation (fenêtre UAC). True si le nouveau processus a démarré."""
    program, params = relaunch_command()
    ok = _shell_execute("runas", program, params, str(paths.app_root()))
    log.info("Relance en administrateur : %s", "démarrée" if ok else "annulée ou impossible")
    return ok
