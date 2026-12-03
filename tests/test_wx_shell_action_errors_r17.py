"""Focused R17 regressions for visible terminal action failures."""

import logging
import sys
from types import SimpleNamespace

import paramiko
import pytest

from hpc_gui import wx_shell_terminal


class _Parent:
    def __init__(self):
        self.deleted = False

    def GetId(self):
        return 17

    def IsBeingDeleted(self):
        return self.deleted


def _wx(monkeypatch, parent, *, main_thread=True, pending=None):
    if pending is None:
        pending = []
    monkeypatch.setitem(
        sys.modules,
        "wx",
        SimpleNamespace(
            IsMainThread=lambda: main_thread,
            Window=SimpleNamespace(
                FindWindowById=lambda _id: parent if not parent.deleted else None
            ),
            CallAfter=lambda callback, *args: pending.append((callback, args)),
        ),
    )
    return pending


def _raise_no_connection(*_args, **_kwargs):
    raise wx_shell_terminal.ShellActionFailure("no_connection", "Connect first.")


def test_terminal_action_failures_are_categorized_without_exception_payload(monkeypatch, caplog):
    parent = _Parent()
    _wx(monkeypatch, parent)
    state = {"session": None, "generation": 4}
    shown = []

    def report(owner, **kwargs):
        shown.append((owner, kwargs))

    monkeypatch.setattr("hpc_gui.core.wx_errors.report_wx_action_error", report)
    monkeypatch.setattr(
        wx_shell_terminal,
        "_run_shell_in_terminal",
        _raise_no_connection,
    )
    caplog.set_level(logging.ERROR, logger="hpc_gui.wx_shell")
    wx_shell_terminal.run_shell_action(state, parent, None, ["/remote/job.sh"])

    owner, details = shown[0]
    assert owner is parent
    assert details["area"] == "TERMINAL"
    assert details["message_key"] == "login.action_no_connection"
    assert details["failure_type"] == "no_connection"
    assert "/remote/job.sh" not in caplog.text


def test_terminal_action_failure_report_is_dropped_if_parent_dies_before_dispatch(monkeypatch):
    parent = _Parent()
    pending = _wx(monkeypatch, parent, main_thread=False)
    monkeypatch.setattr(
        wx_shell_terminal,
        "_run_shell_in_terminal",
        _raise_no_connection,
    )
    monkeypatch.setattr(
        "hpc_gui.core.wx_errors.report_wx_action_error",
        lambda *_a, **_k: pytest.fail("stale dialog"),
    )
    wx_shell_terminal.run_shell_action(
        {"session": None, "generation": 0}, parent, None, ["/remote/job.sh"]
    )
    assert len(pending) == 1
    parent.deleted = True
    callback, args = pending[0]
    callback(*args)


def test_terminal_write_failures_map_timeout_rejection_and_ssh_without_raw_details():
    assert (
        wx_shell_terminal._shell_failure_category(
            wx_shell_terminal.ShellActionFailure("session_changed", "safe")
        )
        == "session_changed"
    )
    assert (
        wx_shell_terminal._shell_failure_category(
            wx_shell_terminal.ShellActionFailure("no_connection", "safe")
        )
        == "no_connection"
    )
    assert (
        wx_shell_terminal._shell_failure_category(TimeoutError("secret remote output")) == "timeout"
    )
    assert (
        wx_shell_terminal._shell_failure_category(PermissionError("private output")) == "rejected"
    )
    assert (
        wx_shell_terminal._shell_failure_category(paramiko.SSHException("sensitive banner"))
        == "ssh"
    )
    assert wx_shell_terminal._shell_failure_category(RuntimeError("opaque")) == "operation"
    assert (
        wx_shell_terminal._shell_failure_message_key("session_changed")
        == "login.action_session_changed"
    )
    assert (
        wx_shell_terminal._shell_failure_message_key("no_connection")
        == "login.action_no_connection"
    )
    assert wx_shell_terminal._shell_failure_message_key("timeout") == "login.action_timeout"
    assert (
        wx_shell_terminal._shell_failure_message_key("rejected") == "login.action_rejected_failed"
    )
    assert wx_shell_terminal._shell_failure_message_key("ssh") == "login.action_ssh_failed"


def test_terminal_action_reports_false_ssh_write_as_failure(monkeypatch):
    parent = _Parent()
    _wx(monkeypatch, parent)

    class SSH:
        def send_shell_text(self, _text):
            return False

    session = {"ssh": SSH()}
    state = {"session": session, "generation": 3}
    reported = []
    monkeypatch.setattr(
        "hpc_gui.wx_terminal.show_terminal", lambda *_a, **_k: None
    )
    monkeypatch.setattr(
        "hpc_gui.core.wx_errors.report_wx_action_error",
        lambda owner, **kwargs: reported.append((owner, kwargs)),
    )

    wx_shell_terminal.run_shell_action(
        state, parent, SimpleNamespace(shutdown_started=False), ["/remote/job.sh"]
    )

    assert reported == [
        (
            parent,
            {
                "area": "TERMINAL",
                "message_key": "login.action_ssh_failed",
                "failure_type": "ssh",
            },
        )
    ]


def test_error_report_without_exception_logs_only_safe_failure_type(monkeypatch, caplog):
    monkeypatch.setitem(
        sys.modules,
        "wx",
        SimpleNamespace(OK=1, ICON_ERROR=2, MessageBox=lambda *_args: None),
    )
    from hpc_gui.core.wx_errors import report_wx_action_error

    caplog.set_level(logging.ERROR, logger="hpc_gui.wx_shell")
    error_id = report_wx_action_error(
        None,
        area="TERMINAL",
        message_key="login.action_ssh_failed",
        failure_type="ssh",
    )

    assert f"Error-ID={error_id}" in caplog.text
    assert "failure_type=ssh" in caplog.text
    assert "password" not in caplog.text.lower()


def test_favorite_store_failure_is_reported_without_exception_text(monkeypatch):
    from threading import RLock
    from hpc_gui.wx_remote_files_actions import install_actions

    parent = _Parent()

    class Store:
        def toggle_favorite(self, *_args):
            raise RuntimeError("sensitive remote response")

    state = {"closed": False}
    view = SimpleNamespace(
        _current_navigation_store=lambda: Store(),
        _show_follow_menu=lambda *_args: None,
        active_tab_state=lambda: {"entries": [], "path": "/scratch"},
        chmod=None,
        create_tab=lambda *_args: None,
        host=parent,
        load=lambda: None,
        lock=RLock(),
        model=SimpleNamespace(),
        move_history=SimpleNamespace(),
        navigate=lambda *_args: None,
        notebook=SimpleNamespace(),
        open_editor=None,
        open_editor_new_window=None,
        open_in_editor=lambda *_args: None,
        operation=None,
        path=SimpleNamespace(),
        run_direct_operation=lambda *_args: None,
        run_operation=lambda *_args: None,
        run_shell=None,
        safe_call_after=lambda *_args: None,
        state=state,
        submit_slurm=None,
        tab_label=lambda *_args: "",
        wx=SimpleNamespace(),
    )
    reported = []
    monkeypatch.setattr(
        "hpc_gui.wx_remote_files_actions.report_wx_action_error",
        lambda owner, **kwargs: reported.append((owner, kwargs)),
    )

    install_actions(view)
    view.run_action("favorite", [])

    assert reported == [
        (
            parent,
            {
                "area": "FILES",
                "message_key": "dirs.favorite_failed",
                "failure_type": "navigation_store",
            },
        )
    ]
