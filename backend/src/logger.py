"""
Shared logger for TreePrioritize Maryland.

Usage:
    from backend.src.logger import get_logger
    log = get_logger(__name__)
    log.info("Starting pipeline")
    log.warning("Optional data missing")
    log.error("Required file not found")

Console: INFO+ messages printed cleanly.
File: all levels written to logs/treeprioritize.log.
"""

import logging
import sys
from pathlib import Path

_LOGS_DIR = Path(__file__).resolve().parents[2] / "logs"


class _CleanConsoleFormatter(logging.Formatter):
    """Print INFO messages without a prefix; add level name for WARNING+."""
    def format(self, record: logging.LogRecord) -> str:
        if record.levelno == logging.INFO:
            return record.getMessage()
        return f"{record.levelname}: {record.getMessage()}"


def get_logger(name: str) -> logging.Logger:
    """Return a logger that writes to console (INFO+) and to logs/treeprioritize.log."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(_CleanConsoleFormatter())
    logger.addHandler(ch)

    # File handler — create logs dir if needed
    try:
        _LOGS_DIR.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(_LOGS_DIR / "treeprioritize.log", encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(
            logging.Formatter("%(asctime)s  %(levelname)-8s  [%(name)s]  %(message)s")
        )
        logger.addHandler(fh)
    except OSError:
        pass  # Logs dir not writable — console-only is fine

    return logger
