"""Détection du système : version de Windows, droits, exécutables, modules PowerShell,
informations du tableau de bord, et disponibilité des commandes du catalogue.

Les fonctions sont synchrones (testables) ; SystemDetector les exécute en
arrière-plan pour ne jamais bloquer l'interface.
"""
from __future__ import annotations

import ctypes
import json
import os
import platform
import shutil
import subprocess
import winreg
from dataclasses import dataclass, field
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from src.executor import CREATE_NO_WINDOW, powershell_exe, system32
from src.logger import get_logger

log = get_logger("system")

# Commandes internes de cmd.exe (pas d'exécutable à rechercher).
CMD_BUILTINS = {
    "assoc", "break", "call", "cd", "chdir", "cls", "color", "copy", "date", "del", "dir",
    "echo", "endlocal", "erase", "exit", "for", "ftype", "goto", "if", "md", "mkdir",
    "mklink", "move", "path", "pause", "popd", "prompt", "pushd", "rd", "ren", "rename",
    "rmdir", "set", "setlocal", "shift", "start", "time", "title", "type", "ver",
    "verify", "vol",
}


@dataclass
class WindowsVersion:
    product_name: str = "Windows"
    display_version: str = ""
    build: int = 0
    ubr: int = 0
    edition_id: str = ""
    installation_type: str = ""

    @property
    def is_windows11(self) -> bool:
        return self.build >= 22000

    @property
    def major_label(self) -> str:
        return "Windows 11" if self.is_windows11 else "Windows 10" if self.build >= 10240 else "Windows"

    @property
    def full_build(self) -> str:
        return f"{self.build}.{self.ubr}" if self.ubr else str(self.build)


@dataclass
class SystemInfo:
    windows: WindowsVersion = field(default_factory=WindowsVersion)
    os_64bit: bool = True
    architecture: str = ""
    is_admin: bool = False
    ps_version: str = ""
    ps_modules: set[str] = field(default_factory=set)
    ps_commands: set[str] = field(default_factory=set)
    ps_detected: bool = False
    _exe_cache: dict[str, bool] = field(default_factory=dict, repr=False)

    def has_executable(self, name: str) -> bool:
        key = name.lower()
        if key not in self._exe_cache:
            self._exe_cache[key] = find_executable(name)
        return self._exe_cache[key]


# --- Détection de base (rapide, < 50 ms) ------------------------------------------

def read_windows_version() -> WindowsVersion:
    v = WindowsVersion()
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as key:
            def get(name: str, default: Any = "") -> Any:
                try:
                    return winreg.QueryValueEx(key, name)[0]
                except OSError:
                    return default
            v.product_name = str(get("ProductName", "Windows"))
            v.display_version = str(get("DisplayVersion", "") or get("ReleaseId", ""))
            v.build = int(get("CurrentBuildNumber", 0) or get("CurrentBuild", 0) or 0)
            v.ubr = int(get("UBR", 0) or 0)
            v.edition_id = str(get("EditionID", ""))
            v.installation_type = str(get("InstallationType", ""))
    except OSError as exc:
        log.error("Lecture de la version de Windows impossible : %s", exc)
        v.build = int(platform.version().split(".")[-1] or 0) if platform.version() else 0
    # Windows 11 conserve « Windows 10 » dans ProductName : on corrige.
    if v.is_windows11 and v.product_name.startswith("Windows 10"):
        v.product_name = "Windows 11" + v.product_name[len("Windows 10"):]
    return v


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return False


def os_architecture() -> tuple[bool, str]:
    arch = os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE", "")
    is64 = arch.upper() in ("AMD64", "ARM64", "IA64")
    labels = {"AMD64": "x64 (64 bits)", "ARM64": "ARM64 (64 bits)", "X86": "x86 (32 bits)"}
    return is64, labels.get(arch.upper(), arch or platform.machine())


def find_executable(name: str) -> bool:
    if name.lower() in CMD_BUILTINS:
        return True
    if shutil.which(name):
        return True
    base = name if "." in name else name + ".exe"
    candidates = [system32() / base, system32().parent / "Sysnative" / base, system32().parent / base]
    return any(p.exists() for p in candidates)


def detect_basic() -> SystemInfo:
    info = SystemInfo()
    info.windows = read_windows_version()
    info.os_64bit, info.architecture = os_architecture()
    info.is_admin = is_admin()
    return info


# --- Détection PowerShell et tableau de bord (lentes : en arrière-plan) ------------

def _run_powershell_json(script: str, timeout: int = 90) -> Any:
    full = ("$ProgressPreference='SilentlyContinue';"
            "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);" + script)
    proc = subprocess.run(
        [powershell_exe(), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-Command", full],
        capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)
    text = proc.stdout.decode("utf-8", errors="replace").strip()
    if not text:
        raise RuntimeError(proc.stderr.decode("utf-8", errors="replace").strip() or "aucune sortie")
    return json.loads(text)


PS_INVENTORY_SCRIPT = r"""
$mods = Get-Module -ListAvailable | Select-Object -ExpandProperty Name -Unique
$cmds = Get-Command -CommandType Cmdlet,Function -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Name -Unique
[pscustomobject]@{
  version  = $PSVersionTable.PSVersion.ToString()
  modules  = @($mods)
  commands = @($cmds)
} | ConvertTo-Json -Compress -Depth 3
"""


def detect_powershell(info: SystemInfo) -> SystemInfo:
    try:
        data = _run_powershell_json(PS_INVENTORY_SCRIPT, timeout=120)
        info.ps_version = data.get("version", "")
        info.ps_modules = {m.lower() for m in data.get("modules") or []}
        info.ps_commands = {c.lower() for c in data.get("commands") or []}
        info.ps_detected = True
        log.info("PowerShell %s : %d modules, %d commandes",
                 info.ps_version, len(info.ps_modules), len(info.ps_commands))
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
        log.error("Inventaire PowerShell impossible : %s", exc)
    return info


DASHBOARD_SCRIPT = r"""
function Try-Get([scriptblock]$b) { try { & $b } catch { $null } }
$os  = Try-Get { Get-CimInstance Win32_OperatingSystem }
$cs  = Try-Get { Get-CimInstance Win32_ComputerSystem }
$cpu = Try-Get { Get-CimInstance Win32_Processor | Select-Object -First 1 }
$gpu = Try-Get { @(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }) }
$disks = Try-Get { @(Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
  [pscustomobject]@{ drive=$_.DeviceID; label=$_.VolumeName; fs=$_.FileSystem; size=[int64]$_.Size; free=[int64]$_.FreeSpace } }) }
$physical = Try-Get { @(Get-CimInstance Win32_DiskDrive | ForEach-Object {
  [pscustomobject]@{ model=$_.Model; size=[int64]$_.Size; interface=$_.InterfaceType } }) }
$ips = Try-Get { @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
  Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
  ForEach-Object { [pscustomobject]@{ address=$_.IPAddress; interface=$_.InterfaceAlias } }) }
$fw = Try-Get { @(Get-NetFirewallProfile -ErrorAction Stop | ForEach-Object {
  [pscustomobject]@{ profile=$_.Name; enabled=[bool]$_.Enabled } }) }
$def = Try-Get { $m = Get-MpComputerStatus -ErrorAction Stop
  [pscustomobject]@{ antivirus=[bool]$m.AntivirusEnabled; realtime=[bool]$m.RealTimeProtectionEnabled;
                     signatures=[string]$m.AntivirusSignatureLastUpdated } }
$uptime = if ($os) { [int64]((Get-Date) - $os.LastBootUpTime).TotalSeconds } else { $null }
[pscustomobject]@{
  computer   = $env:COMPUTERNAME
  user       = "$env:USERDOMAIN\$env:USERNAME"
  os_caption = if ($os) { $os.Caption } else { $null }
  os_arch    = if ($os) { $os.OSArchitecture } else { $null }
  cpu        = if ($cpu) { $cpu.Name.Trim() } else { $null }
  cpu_cores  = if ($cpu) { $cpu.NumberOfCores } else { $null }
  cpu_threads= if ($cpu) { $cpu.NumberOfLogicalProcessors } else { $null }
  ram_total  = if ($cs) { [int64]$cs.TotalPhysicalMemory } else { $null }
  ram_free   = if ($os) { [int64]$os.FreePhysicalMemory * 1024 } else { $null }
  gpus       = $gpu
  disks      = $disks
  physical_disks = $physical
  ips        = $ips
  firewall   = $fw
  defender   = $def
  uptime_seconds = $uptime
} | ConvertTo-Json -Compress -Depth 4
"""


def collect_dashboard() -> dict[str, Any]:
    """Informations du tableau de bord (lecture seule). Les valeurs indisponibles valent None."""
    try:
        data = _run_powershell_json(DASHBOARD_SCRIPT, timeout=60)
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
        log.error("Collecte du tableau de bord impossible : %s", exc)
        data = {"computer": os.environ.get("COMPUTERNAME"),
                "user": f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}",
                "error": str(exc)}
    for key in ("gpus", "disks", "physical_disks", "ips", "firewall"):
        value = data.get(key)
        if isinstance(value, (dict, str)):  # ConvertTo-Json aplatit les tableaux d'un seul élément
            data[key] = [value]
        elif value is None:
            data[key] = []
    return data


def format_bytes(n: int | None) -> str:
    if n is None:
        return "—"
    size = float(n)
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if size < 1024 or unit == "To":
            return f"{size:.0f} {unit}" if unit == "o" else f"{size:.1f} {unit}".replace(".", ",")
        size /= 1024
    return str(n)


def format_uptime(seconds: int | None) -> str:
    if seconds is None:
        return "—"
    days, rest = divmod(int(seconds), 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    parts = []
    if days:
        parts.append(f"{days} j")
    parts.append(f"{hours} h")
    parts.append(f"{minutes:02d} min")
    return " ".join(parts)


# --- Disponibilité des commandes ---------------------------------------------------

@dataclass
class Availability:
    available: bool
    reason: str = ""
    needs_admin: bool = False


def check_availability(cmd, info: SystemInfo) -> Availability:
    """cmd : src.catalog.Command. Indique si la commande est utilisable sur ce PC, et pourquoi."""
    needs_admin = cmd.privilege == "admin" and not info.is_admin
    w = info.windows
    if cmd.environment == "winre":
        return Availability(False, "Disponible uniquement dans l'environnement de récupération Windows "
                                   "(WinRE) : démarrez sur les options de récupération avancées.", needs_admin)
    if w.is_windows11 and not cmd.windows11:
        return Availability(False, "Cette commande n'est pas disponible sous Windows 11.", needs_admin)
    if not w.is_windows11 and not cmd.windows10:
        return Availability(False, "Cette commande nécessite Windows 11.", needs_admin)
    if cmd.min_build and w.build and w.build < cmd.min_build:
        return Availability(False, f"Nécessite Windows build {cmd.min_build} ou ultérieur "
                                   f"(build actuel : {w.build}).", needs_admin)
    if cmd.editions and w.edition_id:
        if not any(w.edition_id.lower().startswith(e.lower()) for e in cmd.editions):
            return Availability(False, f"Non disponible dans l'édition « {w.edition_id} » "
                                       f"(éditions : {', '.join(cmd.editions)}).", needs_admin)
    feature = f" Fonctionnalité facultative à installer : {cmd.optional_feature}." if cmd.optional_feature else ""
    for exe in cmd.requires_executables:
        if not info.has_executable(exe):
            return Availability(False, f"Programme « {exe} » introuvable sur ce PC.{feature}", needs_admin)
    if info.ps_detected:
        for mod in cmd.requires_ps_modules:
            if mod.lower() not in info.ps_modules:
                return Availability(False, f"Module PowerShell « {mod} » non installé.{feature}", needs_admin)
        for name in cmd.requires_ps_commands:
            if name.lower() not in info.ps_commands:
                return Availability(False, f"Commande PowerShell « {name} » introuvable.{feature}", needs_admin)
    reason = "Droits administrateur nécessaires : relancez le programme en tant qu'administrateur." \
        if needs_admin else ""
    return Availability(True, reason, needs_admin)


# --- Exécution en arrière-plan ---------------------------------------------------

class _Signals(QObject):
    done = Signal(object)
    error = Signal(str)


class _Task(QRunnable):
    def __init__(self, fn, *args) -> None:
        super().__init__()
        self.fn, self.args = fn, args
        self.signals = _Signals()

    def run(self) -> None:
        try:
            result = self.fn(*self.args)
        except Exception as exc:  # noqa: BLE001 - toute erreur est remontée à l'interface
            log.exception("Tâche en arrière-plan en échec")
            self.signals.error.emit(str(exc))
            return
        self.signals.done.emit(result)


def run_in_background(fn, *args, on_done=None, on_error=None) -> _Task:
    """Exécute fn(*args) dans le pool de threads Qt ; les rappels arrivent dans le thread de l'interface."""
    task = _Task(fn, *args)
    if on_done:
        task.signals.done.connect(on_done)
    if on_error:
        task.signals.error.connect(on_error)
    task.setAutoDelete(False)
    _running.add(task)
    task.signals.done.connect(lambda *_: _running.discard(task))
    task.signals.error.connect(lambda *_: _running.discard(task))
    QThreadPool.globalInstance().start(task)
    return task


_running: set[_Task] = set()


class SystemDetector(QObject):
    """Détecte le système au démarrage sans bloquer l'interface.

    basic_ready : émis immédiatement (version, droits, architecture).
    powershell_ready : inventaire des modules / commandes PowerShell terminé.
    dashboard_ready : informations du tableau de bord collectées.
    """

    basic_ready = Signal(object)       # SystemInfo
    powershell_ready = Signal(object)  # SystemInfo
    dashboard_ready = Signal(dict)
    error = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.info: SystemInfo = detect_basic()

    def start(self) -> None:
        self.basic_ready.emit(self.info)
        run_in_background(detect_powershell, self.info,
                          on_done=self.powershell_ready.emit, on_error=self.error.emit)
        self.refresh_dashboard()

    def refresh_dashboard(self) -> None:
        run_in_background(collect_dashboard, on_done=self.dashboard_ready.emit, on_error=self.error.emit)
