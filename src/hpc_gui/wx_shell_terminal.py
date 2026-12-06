"""wx shell terminal workflows."""
from __future__ import annotations

from threading import Event
import shlex


class ShellActionFailure(RuntimeError):
    """Safe user-facing category for a failed shell action."""

    def __init__(self, category: str, message: str, *, message_key: str = ""):
        super().__init__(message)
        self.category = category
        self.message_key = message_key


def _shell_failure_category(error: BaseException) -> str:
    if isinstance(error, ShellActionFailure):
        return error.category
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, (PermissionError, FileNotFoundError, FileExistsError)):
        return "rejected"
    try:
        import paramiko

        if isinstance(error, (paramiko.SSHException, OSError)):
            return "ssh"
    except ImportError:
        if isinstance(error, OSError):
            return "ssh"
    return "operation"


def _shell_failure_message_key(category: str) -> str:
    suffix = {
        "session_changed": "session_changed",
        "no_connection": "no_connection",
        "timeout": "timeout",
        "rejected": "rejected_failed",
        "ssh": "ssh_failed",
        "operation": "operation_failed",
    }.get(category, "operation_failed")
    return f"login.action_{suffix}"


def run_shell_action(session_state, parent, lifecycle, paths) -> None:
    """Run a file-view shell action and report failures without logging payloads."""
    from hpc_gui.core.wx_errors import report_wx_action_error
    import wx

    try:
        _run_shell_in_terminal(session_state, parent, lifecycle, paths)
    except Exception as error:
        category = _shell_failure_category(error)

        def report_if_live():
            if parent is not None:
                try:
                    if parent.IsBeingDeleted() or wx.Window.FindWindowById(parent.GetId()) is None:
                        return
                except Exception:
                    return
            report_wx_action_error(
                parent,
                area="TERMINAL",
                message_key=_shell_failure_message_key(category),
                failure_type=category,
            )

        if wx.IsMainThread():
            report_if_live()
        else:
            try:
                if parent is not None and (
                    parent.IsBeingDeleted()
                    or wx.Window.FindWindowById(parent.GetId()) is None
                ):
                    return
                wx.CallAfter(report_if_live)
            except Exception:
                return


def _run_shell_in_terminal(session_state, parent, lifecycle, paths, *, expected_owner=None, expected_generation=None) -> None:
    from hpc_gui.core.i18n import t
    from hpc_gui.wx_terminal import show_terminal
    import wx

    session = session_state.get("session") if expected_owner is None else expected_owner
    generation = session_state.get("generation") if expected_owner is None else expected_generation
    paths = [str(path) for path in paths if path]
    if not paths:
        return
    ssh = session.get("ssh") if isinstance(session, dict) else None

    def require_current():
        if (
            session_state.get("session") is not session
            or session_state.get("generation") != generation
        ):
            raise ShellActionFailure(
                "session_changed",
                t("login.action_session_changed"),
                message_key="login.action_session_changed",
            )
        if not ssh:
            raise ShellActionFailure(
                "no_connection",
                t("login.action_no_connection"),
                message_key="login.action_no_connection",
            )
        if getattr(lifecycle, "shutdown_started", False):
            raise ShellActionFailure(
                "session_changed",
                t("login.action_session_changed"),
                message_key="login.action_session_changed",
            )

    def do_show():
        require_current()
        if (
            parent is None
            or not wx.Window.FindWindowById(parent.GetId())
            or parent.IsBeingDeleted()
        ):
            raise ShellActionFailure(
                "session_changed",
                t("login.action_session_changed"),
                message_key="login.action_session_changed",
            )
        show_terminal(
            parent,
            ssh=ssh,
            lifecycle=lifecycle,
            session_owner=session,
            session_generation=generation,
        )
        require_current()

    require_current()
    if wx.IsMainThread():
        do_show()
    else:
        completed, cancelled = Event(), Event()
        errors = []

        def dispatch():
            try:
                if not cancelled.is_set():
                    do_show()
            except Exception as exc:
                errors.append(exc)
            finally:
                completed.set()

        wx.CallAfter(dispatch)
        if not completed.wait(2):
            cancelled.set()
            raise ShellActionFailure(
                "timeout", t("login.action_timeout"), message_key="login.action_timeout"
            )
        if errors:
            raise errors[0]
    require_current()
    try:
        sent = ssh.send_shell_text("\n".join(f"bash -- {shlex.quote(path)}" for path in paths) + "\n")
        if sent is False:
            raise ShellActionFailure("ssh", t("login.action_ssh_failed"))
    except Exception as error:
        if isinstance(error, ShellActionFailure):
            raise
        category = _shell_failure_category(error)
        message_key = _shell_failure_message_key(category)
        raise ShellActionFailure(
            category, t(message_key), message_key=message_key
        ) from None
