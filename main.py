"""Point d'entrée de Windows Command Center."""
from __future__ import annotations

import sys


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QGuiApplication
    from PySide6.QtWidgets import QApplication, QMessageBox

    from src.logger import get_logger, setup_logging
    from src.settings import UserStore
    from src.version import APP_DISPLAY_NAME, APP_NAME, __version__

    setup_logging()
    log = get_logger("main")
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    app.setApplicationVersion(__version__)
    try:
        # Identifiant propre à l'application : icône correcte dans la barre des tâches.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"WindowsCommandCenter.{__version__}")
    except (AttributeError, OSError):
        pass

    from ui import theme
    from ui.main_window import MainWindow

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
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
