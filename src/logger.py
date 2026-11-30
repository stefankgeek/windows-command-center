"""Journalisation des erreurs dans logs/wcc.log (rotation 1 Mo x 5)."""
from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src import paths
from src.version import __version__

LOGGER_NAME = "wcc"
_configured = False


def get_logger(name: str | None = None) -> logging.Logger:
    return logging.getLogger(LOGGER_NAME if not name else f"{LOGGER_NAME}.{name}")


def setup_logging(level: int = logging.INFO, log_dir: Path | None = None) -> Path:
    """Configure le journal et capture les exceptions non gérées. Retourne le fichier journal."""
    global _configured
    folder = log_dir or paths.logs_dir()
    folder.mkdir(parents=True, exist_ok=True)
    log_file = folder / "wcc.log"
    logger = logging.getLogger(LOGGER_NAME)
    if _configured:
        return log_file

    handler = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s : %(message)s", "%Y-%m-%d %H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(level)

    def _excepthook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        logger.critical("Exception non gérée", exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)

    def _thread_hook(args):
        logger.critical("Exception non gérée dans un thread",
                        exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook
    _configured = True
    logger.info("Démarrage de Windows Command Center %s (Python %s)", __version__, sys.version.split()[0])
    return log_file
