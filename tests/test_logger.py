import logging

from src import logger as wlog


def test_setup_logging_writes_file(tmp_path, monkeypatch):
    import sys
    import threading
    monkeypatch.setattr(wlog, "_configured", False)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    root = logging.getLogger(wlog.LOGGER_NAME)
    before = list(root.handlers)
    try:
        log_file = wlog.setup_logging(log_dir=tmp_path)
        wlog.get_logger("test").error("Erreur de test éà")
        for h in root.handlers:
            h.flush()
        content = log_file.read_text(encoding="utf-8")
        assert "Démarrage de Windows Command Center" in content
        assert "Erreur de test éà" in content
    finally:
        for h in list(root.handlers):
            if h not in before:
                h.close()
                root.removeHandler(h)
