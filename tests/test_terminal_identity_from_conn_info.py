"""The terminal header names user@host from the live SSH connection info (F6)."""

from __future__ import annotations

from types import SimpleNamespace

from hpc_gui.ssh.contracts import SSHConnInfo
from hpc_gui.wx_terminal_webview_lifecycle import TerminalLifecycleMixin


class _Label:
    def __init__(self):
        self.text = ""

    def SetLabel(self, text):
        self.text = text


def _terminal():
    terminal = TerminalLifecycleMixin.__new__(TerminalLifecycleMixin)
    terminal._identity_label = _Label()
    terminal._identity_text = ""
    return terminal


def test_identity_uses_ssh_wrapper_connection_info():
    terminal = _terminal()
    ssh = SimpleNamespace(info=SSHConnInfo(host="cluster.example", port=22, username="mockuser"))

    terminal._update_identity(ssh)

    assert terminal._identity_label.text == "mockuser@cluster.example"


def test_identity_clears_without_connection():
    terminal = _terminal()
    terminal._identity_label.text = "old@host"

    terminal._update_identity(None)

    assert terminal._identity_label.text == ""
