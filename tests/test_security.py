import pytest

from src.security import Confirmation, RiskLevel, classify_text, confirmation_for, confirmation_word, effective_level

I, ST, S, D = RiskLevel.INFORMATION, RiskLevel.STANDARD, RiskLevel.SENSITIVE, RiskLevel.DESTRUCTIVE


@pytest.mark.parametrize("text,level", [
    ("systeminfo", I),
    ("ipconfig /all", I),
    ("Get-Service | Where-Object Status -eq Running", I),
    ("net user", I),
    ("ping -n 4 127.0.0.1 >nul", I),
    ("dir C:\\ 2>&1", I),
    ("ipconfig /flushdns", ST),
    ("dir > liste.txt", ST),
    ("sfc /scannow", S),
    ("sc stop wuauserv", S),
    ("Stop-Service -Name Spooler", S),
    ("ipconfig /release", S),
    ("shutdown /r /t 0", S),
    ("chkdsk C: /f", S),
    ("netsh int ip reset", S),
    ("reg add HKCU\\Software\\Test /v X /d 1", S),
    ("reg delete HKCU\\Software\\Test /f", D),
    ("diskpart", D),
    ("select disk 1\nclean", D),
    ("format D: /fs:ntfs", D),
    ("Remove-Item C:\\Temp -Recurse", D),
    ("del /s /q C:\\Temp\\*", D),
    ("rd /s /q C:\\Temp", D),
    ("bcdedit /set {current} safeboot minimal", D),
    ("Clear-Disk -Number 1 -RemoveData", D),
    ("vssadmin delete shadows /all", D),
    ("robocopy C:\\A D:\\B /MIR", D),
    ("wevtutil cl System", D),
    ("type \"<fichier>\"", I),                     # paramètre à remplacer, pas une redirection
    ("sort < entree.txt > sortie.txt", ST),        # vraie redirection
    ("sc stop <NomService>", S),
    ("net start", I),                              # liste des services démarrés
    ("net start Spooler", S),
    ("start \"\" notepad.exe", ST),
    ("Get-CimInstance -Query \"SELECT * FROM Win32_Process WHERE WorkingSetSize > 100\"", I),
    ("ipconfig /all > \"C:\\Temp\\ip.txt\"", ST),
])
def test_classification(text, level):
    assert classify_text(text) == level


def test_effective_level_never_lowers_declared_risk():
    assert effective_level("destructive", "echo ok") == D
    assert effective_level("information", "reg delete HKCU\\X") == D


def test_confirmation_rules():
    assert confirmation_for(I) is Confirmation.NONE
    assert confirmation_for(ST) is Confirmation.NONE
    assert confirmation_for(S) is Confirmation.CONFIRM
    assert confirmation_for(D) is Confirmation.TYPE_NAME
    assert confirmation_word("reg.exe delete HKCU\\X") == "REG"
    assert confirmation_word('"diskpart" /s x') == "DISKPART"
