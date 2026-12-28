"""The debug log — opt-in file logging for the console demo, kept out of the install tree.
Attaches a DEBUG file handler to the pykrieg_console logger and returns its path when asked.
ConsoleGame turns it on with --debug; without the flag nothing is written anywhere.
"""

import logging
import os
import sys
from pathlib import Path
from typing import Optional

LOGGER_NAME = "pykrieg_console"
LOG_DIR_NAME = "pykrieg-console"
LOG_FILE_NAME = "console.log"


def cache_directory() -> Path:
    """Return the per-user cache directory of the platform (XDG on Linux)."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
    elif sys.platform == "darwin":
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/Library/Caches")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return Path(base) / LOG_DIR_NAME


def enable_debug_log(directory: Optional[Path] = None) -> Path:
    """Attach a DEBUG file handler to the console logger and return the log's path."""
    path = (directory or cache_directory()) / LOG_FILE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(LOGGER_NAME)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s - %(levelname)s - %(name)s - %(message)s",
            "%Y-%m-%d %H:%M:%S",
        )
    )
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    return path
