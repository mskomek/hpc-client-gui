"""X11 connect wiring and terminal status line (piece 3).

wxPython-free helpers so unit tests can exercise the wiring without a GUI.
The provider itself (which may start VcXsrv, up to 8 s) runs on the existing
connect worker thread inside ``ssh.connect()`` — never on the GUI thread —
because :func:`configure_x11_provider` is called from ``connect_profile`` /
CLI session setup just before ``ssh.connect()``.
"""

from __future__ import annotations

import logging
import os
from typing import Callable

from hpc_gui.core.i18n import t

_log = logging.getLogger(__name__)

_STATUS_KEY_BY_STATE = {
    "ok": "x11.status_ok",
    "ok_trusted": "x11.status_ok_trusted",
    "ok_restricted": "x11.status_ok_restricted",
    "refused": "x11.status_refused",
    "no_local_server": "x11.status_no_server",
    "no_local_cookie": "x11.status_no_cookie",
    "untrusted_failed": "x11.status_untrusted_failed",
}

_UNKNOWN_STATE_KEY = "x11.status_unknown"


def is_windows_platform() -> bool:
    """Return True on Windows (mockable via ``os.name``)."""
    try:
        return os.name == "nt"
    except Exception as exc:
        _log.warning("X11: platform check failed (%s: %s)", exc.__class__.__name__, exc)
        return False


def configure_x11_provider_for_profile(profile: dict, ssh) -> None:
    """Plug the embedded Windows server into ``ssh.x11`` when needed.

    Only acts when the profile has ``x11_forwarding`` and the platform is
    Windows. Safe to call on any platform; otherwise a no-op.
    """
    try:
        want = bool(profile.get("x11_forwarding", False))
    except Exception as exc:
        _log.warning("X11: cannot read profile x11 flag (%s: %s)", exc.__class__.__name__, exc)
        want = False
    if not want or not is_windows_platform():
        return
    try:
        from hpc_gui.services.embedded_xserver import windows_target_provider
    except Exception as exc:
        _log.warning("X11: embedded server import failed (%s: %s)", exc.__class__.__name__, exc)
        return
    try:
        ssh.x11.set_target_provider(windows_target_provider)
    except Exception as exc:
        _log.warning("X11: provider setup failed (%s: %s)", exc.__class__.__name__, exc)


def configure_x11_provider_for_info(info, ssh) -> None:
    """CLI variant driven by ``SSHConnInfo.x11_forwarding``."""
    try:
        want = bool(getattr(info, "x11_forwarding", False))
    except Exception as exc:
        _log.warning("X11: cannot read CLI x11 flag (%s: %s)", exc.__class__.__name__, exc)
        want = False
    if not want or not is_windows_platform():
        return
    try:
        from hpc_gui.services.embedded_xserver import windows_target_provider
    except Exception as exc:
        _log.warning("X11: embedded server import failed (%s: %s)", exc.__class__.__name__, exc)
        return
    try:
        ssh.x11.set_target_provider(windows_target_provider)
    except Exception as exc:
        _log.warning("X11: provider setup failed (%s: %s)", exc.__class__.__name__, exc)


def x11_status_i18n_key(state: str) -> str | None:
    """Return the i18n key for an X11 status state, or None for ``off``."""
    if state == "off":
        return None
    key = _STATUS_KEY_BY_STATE.get(state)
    if key is None:
        _log.warning("X11: unknown status state %r; using generic line", state)
        return _UNKNOWN_STATE_KEY
    return key


def format_x11_status_line(state: str) -> str | None:
    """Return the dim-ANSI local status line for ``state`` (never remote)."""
    key = x11_status_i18n_key(state)
    if key is None:
        return None
    try:
        text = t(key)
    except Exception as exc:
        _log.warning("X11: cannot translate %r (%s: %s)", key, exc.__class__.__name__, exc)
        if key == _UNKNOWN_STATE_KEY:
            return None
        try:
            text = t(_UNKNOWN_STATE_KEY)
        except Exception as exc2:
            _log.warning(
                "X11: cannot translate %r (%s: %s)",
                _UNKNOWN_STATE_KEY,
                exc2.__class__.__name__,
                exc2,
            )
            return None
    return f"\x1b[2m{text}\x1b[0m\r\n"


def _shell_seq_of(ssh) -> int:
    """Return the owning shell's start sequence (0 when unavailable)."""
    try:
        return int(getattr(getattr(ssh, "x11", None), "_shell_seq", 0) or 0)
    except Exception as exc:
        _log.warning("X11: cannot read shell sequence (%s: %s)", exc.__class__.__name__, exc)
        return 0


def announce_x11_status(ssh, *, emit: Callable[[str], None] | None = None) -> str | None:
    """Write one local translated X11 line via the terminal subscriber path.

    Reads ``ssh.x11.status``; when the state is ``off`` (or missing) nothing
    is emitted. The line goes only to the local terminal — never to the
    remote shell (no ``send_*`` call here) — through the same delivery path
    as remote output (``InteractiveShellSession._handle_output`` when a shell
    session exists), so the terminal's generation guard applies to it. Also
    logs state + reason to the app log without cookies.

    Exactly-once per shell start: the owning ``X11ShellOpener`` increments
    ``_shell_seq`` on every ``invoke_shell``; the last announced value is
    remembered on the ssh object and a repeat for the same value is skipped.
    """
    try:
        status = getattr(getattr(ssh, "x11", None), "status", None)
        state = str(getattr(status, "state", "off") or "off")
        reason = str(getattr(status, "reason", "") or "")
    except Exception as exc:
        _log.warning("X11: cannot read status (%s: %s)", exc.__class__.__name__, exc)
        return None
    if state == "off":
        return None
    seq = _shell_seq_of(ssh)
    try:
        announced = getattr(ssh, "_x11_announced_seq", None)
    except Exception as exc:
        _log.warning("X11: cannot read announce marker (%s: %s)", exc.__class__.__name__, exc)
        announced = None
    if announced is not None and announced == seq:
        return None
    line = format_x11_status_line(state)
    if line is None:
        return None
    try:
        _log.info("X11 status: %s (%s)", state, reason)
    except Exception as exc:
        _log.warning("X11: status logging failed (%s: %s)", exc.__class__.__name__, exc)
    delivered = False
    if emit is not None:
        try:
            emit(line)
            delivered = True
        except Exception as exc:
            _log.warning("X11: emit failed (%s: %s)", exc.__class__.__name__, exc)
    else:
        try:
            session = getattr(ssh, "_shell_session", None)
            handle = getattr(session, "_handle_output", None)
        except Exception as exc:
            _log.warning("X11: cannot resolve shell session (%s: %s)", exc.__class__.__name__, exc)
            session, handle = None, None
        if callable(handle):
            # Same delivery path as remote output: honours the pre-attach
            # buffer (ordering after MOTD) and the terminal generation guard.
            try:
                handle(line)
                delivered = True
            except Exception as exc:
                _log.warning("X11: shell delivery failed (%s: %s)", exc.__class__.__name__, exc)
        else:
            try:
                fallback = getattr(ssh, "_shell_output_cb", None)
            except Exception as exc:
                _log.warning("X11: cannot resolve output callback (%s: %s)", exc.__class__.__name__, exc)
                fallback = None
            if callable(fallback):
                try:
                    fallback(line)
                    delivered = True
                except Exception as exc:
                    _log.warning("X11: callback delivery failed (%s: %s)", exc.__class__.__name__, exc)
            else:
                try:
                    subscribers = getattr(ssh, "_wx_output_subscribers", None)
                except Exception as exc:
                    _log.warning("X11: cannot resolve subscribers (%s: %s)", exc.__class__.__name__, exc)
                    subscribers = None
                if isinstance(subscribers, list) and subscribers:
                    for callback in tuple(subscribers):
                        try:
                            callback(line)
                            delivered = True
                        except Exception as exc:
                            _log.warning(
                                "X11: subscriber delivery failed (%s: %s)",
                                exc.__class__.__name__,
                                exc,
                            )
                else:
                    _log.warning("X11: no terminal delivery path available")
    if delivered:
        try:
            ssh._x11_announced_seq = seq
        except Exception as exc:
            _log.warning("X11: cannot store announce marker (%s: %s)", exc.__class__.__name__, exc)
    return line if delivered else None


def announce_x11_status_safe(ssh) -> str | None:
    """Announce the X11 status line; never raise (logs a warning instead)."""
    try:
        return announce_x11_status(ssh)
    except Exception as exc:
        _log.warning("X11: status announcement failed (%s: %s)", exc.__class__.__name__, exc)
        return None


__all__ = [
    "announce_x11_status",
    "announce_x11_status_safe",
    "configure_x11_provider_for_info",
    "configure_x11_provider_for_profile",
    "format_x11_status_line",
    "is_windows_platform",
    "x11_status_i18n_key",
]
