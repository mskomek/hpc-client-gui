from __future__ import annotations

"""Locate user-installed PuTTY and hand missing-tool setup to its official page."""

import platform
import shutil
import sys
import webbrowser
from pathlib import Path
from typing import Callable, Optional

from hpc_gui.core.i18n import t
from hpc_gui.core.paths import third_party_dir


PUTTY_OFFICIAL_PAGE_URL = "https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html"


def _log(log: Optional[Callable[[str], None]], msg: str) -> None:
    if log:
        log(msg)


def plink_path() -> Path:
    """Return the resolved helper path or the legacy app-data fallback."""
    return find_plink_path() or (third_party_dir() / "putty" / "plink.exe")


def find_plink_path(which: Callable[[str], str | None] | None = None) -> Path | None:
    """Find packaged plink first, then a user-installed executable on PATH."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "third_party" / "putty" / "plink.exe")
        try:
            candidates.append(Path(sys.executable).parent / "third_party" / "putty" / "plink.exe")
        except Exception:
            pass
    else:
        # Development builds may stage the same helper beside the source tree.
        candidates.append(Path(__file__).resolve().parents[3] / "third_party" / "putty" / "plink.exe")
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    found = (which or shutil.which)("plink")
    return Path(found) if found else None


def _prompt_download_plink(parent, confirm=None) -> bool:
    """Request consent to open the official download page, never install."""
    if confirm is None:
        return False
    msg = t("putty.needed_msg").format(url=PUTTY_OFFICIAL_PAGE_URL)
    return bool(confirm(parent, t("putty.needed_title"), msg))


def ensure_plink_available(*, log: Optional[Callable[[str], None]] = None, parent=None, confirm=None) -> bool:
    """Ensure plink.exe exists (Windows only)."""

    if platform.system().lower() != "windows":
        return False

    if find_plink_path() is not None:
        return True

    _log(log, t("putty.missing_log").format(url=PUTTY_OFFICIAL_PAGE_URL))

    if parent is None:
        _log(log, t("putty.parent_none_log"))
        return False

    if not _prompt_download_plink(parent, confirm):
        _log(log, t("putty.download_cancelled"))
        return False
    webbrowser.open(PUTTY_OFFICIAL_PAGE_URL)
    _log(log, "PuTTY official download page opened; automatic executable download is disabled.")
    return False
