"""Fail-closed desktop lock check for native X11 smoke input."""

from __future__ import annotations

import os
import re
import shutil
import subprocess


def _logind_lock_hint(diagnostic, stage):
    """Read lock state only from the active X11 session bound to this display."""
    loginctl = shutil.which("loginctl")
    session_id = os.environ.get("XDG_SESSION_ID", "")
    display = os.environ.get("DISPLAY", "")
    if not loginctl or not re.fullmatch(r"[A-Za-z0-9_.-]+", session_id) or not display:
        return None
    try:
        result = subprocess.run(
            [loginctl, "show-session", session_id, "-p", "Active", "-p", "Type",
             "-p", "Display", "-p", "LockedHint"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    fields = {}
    for line in result.stdout.splitlines():
        key, separator, value = line.partition("=")
        if separator:
            fields[key] = value
    if (
        fields.get("Active") != "yes"
        or fields.get("Type") != "x11"
        or fields.get("Display") != display
    ):
        return None
    locked_hint = fields.get("LockedHint")
    if locked_hint not in {"yes", "no"}:
        return None
    diagnostic.update(
        desktop_lock_state="locked" if locked_hint == "yes" else "unlocked",
        desktop_lock_check_stage=stage,
        desktop_lock_check_source="systemd-logind",
    )
    return locked_hint == "yes"


def verify_desktop_unlocked(diagnostic, stage):
    """Return true only when GNOME or the matching active logind session says unlocked."""
    gdbus = shutil.which("gdbus")
    if not gdbus:
        logind_locked = _logind_lock_hint(diagnostic, stage)
        if logind_locked is not None:
            return not logind_locked
        diagnostic.update(
            desktop_lock_state="unknown",
            desktop_lock_check_stage=stage,
            desktop_lock_check_error="gdbus_unavailable",
        )
        return False
    try:
        result = subprocess.run(
            [gdbus, "call", "--session", "--dest", "org.gnome.ScreenSaver",
             "--object-path", "/org/gnome/ScreenSaver", "--method",
             "org.gnome.ScreenSaver.GetActive"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        result = None
    output = result.stdout.strip() if result is not None else ""
    if result is None or result.returncode != 0 or output not in {"(true,)", "(false,)"}:
        logind_locked = _logind_lock_hint(diagnostic, stage)
        if logind_locked is not None:
            return not logind_locked
        diagnostic.update(
            desktop_lock_state="unknown",
            desktop_lock_check_stage=stage,
            desktop_lock_check_error="screensaver_status_unavailable",
        )
        return False
    locked = output == "(true,)"
    diagnostic.update(
        desktop_lock_state="locked" if locked else "unlocked",
        desktop_lock_check_stage=stage,
        desktop_lock_check_source="gnome-screensaver",
    )
    return not locked
