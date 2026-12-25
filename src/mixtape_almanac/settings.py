"""Small files kept between runs, in the user's own settings folder."""

from __future__ import annotations

import json
import os
import ssl
import sys
from pathlib import Path


def folder() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "mixtape-almanac"


def load(name: str) -> dict:
    try:
        data = json.loads((folder() / name).read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def store(name: str, data: dict) -> None:
    """Write a file only this user can read, replacing the old one in one step."""
    folder().mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = folder() / f"{name}.new"
    temporary.unlink(missing_ok=True)
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(temporary, folder() / name)


def delete(name: str) -> None:
    (folder() / name).unlink(missing_ok=True)


def certificate_help(error: Exception) -> str:
    """What to do when Python cannot check secure connections. Empty for any other problem."""
    if not isinstance(getattr(error, "reason", error), ssl.SSLCertVerificationError):
        return ""
    return ("Python can\u2019t check secure connections yet. On a Mac, open Applications, then the Python folder, and double-click "
            "\u201cInstall Certificates.command\u201d. Then try again.")
