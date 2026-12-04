"""Fail-closed desktop lock and isolated Xvfb checks for native X11 smoke input."""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path


_PROC_ROOT = Path("/proc")
_X11_SOCKET_ROOT = Path("/tmp/.X11-unix")
_ISOLATED_XVFB_ENV = "HPC_GUI_TEST_XVFB_ISOLATED"


def _command(arguments):
    try:
        return subprocess.run(
            arguments,
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def _properties(output):
    fields = {}
    for line in output.splitlines():
        key, separator, value = line.partition("=")
        if separator:
            fields[key] = value
    return fields


def _logind_lock_hint(diagnostic, stage):
    """Read lock state only from the active X11 session bound to this display."""
    loginctl = shutil.which("loginctl")
    session_id = os.environ.get("XDG_SESSION_ID", "")
    display = os.environ.get("DISPLAY", "")
    if not loginctl or not re.fullmatch(r"[A-Za-z0-9_.-]+", session_id) or not display:
        return None
    result = _command(
        [
            loginctl,
            "show-session",
            session_id,
            "-p",
            "Active",
            "-p",
            "Type",
            "-p",
            "Display",
            "-p",
            "LockedHint",
        ]
    )
    if result is None or result.returncode != 0:
        return None
    fields = _properties(result.stdout)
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


def _display_number(display):
    match = re.fullmatch(r":([0-9]+)(?:\.[0-9]+)?", display)
    if not match:
        return None
    number = int(match.group(1))
    return number if number > 0 else None


def _server_arguments(proc_root, display, uid):
    matches = []
    try:
        processes = tuple(proc_root.iterdir())
    except OSError:
        return None
    for process in processes:
        if not process.name.isdecimal():
            continue
        try:
            if process.stat().st_uid != uid:
                continue
            comm = (process / "comm").read_text(encoding="ascii").strip()
            raw = (process / "cmdline").read_bytes()
        except (OSError, UnicodeError):
            continue
        arguments = [os.fsdecode(item) for item in raw.split(b"\0") if item]
        if (
            comm in {"Xvfb", "Xvfb.real"}
            and arguments
            and Path(arguments[0]).name in {"Xvfb", "Xvfb.real"}
            and display in arguments
        ):
            matches.append((int(process.name), arguments))
    return matches


def _has_x11_tcp_listener(output, port):
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 4 or fields[0] != "LISTEN":
            continue
        local_port = fields[3].rsplit(":", 1)[-1]
        if local_port == str(port):
            return True
    return False


def _unix_socket_has_owner(output, socket_path, pid):
    expected_path = str(socket_path)
    for line in output.splitlines():
        if expected_path not in line.split():
            continue
        process_ids = re.findall(r"(?:^|[,(])pid=(\d+)(?=[,\s)]|$)", line)
        if str(pid) in process_ids:
            return True
    return False


def _display_is_not_active_logind_session(loginctl, display_number):
    sessions = _command([loginctl, "list-sessions", "--no-legend"])
    if sessions is None or sessions.returncode != 0:
        return False
    session_ids = [
        line.split()[0] for line in sessions.stdout.splitlines() if line.split()
    ]
    for session_id in session_ids:
        result = _command(
            [loginctl, "show-session", session_id, "-p", "Active", "-p", "Display"]
        )
        if result is None or result.returncode != 0:
            return False
        fields = _properties(result.stdout)
        if "Active" not in fields or "Display" not in fields:
            return False
        if fields["Active"] == "yes" and _display_number(fields["Display"]) == display_number:
            return False
    return True


def verify_isolated_xvfb_display(diagnostic, stage):
    """Accept input only after proving Xvfb, private auth, socket, and no TCP."""
    diagnostic["xvfb_isolation_verified"] = False
    if os.environ.get("GDK_BACKEND", "").lower() != "x11":
        diagnostic["xvfb_isolation_error"] = "x11_backend_not_explicit"
        return False
    display = os.environ.get("DISPLAY", "")
    number = _display_number(display)
    if number is None or 6000 + number > 65535:
        diagnostic["xvfb_isolation_error"] = "display_not_a_private_x_number"
        return False
    uid_reader = getattr(os, "getuid", None)
    if not callable(uid_reader):
        diagnostic["xvfb_isolation_error"] = "current_uid_unavailable"
        return False
    uid = uid_reader()
    authority = os.environ.get("XAUTHORITY", "")
    if not authority or not Path(authority).is_absolute():
        diagnostic["xvfb_isolation_error"] = "xauthority_path_missing"
        return False
    try:
        authority_stat = os.lstat(authority)
    except OSError:
        diagnostic["xvfb_isolation_error"] = "xauthority_unavailable"
        return False
    if (
        not stat.S_ISREG(authority_stat.st_mode)
        or stat.S_IMODE(authority_stat.st_mode) != 0o600
        or authority_stat.st_uid != uid
        or authority_stat.st_size <= 0
    ):
        diagnostic["xvfb_isolation_error"] = "xauthority_not_private"
        return False
    try:
        authority_path = str(Path(authority).resolve(strict=True))
    except OSError:
        diagnostic["xvfb_isolation_error"] = "xauthority_unavailable"
        return False

    verified_display = f":{number}"
    matches = _server_arguments(_PROC_ROOT, verified_display, uid)
    if matches is None or len(matches) != 1:
        diagnostic["xvfb_isolation_error"] = "xvfb_process_not_unique"
        return False
    pid, arguments = matches[0]
    if "-ac" in arguments:
        diagnostic["xvfb_isolation_error"] = "xvfb_access_control_disabled"
        return False
    if not any(
        arguments[index] == "-nolisten"
        and index + 1 < len(arguments)
        and arguments[index + 1].lower() == "tcp"
        for index in range(len(arguments))
    ):
        diagnostic["xvfb_isolation_error"] = "xvfb_tcp_not_disabled"
        return False
    try:
        auth_index = arguments.index("-auth")
        server_authority = str(Path(arguments[auth_index + 1]).resolve(strict=True))
    except (ValueError, IndexError, OSError):
        diagnostic["xvfb_isolation_error"] = "xvfb_auth_file_not_bound"
        return False
    if server_authority != authority_path:
        diagnostic["xvfb_isolation_error"] = "xvfb_auth_file_mismatch"
        return False

    socket_path = _X11_SOCKET_ROOT / f"X{number}"
    try:
        socket_stat = os.lstat(socket_path)
    except OSError:
        diagnostic["xvfb_isolation_error"] = "xvfb_socket_unavailable"
        return False
    if not stat.S_ISSOCK(socket_stat.st_mode) or socket_stat.st_uid != uid:
        diagnostic["xvfb_isolation_error"] = "xvfb_socket_not_private"
        return False

    ss = shutil.which("ss")
    loginctl = shutil.which("loginctl")
    if not ss or not loginctl:
        diagnostic["xvfb_isolation_error"] = "isolation_probe_unavailable"
        return False
    unix_sockets = _command([ss, "-x", "-l", "-n", "-p"])
    tcp_listeners = _command([ss, "-l", "-t", "-n", "-p"])
    if (
        unix_sockets is None
        or unix_sockets.returncode != 0
        or tcp_listeners is None
        or tcp_listeners.returncode != 0
    ):
        diagnostic["xvfb_isolation_error"] = "socket_probe_failed"
        return False
    if not _unix_socket_has_owner(unix_sockets.stdout, socket_path, pid):
        diagnostic["xvfb_isolation_error"] = "xvfb_socket_owner_mismatch"
        return False
    if _has_x11_tcp_listener(tcp_listeners.stdout, 6000 + number):
        diagnostic["xvfb_isolation_error"] = "xvfb_tcp_listener_present"
        return False
    if not _display_is_not_active_logind_session(loginctl, number):
        diagnostic["xvfb_isolation_error"] = "display_is_active_logind_session"
        return False

    diagnostic.update(
        desktop_lock_state="isolated_test_display",
        desktop_lock_check_stage=stage,
        desktop_lock_check_source="verified-xvfb-isolation",
        xvfb_isolation_verified=True,
        xvfb_server_pid=pid,
        xvfb_display=display,
        xvfb_tcp_listener=False,
    )
    return True


def verify_desktop_unlocked(diagnostic, stage):
    """Verify an active desktop or an explicitly enabled, proven Xvfb display."""
    if os.environ.get(_ISOLATED_XVFB_ENV) == "1":
        if verify_isolated_xvfb_display(diagnostic, stage):
            return True
        diagnostic.update(
            desktop_lock_state="unknown",
            desktop_lock_check_stage=stage,
            desktop_lock_check_error="xvfb_isolation_not_proven",
        )
        return False

    gdbus = shutil.which("gdbus")
    if gdbus:
        result = _command(
            [
                gdbus,
                "call",
                "--session",
                "--dest",
                "org.gnome.ScreenSaver",
                "--object-path",
                "/org/gnome/ScreenSaver",
                "--method",
                "org.gnome.ScreenSaver.GetActive",
            ]
        )
        output = result.stdout.strip() if result is not None else ""
        if result is not None and result.returncode == 0 and output in {"(true,)", "(false,)"}:
            locked = output == "(true,)"
            diagnostic.update(
                desktop_lock_state="locked" if locked else "unlocked",
                desktop_lock_check_stage=stage,
                desktop_lock_check_source="gnome-screensaver",
            )
            return not locked

    logind_locked = _logind_lock_hint(diagnostic, stage)
    if logind_locked is not None:
        return not logind_locked
    diagnostic.update(
        desktop_lock_state="unknown",
        desktop_lock_check_stage=stage,
        desktop_lock_check_error="screensaver_status_unavailable",
    )
    return False
