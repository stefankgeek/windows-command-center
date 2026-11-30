"""Exécution des commandes CMD / PowerShell / DISKPART avec QProcess (non bloquant)
et lancement des outils graphiques Windows.

- La sortie est transmise en temps réel (signaux output / error_output).
- Décodage : UTF-8 (on force la page de codes 65001), avec bascule automatique
  vers UTF-16 (sortie de sfc, par exemple) ou vers la page OEM de la console
  si le programme n'écrit pas en UTF-8.
- stop() arrête la commande ET ses processus enfants (taskkill /T).
- Garde-fou : une commande sensible ou destructive n'est jamais exécutée sans
  confirmed=True (la confirmation est demandée par l'interface).
"""
from __future__ import annotations

import base64
import codecs
import ctypes
import os
import subprocess
import tempfile
import time
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from src.logger import get_logger
from src.security import RiskLevel, classify_text

log = get_logger("executor")

CREATE_NO_WINDOW = 0x08000000


class Shell(str, Enum):
    CMD = "cmd"
    POWERSHELL = "powershell"
    DISKPART = "diskpart"


def system32() -> Path:
    windir = os.environ.get("SystemRoot", r"C:\Windows")
    return Path(windir) / "System32"


def oem_codec() -> str:
    try:
        cp = ctypes.windll.kernel32.GetOEMCP()  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        cp = 850
    name = f"cp{cp}"
    try:
        codecs.lookup(name)
        return name
    except LookupError:
        return "cp850"


class StreamDecoder:
    """Décodeur incrémental tolérant : UTF-8, sinon UTF-16 LE, sinon page OEM."""

    def __init__(self) -> None:
        self.mode: str | None = None  # None (à déterminer), "utf-8", "utf-16-le", OEM
        self._pending = b""
        self._u16 = None

    @staticmethod
    def _looks_utf16(data: bytes) -> bool:
        sample = data[:200]
        if len(sample) < 4:
            return False
        if sample.startswith(codecs.BOM_UTF16_LE):
            return True
        odd = sample[1::2]
        return odd.count(0) >= len(odd) * 0.6

    def feed(self, data: bytes) -> str:
        if not data:
            return ""
        if self.mode is None and self._looks_utf16(self._pending + data):
            self.mode = "utf-16-le"
            self._u16 = codecs.getincrementaldecoder("utf-16-le")(errors="replace")
        if self.mode == "utf-16-le":
            data, self._pending = self._pending + data, b""
            return self._u16.decode(data).lstrip("﻿")  # type: ignore[union-attr]
        if self.mode not in (None, "utf-8"):
            return (self._pending + data).decode(self.mode, errors="replace")

        data = self._pending + data
        self._pending = b""
        try:
            text = data.decode("utf-8")
            self.mode = self.mode or ("utf-8" if any(b > 0x7F for b in data) else None)
            return text
        except UnicodeDecodeError as exc:
            if exc.reason == "unexpected end of data" and exc.start >= len(data) - 3:
                self._pending = data[exc.start:]
                return data[:exc.start].decode("utf-8")
            if self.mode == "utf-8":
                return data.decode("utf-8", errors="replace")
            self.mode = oem_codec()
            return data.decode(self.mode, errors="replace")

    def flush(self) -> str:
        rest, self._pending = self._pending, b""
        if self.mode == "utf-16-le" and self._u16 is not None:
            return self._u16.decode(rest, final=True)
        return rest.decode("utf-8", errors="replace") if rest else ""


# Enveloppe PowerShell : avec -EncodedCommand et des flux redirigés, powershell.exe écrit
# ses erreurs au format CLIXML (illisible). On capture donc tous les flux (*>&1) et on
# écrit nous-mêmes les erreurs en texte sur stderr ; avertissements et messages vont sur stdout.
# Out-String -Width évite que les tableaux soient tronqués à 80 colonnes.
_PS_WRAPPER = r"""$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$OutputEncoding=[Console]::OutputEncoding
$global:__wccErr = $false
function __wccErrText($e) {
  if ($e.FullyQualifiedErrorId -like 'NativeCommandError*') { return $e.Exception.Message }
  $cmd = $e.InvocationInfo.MyCommand
  if ($cmd -and $cmd.Name) { return "$($cmd.Name) : $($e.Exception.Message)" }
  return $e.Exception.Message
}
try {
  & {
__WCC_SCRIPT__
  } *>&1 | ForEach-Object {
    if ($_ -is [System.Management.Automation.ErrorRecord]) {
      if ($_.FullyQualifiedErrorId -notlike 'NativeCommandError*') { $global:__wccErr = $true }
      [Console]::Error.WriteLine((__wccErrText $_))
    } elseif ($_ -is [System.Management.Automation.WarningRecord]) { "AVERTISSEMENT : " + $_.Message }
    elseif ($_ -is [System.Management.Automation.VerboseRecord]) { "COMMENTAIRES : " + $_.Message }
    elseif ($_ -is [System.Management.Automation.DebugRecord]) { }
    elseif ($_ -is [System.Management.Automation.InformationRecord]) { [string]$_.MessageData }
    else { $_ }
  } | Out-String -Stream -Width 300
} catch {
  [Console]::Error.WriteLine((__wccErrText $_))
  exit 1
}
if ($global:__wccErr) { exit 1 }
if ($LASTEXITCODE) { exit $LASTEXITCODE }
exit 0
"""


def _ps_encoded(script: str) -> str:
    full = _PS_WRAPPER.replace("__WCC_SCRIPT__", script)
    return base64.b64encode(full.encode("utf-16-le")).decode("ascii")


def powershell_exe() -> str:
    candidate = system32() / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return str(candidate) if candidate.exists() else "powershell.exe"


def cmd_exe() -> str:
    return os.environ.get("ComSpec") or str(system32() / "cmd.exe")


class CommandRunner(QObject):
    """Exécute une commande à la fois. Créer plusieurs instances pour du parallèle."""

    started = Signal(str)               # texte de la commande
    output = Signal(str)                # sortie standard (morceau de texte)
    error_output = Signal(str)          # sortie d'erreur
    finished = Signal(int, str)         # code de sortie, statut lisible
    failed = Signal(str)                # impossible de lancer la commande

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._proc: QProcess | None = None
        self._out_dec = StreamDecoder()
        self._err_dec = StreamDecoder()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_timeout)
        self._stopped = False
        self._timed_out = False
        self._tempfile: Path | None = None
        self._t0 = 0.0
        self._command = ""

    # --- API ---------------------------------------------------------------
    def is_running(self) -> bool:
        return self._proc is not None and self._proc.state() != QProcess.ProcessState.NotRunning

    def run(self, command: str, shell: Shell | str = Shell.CMD, *, confirmed: bool = False,
            declared_risk: RiskLevel = RiskLevel.INFORMATION, timeout_ms: int | None = None,
            working_dir: str | None = None) -> bool:
        """Lance la commande. Retourne False (et émet failed) si elle n'a pas pu démarrer."""
        shell = Shell(shell)
        command = (command or "").strip()
        if not command:
            self.failed.emit("Aucune commande à exécuter.")
            return False
        if self.is_running():
            self.failed.emit("Une commande est déjà en cours d'exécution. Arrêtez-la d'abord.")
            return False
        level = max(declared_risk, classify_text(command))
        if level >= RiskLevel.SENSITIVE and not confirmed:
            self.failed.emit(f"Commande classée « {level.label} » : une confirmation est obligatoire "
                             "avant l'exécution.")
            log.warning("Exécution refusée sans confirmation (%s) : %s", level.label, command)
            return False

        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        if working_dir:
            proc.setWorkingDirectory(working_dir)
        proc.readyReadStandardOutput.connect(self._read_out)
        proc.readyReadStandardError.connect(self._read_err)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_error)

        try:
            program, args, native = self._build(command, shell)
        except OSError as exc:
            self.failed.emit(f"Préparation impossible : {exc}")
            return False

        self._proc = proc
        self._out_dec, self._err_dec = StreamDecoder(), StreamDecoder()
        self._stopped = self._timed_out = False
        self._command = command
        proc.setProgram(program)
        if native is not None:
            proc.setNativeArguments(native)
        else:
            proc.setArguments(args)
        log.info("Exécution [%s] : %s", shell.value, command)
        self._t0 = time.monotonic()
        proc.start()
        if not proc.waitForStarted(5000):
            return False  # _on_error a déjà émis failed
        proc.closeWriteChannel()  # aucune saisie : les commandes interactives se terminent
        self.started.emit(command)
        if timeout_ms:
            self._timer.start(timeout_ms)
        return True

    def stop(self) -> None:
        """Interrompt la commande en cours et tous ses processus enfants."""
        if not self.is_running():
            return
        self._stopped = True
        pid = self._proc.processId()  # type: ignore[union-attr]
        log.info("Interruption demandée (PID %s) : %s", pid, self._command)
        try:
            subprocess.Popen(["taskkill", "/PID", str(pid), "/T", "/F"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=CREATE_NO_WINDOW)
        except OSError:
            self._proc.kill()  # type: ignore[union-attr]
        QTimer.singleShot(3000, self._force_kill)

    def wait(self, msecs: int = 30000) -> bool:
        """Attente bloquante (réservée aux tests et scripts)."""
        return self._proc.waitForFinished(msecs) if self._proc else True

    # --- interne -----------------------------------------------------------
    def _build(self, command: str, shell: Shell) -> tuple[str, list[str], str | None]:
        if shell == Shell.POWERSHELL:
            return powershell_exe(), ["-NoLogo", "-NoProfile", "-NonInteractive",
                                      "-ExecutionPolicy", "Bypass",
                                      "-EncodedCommand", _ps_encoded(command)], None
        if shell == Shell.DISKPART:
            fd, name = tempfile.mkstemp(prefix="wcc_diskpart_", suffix=".txt")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(command.replace("\r\n", "\n") + "\n")
            self._tempfile = Path(name)
            command = f'diskpart /s "{name}"'
        # cmd /s /c "..." : les guillemets extérieurs sont retirés, le reste est exécuté tel quel.
        # La commande tourne dans un second cmd lancé APRÈS chcp 65001 : sinon les commandes
        # internes (echo, dir...) de la même ligne écrivent encore dans la page OEM.
        cmd = cmd_exe()
        return cmd, [], f'/d /s /c "chcp 65001 >nul & "{cmd}" /d /s /c "{command}""'

    def _read_out(self) -> None:
        if self._proc:
            text = self._out_dec.feed(bytes(self._proc.readAllStandardOutput()))
            if text:
                self.output.emit(text)

    def _read_err(self) -> None:
        if self._proc:
            text = self._err_dec.feed(bytes(self._proc.readAllStandardError()))
            if text:
                self.error_output.emit(text)

    def _cleanup_temp(self) -> None:
        if self._tempfile:
            try:
                self._tempfile.unlink(missing_ok=True)
            except OSError:
                pass
            self._tempfile = None

    def _on_finished(self, code: int, status: QProcess.ExitStatus) -> None:
        self._timer.stop()
        self._read_out()
        self._read_err()
        for dec, sig in ((self._out_dec, self.output), (self._err_dec, self.error_output)):
            rest = dec.flush()
            if rest:
                sig.emit(rest)
        self._cleanup_temp()
        elapsed = time.monotonic() - self._t0
        if self._timed_out:
            label = f"Délai dépassé, commande arrêtée ({elapsed:.1f} s)"
        elif self._stopped:
            label = f"Interrompue par l'utilisateur ({elapsed:.1f} s)"
        elif status == QProcess.ExitStatus.CrashExit:
            label = f"Arrêt anormal ({elapsed:.1f} s)"
        elif code == 0:
            label = f"Terminée avec succès ({elapsed:.1f} s)"
        else:
            label = f"Terminée avec le code {code} ({elapsed:.1f} s)"
            if code == 740:
                label += " — droits administrateur requis"
        log.info("%s : %s", label, self._command)
        proc, self._proc = self._proc, None
        if proc:
            proc.deleteLater()
        self.finished.emit(code, label)

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._timer.stop()
            self._cleanup_temp()
            msg = "Impossible de démarrer la commande"
            if self._proc:
                msg += f" : {self._proc.errorString()}"
            log.error("%s (%s)", msg, self._command)
            proc, self._proc = self._proc, None
            if proc:
                proc.deleteLater()
            self.failed.emit(msg)

    def _on_timeout(self) -> None:
        if self.is_running():
            self._timed_out = True
            self.stop()

    def _force_kill(self) -> None:
        if self.is_running():
            self._proc.kill()  # type: ignore[union-attr]


# --- Outils graphiques ---------------------------------------------------------

def split_program(command: str) -> tuple[str, str]:
    """Sépare « programme arguments », en respectant des guillemets autour du programme."""
    command = command.strip()
    if command.startswith('"'):
        end = command.find('"', 1)
        if end > 0:
            return command[1:end], command[end + 1:].strip()
    head, _, tail = command.partition(" ")
    return head, tail.strip()


def launch_gui(command: str) -> tuple[bool, str]:
    """Ouvre un outil graphique (.msc, .cpl, .exe, ms-settings:) via ShellExecute.
    L'élévation (UAC) est gérée par Windows si l'outil la demande."""
    program, params = split_program(command)
    try:
        result = ctypes.windll.shell32.ShellExecuteW(None, "open", program, params or None, None, 1)  # type: ignore[attr-defined]
    except (AttributeError, OSError) as exc:
        return False, f"Lancement impossible : {exc}"
    if result > 32:
        log.info("Outil lancé : %s", command)
        return True, f"« {command} » a été ouvert."
    reasons = {2: "fichier introuvable", 3: "chemin introuvable", 5: "accès refusé ou élévation annulée",
               31: "aucune application associée"}
    reason = reasons.get(result, f"code {result}")
    log.warning("Échec du lancement de %s : %s", command, reason)
    return False, f"Impossible d'ouvrir « {command} » : {reason}."
