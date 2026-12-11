"""Linux and macOS do not show Windows-only wording or helpers (F24)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import hpc_gui.core.debug_support as debug_support

I18N = Path(__file__).resolve().parents[1] / "src" / "hpc_gui" / "i18n"
CROSS_PLATFORM_KEYS = (
    "password_no_prompt", "password_no_prompt_tip", "password_no_prompt_store_required",
    "password_edit_only_tip", "saved_password_unavailable", "password_store_failed",
)


@pytest.mark.parametrize("language", ["en", "tr"])
def test_account_protection_texts_do_not_name_windows(language):
    connection = json.loads((I18N / f"{language}.json").read_text(encoding="utf-8"))["connection"]
    for key in CROSS_PLATFORM_KEYS:
        text = connection[key].replace("Windows DPAPI", "")
        assert "Windows" not in text, key


class _Log:
    def __init__(self):
        self.lines = []

    def info(self, message, *args):
        self.lines.append(message % args if args else message)


@pytest.mark.parametrize("platform_name", ["linux", "darwin"])
def test_startup_snapshot_skips_windows_helpers_elsewhere(monkeypatch, platform_name):
    log = _Log()
    monkeypatch.setattr(debug_support, "get_logger", lambda name: log)
    monkeypatch.setattr(debug_support.sys, "platform", platform_name)

    debug_support.log_startup_snapshot()

    assert log.lines
    assert not any("plink" in line or "vcxsrv" in line for line in log.lines)


def test_local_drives_button_is_not_labelled_this_pc_off_windows(monkeypatch):
    for language in ("en", "tr"):
        ftp = json.loads((I18N / f"{language}.json").read_text(encoding="utf-8"))["ftp"]
        assert ftp["local_nav_computer"] and ftp["local_nav_computer"] != ftp["local_nav_drives"]
    source = (I18N.parent / "wx_local_files_navigation.py").read_text(encoding="utf-8")
    assert '"ftp.local_nav_drives" if sys.platform == "win32" else "ftp.local_nav_computer"' in source
