"""Point d'entrée de Windows Command Center.

Options :
  --self-test   vérifie le démarrage sans interface (catalogue, détection, exécution CMD et PowerShell
                en lecture seule), écrit le résultat dans le journal et retourne 0 si tout va bien.
"""
from __future__ import annotations

import sys


def self_test() -> int:
    from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer

    from src import paths
    from src.catalog import load_catalog
    from src.executor import CommandRunner, Shell
    from src.logger import get_logger
    from src.system_info import detect_basic, detect_powershell
    from src.version import __version__

    log = get_logger("selftest")
    app = QCoreApplication(sys.argv)  # noqa: F841
    report: list[str] = [f"Autotest Windows Command Center {__version__} (EXE : {paths.is_frozen()})"]
    ok = True
    cat = load_catalog(paths.data_dir())
    report.append(f"Catalogue : {len(cat)} commandes, {len(cat.issues)} problème(s), dossier {paths.data_dir()}")
    ok &= len(cat) > 0 and cat.ok
    info = detect_powershell(detect_basic())
    report.append(f"Système : {info.windows.product_name} build {info.windows.full_build}, admin={info.is_admin}, "
                  f"PowerShell {info.ps_version or 'non détecté'}")
    ok &= info.ps_detected
    for command, shell, expected in (("ver", Shell.CMD, "Windows"), ("Get-Date -Format yyyy", Shell.POWERSHELL, "20")):
        runner = CommandRunner()
        out, res = [], {}
        loop = QEventLoop()
        runner.output.connect(out.append)
        runner.finished.connect(lambda code, label: (res.update(code=code), loop.quit()))
        runner.failed.connect(lambda msg: (res.update(code=-1, msg=msg), loop.quit()))
        if runner.run(command, shell):
            QTimer.singleShot(30000, loop.quit)
            loop.exec()
        passed = res.get("code") == 0 and expected in "".join(out)
        ok &= passed
        report.append(f"Exécution [{shell.value}] {command} : {'OK' if passed else 'ÉCHEC ' + str(res)}")
    report.append("RÉSULTAT : " + ("OK" if ok else "ÉCHEC"))
    for line in report:
        log.info(line)
    try:
        (paths.logs_dir() / "selftest.txt").write_text("\n".join(report), encoding="utf-8")
    except OSError:
        pass
    return 0 if ok else 1


def main() -> int:
    from src.logger import get_logger, setup_logging
    setup_logging()
    if "--self-test" in sys.argv:
        return self_test()

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QGuiApplication
    from PySide6.QtWidgets import QApplication, QMessageBox

    from src.settings import UserStore
    from src.version import APP_DISPLAY_NAME, APP_NAME, __version__

    log = get_logger("main")
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)   # (pas de setApplicationDisplayName : Qt l'ajouterait au titre)
    app.setApplicationVersion(__version__)
    try:
        import ctypes
        # Identifiant propre à l'application : icône correcte dans la barre des tâches.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"WindowsCommandCenter.{__version__}")
        # Signale à l'installateur (AppMutex) que le programme est ouvert. Libéré à la fin du processus.
        app._wcc_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "WindowsCommandCenterRunning")
    except (AttributeError, OSError):
        pass

    from ui import theme
    from ui.main_window import MainWindow

    app.setWindowIcon(theme.app_icon())
    store = UserStore()
    app.setFont(QFont("Segoe UI", int(store.get("font_size"))))
    app.setStyleSheet(theme.stylesheet(int(store.get("font_size"))))
    try:
        window = MainWindow(store)
    except Exception as exc:  # noqa: BLE001 - erreur fatale affichée à l'utilisateur
        log.exception("Démarrage impossible")
        QMessageBox.critical(None, APP_DISPLAY_NAME, f"Démarrage impossible : {exc}\n\nConsultez le journal logs/wcc.log.")
        return 1
    window.show()
    window.detector.start()
    last = store.get("last_category")
    if last and last != "dashboard":
        window.show_category(last)
    code = app.exec()
    log.info("Fermeture normale (code %s)", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
