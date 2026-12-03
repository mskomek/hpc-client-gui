"""Safe user-visible reporting for editor run failures."""
from __future__ import annotations

from hpc_gui.core.i18n import t
from hpc_gui.core.wx_errors import report_wx_action_error


_FAILURE_KEYS = {
    "session_changed": "login.action_session_changed",
    "no_connection": "login.action_no_connection",
    "timeout": "login.action_timeout",
    "rejected": "login.action_rejected_failed",
    "ssh": "login.action_ssh_failed",
    "operation": "login.action_operation_failed",
}


def report_run_action_failure(wx, host, state: dict, error: BaseException) -> str:
    """Report a safe diagnostic and return localized status text."""
    category = getattr(error, "category", "operation")
    message_key = getattr(error, "message_key", "")
    if category not in _FAILURE_KEYS:
        category = "operation"
    if message_key != _FAILURE_KEYS[category]:
        message_key = _FAILURE_KEYS[category]

    try:
        if (
            not state["closed"]
            and host is not None
            and not host.IsBeingDeleted()
            and wx.Window.FindWindowById(host.GetId()) is not None
        ):
            report_wx_action_error(
                host,
                area="TERMINAL",
                message_key=message_key,
                failure_type=category,
            )
    except Exception:
        # A destroyed editor no longer has a safe owner for a modal dialog.
        pass
    return t(message_key)
